import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Bike, Power, MapPin, Phone, MessageSquare, CheckCircle2,
  TrendingUp, Clock, DollarSign, Award, ArrowRight, AlertCircle,
  Navigation, Shield, ShieldAlert, AlertTriangle, X, ChevronRight,
  ExternalLink, User, HelpCircle, FileText, Send, Star, Check, LogOut
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import api from '../api';
import LiveMap from '../components/LiveMap';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import usePolling from '../hooks/usePolling';
import useLiveLocation from '../hooks/useLiveLocation';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import RiderDropPointModal from '../components/rider/RiderDropPointModal';
import RiderAddressIssueModal from '../components/rider/RiderAddressIssueModal';

// Web Audio sound synthesizer for incoming order chime
class RiderChimeManager {
  constructor() {
    this.ctx = null;
    this.interval = null;
  }
  init() {
    if (!this.ctx && typeof window !== 'undefined') {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) this.ctx = new AudioCtx();
    }
    if (this.ctx && this.ctx.state === 'suspended') {
      this.ctx.resume();
    }
  }
  playChime() {
    try {
      this.init();
      if (!this.ctx) return;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(659.25, this.ctx.currentTime); // E5
      osc.frequency.setValueAtTime(880, this.ctx.currentTime + 0.15); // A5
      gain.gain.setValueAtTime(0.3, this.ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + 0.6);
      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start();
      osc.stop(this.ctx.currentTime + 0.6);
    } catch {}
  }
  startLoop() {
    if (this.interval) return;
    this.playChime();
    this.interval = setInterval(() => this.playChime(), 2500);
  }
  stopLoop() {
    if (this.interval) {
      clearInterval(this.interval);
      this.interval = null;
    }
  }
}

const chimeManager = new RiderChimeManager();

export default function DeliveryDashboard() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();

  // Navigation tab: 'home' | 'orders' | 'earnings' | 'help' | 'profile'
  const [currentTab, setCurrentTab] = useState('home');

  // Status & Shift
  const [isOnline, setIsOnline] = useState(true);
  const [profileData, setProfileData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [togglingStatus, setTogglingStatus] = useState(false);
  const [locationConsent, setLocationConsent] = useState(true);
  const [breakCountdown, setBreakCountdown] = useState(0);

  // Demand Zones
  const [demandZones, setDemandZones] = useState([]);
  const [recommendedSpot, setRecommendedSpot] = useState(null);

  // Offers & Popup
  const [offers, setOffers] = useState([]);
  const [activeOffer, setActiveOffer] = useState(null);
  const [offerCountdown, setOfferCountdown] = useState(30);
  const [declineReasonModal, setDeclineReasonModal] = useState(false);
  const [selectedDeclineReason, setSelectedDeclineReason] = useState('');

  // Orders
  const [activeOrders, setActiveOrders] = useState([]);
  const [pastOrders, setPastOrders] = useState([]);
  const [orderTab, setOrderTab] = useState('active'); // 'active' | 'history'
  const [selectedHistoryOrder, setSelectedHistoryOrder] = useState(null);

  // Active Order Step Modals & State
  const [pickupVerifyOpen, setPickupVerifyOpen] = useState(false);
  const [pickupOrderIdInput, setPickupOrderIdInput] = useState('');
  const [pickupItemsChecked, setPickupItemsChecked] = useState({});

  const [deliverOtpOpen, setDeliverOtpOpen] = useState(false);
  const [otpDigits, setOtpDigits] = useState(['', '', '', '']);
  const [codCashCollected, setCodCashCollected] = useState('');
  const [deliverSubmitting, setDeliverSubmitting] = useState(false);

  // Unreachable Flow
  const [unreachableModalOpen, setUnreachableModalOpen] = useState(false);
  const [unableReason, setUnableReason] = useState('');

  // Cancel order modal
  const [cancelModalOpen, setCancelModalOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState('');

  // In-App Chat Modal
  const [chatModalOpen, setChatModalOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState([]);
  const [newChatText, setNewChatText] = useState('');

  // Masked Call Modal
  const [callModalOpen, setCallModalOpen] = useState(false);
  const [maskedCallData, setMaskedCallData] = useState(null);

  // Celebration Modal
  const [celebrationOpen, setCelebrationOpen] = useState(false);
  const [celebrationData, setCelebrationData] = useState(null);

  // Rider Address Marking & Drop Point State (Part B)
  const [dropPointModalOpen, setDropPointModalOpen] = useState(false);
  const [addressIssueModalOpen, setAddressIssueModalOpen] = useState(false);
  const [activePin, setActivePin] = useState(null);

  // Earnings & Financials
  const [earningsSummary, setEarningsSummary] = useState(null);
  const [earningsBreakdown, setEarningsBreakdown] = useState([]);
  const [incentivesData, setIncentivesData] = useState(null);
  const [cashData, setCashData] = useState(null);
  const [ratingsData, setRatingsData] = useState(null);

  // Support & SOS
  const [sosPressTime, setSosPressTime] = useState(0);
  const [sosActiveModal, setSosActiveModal] = useState(false);
  const [sosDetails, setSosDetails] = useState(null);
  const [ticketModalOpen, setTicketModalOpen] = useState(false);
  const [ticketType, setTicketType] = useState('ORDER');
  const [ticketMessage, setTicketMessage] = useState('');

  // Wait Timers
  const [restaurantWaitSeconds, setRestaurantWaitSeconds] = useState(0);
  const [customerWaitSeconds, setCustomerWaitSeconds] = useState(0);

  // GPS streaming
  const { position } = useLiveLocation();
  const lastHeartbeatSent = useRef(0);

  // Primary active order (first in sequence)
  const primaryOrder = activeOrders.length > 0 ? activeOrders[0] : null;

  // -------------------------------------------------------------------------
  // Fetch Functions
  // -------------------------------------------------------------------------
  const fetchProfile = useCallback(async () => {
    try {
      const res = await api.get('rider/profile/');
      setProfileData(res.data);
      setIsOnline(res.data.is_online);
    } catch {}
  }, []);

  const fetchActiveOrders = useCallback(async () => {
    try {
      const res = await api.get('rider/orders/active/');
      setActiveOrders(res.data);
    } catch {}
  }, []);

  const fetchOrderPins = useCallback(async () => {
    if (!primaryOrder?.id) return;
    try {
      const res = await api.get(`rider/orders/${primaryOrder.id}/pins/`);
      if (res.data && res.data.length > 0) {
        setActivePin(res.data[0]);
      } else {
        setActivePin(null);
      }
    } catch {}
  }, [primaryOrder?.id]);

  const fetchPastOrders = useCallback(async () => {
    try {
      const res = await api.get('rider/orders/history/');
      setPastOrders(res.data);
    } catch {}
  }, []);

  const fetchOffers = useCallback(async () => {
    if (!isOnline) {
      setOffers([]);
      return;
    }
    try {
      const res = await api.get('rider/offers/');
      setOffers(res.data);
      if (res.data.length > 0 && !activeOffer && !activeOrders.length) {
        setActiveOffer(res.data[0]);
        setOfferCountdown(res.data[0].expires_in_seconds || 30);
        chimeManager.startLoop();
        if (typeof navigator !== 'undefined' && navigator.vibrate) {
          navigator.vibrate([200, 100, 200]);
        }
      }
    } catch {}
  }, [isOnline, activeOffer, activeOrders.length]);

  const fetchDemandZones = useCallback(async () => {
    try {
      const res = await api.get('rider/demand-zones/');
      setDemandZones(res.data.zones || []);
      setRecommendedSpot(res.data.recommended_spot || null);
    } catch {}
  }, []);

  const fetchEarningsData = useCallback(async () => {
    try {
      const [sumRes, breakRes, incRes, cashRes, ratRes] = await Promise.all([
        api.get('rider/earnings/summary/'),
        api.get('rider/earnings/breakdown/'),
        api.get('rider/incentives/'),
        api.get('rider/cash/'),
        api.get('rider/ratings/'),
      ]);
      setEarningsSummary(sumRes.data);
      setEarningsBreakdown(breakRes.data);
      setIncentivesData(incRes.data);
      setCashData(cashRes.data);
      setRatingsData(ratRes.data);
    } catch {}
  }, []);

  const fetchAll = useCallback(async () => {
    setLoading(true);
    await Promise.all([
      fetchProfile(),
      fetchActiveOrders(),
      fetchPastOrders(),
      fetchOffers(),
      fetchDemandZones(),
      fetchEarningsData(),
    ]);
    setLoading(false);
  }, [fetchProfile, fetchActiveOrders, fetchPastOrders, fetchOffers, fetchDemandZones, fetchEarningsData]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  // Periodic polling: 5s for offers/active orders, 30s for demand zones
  usePolling(fetchOffers, 5000, { enabled: isOnline && !primaryOrder, pauseWhenHidden: false });
  usePolling(fetchActiveOrders, 5000, { enabled: Boolean(primaryOrder), pauseWhenHidden: false });
  usePolling(fetchDemandZones, 30000, { enabled: isOnline, pauseWhenHidden: true });
  usePolling(fetchOrderPins, 5000, {
    enabled: Boolean(primaryOrder?.id && (primaryOrder.delivery_step === 'OUT_FOR_DELIVERY' || primaryOrder.delivery_step === 'REACHED_CUSTOMER')),
    pauseWhenHidden: false,
  });

  // Stream GPS heartbeat continuously every 10 seconds while online
  useEffect(() => {
    if (!isOnline) return;

    const sendHeartbeat = () => {
      const lat = position?.lat || profileData?.current_lat || 13.0870;
      const lng = position?.lng || profileData?.current_lng || 80.2150;
      api.post('rider/heartbeat/', {
        lat,
        lng,
        heading: position?.heading || 0,
        source: position ? 'GPS' : 'MOCK_GPS',
      }).catch(() => {});
    };

    sendHeartbeat();
    const interval = setInterval(sendHeartbeat, 10000);
    return () => clearInterval(interval);
  }, [isOnline, position, profileData]);

  // Offer 30s Countdown timer
  useEffect(() => {
    if (!activeOffer) return;
    const timer = setInterval(() => {
      setOfferCountdown((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          chimeManager.stopLoop();
          setActiveOffer(null);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => {
      clearInterval(timer);
      chimeManager.stopLoop();
    };
  }, [activeOffer]);

  // Restaurant Wait timer (at reached_restaurant step)
  useEffect(() => {
    if (!primaryOrder || primaryOrder.delivery_step !== 'REACHED_RESTAURANT') {
      setRestaurantWaitSeconds(0);
      return;
    }
    const timer = setInterval(() => {
      setRestaurantWaitSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [primaryOrder?.delivery_step, primaryOrder?.id]);

  // Customer Wait timer (at reached_customer step)
  useEffect(() => {
    if (!primaryOrder || primaryOrder.delivery_step !== 'REACHED_CUSTOMER') {
      setCustomerWaitSeconds(0);
      return;
    }
    const timer = setInterval(() => {
      setCustomerWaitSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [primaryOrder?.delivery_step, primaryOrder?.id]);

  // -------------------------------------------------------------------------
  // Handlers
  // -------------------------------------------------------------------------

  const handleToggleOnline = async () => {
    setTogglingStatus(true);
    try {
      const nextStatus = isOnline ? 'OFFLINE' : 'ONLINE';
      const payload = {
        status: nextStatus,
        consent: locationConsent,
        lat: position?.lat || 13.0850,
        lng: position?.lng || 80.2101,
      };
      const res = await api.post('rider/status/', payload);
      setIsOnline(res.data.is_online);
      toast.success(res.data.message);
      fetchProfile();
      if (!res.data.is_online) {
        chimeManager.stopLoop();
        setActiveOffer(null);
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update status');
    } finally {
      setTogglingStatus(false);
    }
  };

  const handleAcceptOffer = async (offerId) => {
    chimeManager.stopLoop();
    try {
      const res = await api.post(`rider/offers/${offerId}/accept/`);
      toast.success(res.data.message || 'Offer accepted! Head to restaurant.');
      setActiveOffer(null);
      fetchActiveOrders();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to accept offer');
      setActiveOffer(null);
    }
  };

  const handleDeclineOffer = async (reason) => {
    if (!activeOffer) return;
    chimeManager.stopLoop();
    try {
      await api.post(`rider/offers/${activeOffer.id}/decline/`, { reason });
      toast.success('Offer declined.');
      setActiveOffer(null);
      setDeclineReasonModal(false);
      fetchOffers();
    } catch {
      toast.error('Failed to decline offer');
    }
  };

  // Step 2: Reached Restaurant
  const handleReachedRestaurant = async () => {
    if (!primaryOrder) return;
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/reached-restaurant/`, {
        lat: position?.lat || primaryOrder.restaurant.lat,
        lng: position?.lng || primaryOrder.restaurant.lng,
        source: 'GPS',
      });
      toast.success(res.data.message);
      fetchActiveOrders();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Proximity check failed. Must be within 150m.');
    }
  };

  // Step 2: Order Delayed
  const handleReportDelayed = async () => {
    if (!primaryOrder) return;
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/order-delayed/`);
      toast.success(res.data.message);
    } catch {
      toast.error('Failed to report delay');
    }
  };

  // Step 3: Picked Up verification
  const handleConfirmPickup = async () => {
    if (!primaryOrder) return;
    if (String(pickupOrderIdInput).trim() !== String(primaryOrder.id)) {
      toast.error('Order ID mismatch! Please verify the token number.');
      return;
    }
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/picked-up/`, {
        order_id_check: primaryOrder.id,
        item_count: primaryOrder.items?.length || 1,
      });
      toast.success(res.data.message);
      setPickupVerifyOpen(false);
      fetchActiveOrders();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to verify pickup');
    }
  };

  // Step 5: Reached Customer
  const handleReachedCustomer = async () => {
    if (!primaryOrder) return;
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/reached-customer/`, {
        lat: position?.lat || primaryOrder.customer.lat,
        lng: position?.lng || primaryOrder.customer.lng,
        source: 'GPS',
      });
      toast.success(res.data.message);
      fetchActiveOrders();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Proximity check failed. Must be within 150m.');
    }
  };

  // Step 5: Customer Unreachable
  const handleCustomerUnreachable = async () => {
    if (!primaryOrder) return;
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/customer-unreachable/`);
      toast.success(`Unreachable alert sent (${res.data.attempts}/3). Try masked call or chat.`);
    } catch {
      toast.error('Failed to record unreachable status');
    }
  };

  // Step 5: Unable to Deliver
  const handleUnableToDeliver = async () => {
    if (!primaryOrder || !unableReason) return;
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/unable-to-deliver/`, { reason: unableReason });
      toast.success(res.data.message);
      setUnreachableModalOpen(false);
      fetchActiveOrders();
    } catch {
      toast.error('Failed to escalate order');
    }
  };

  // Step 6: Deliver order with OTP
  const handleDeliverOrder = async () => {
    if (!primaryOrder) return;
    const enteredOtp = otpDigits.join('');
    if (enteredOtp.length !== 4) {
      toast.error('Please enter complete 4-digit customer OTP');
      return;
    }
    setDeliverSubmitting(true);
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/deliver/`, {
        otp: enteredOtp,
        cash_collected: primaryOrder.is_cod ? Number(codCashCollected || primaryOrder.cod_amount) : null,
        lat: position?.lat || primaryOrder.customer.lat,
        lng: position?.lng || primaryOrder.customer.lng,
        mode: 'GPS',
      });
      toast.success('Order delivered successfully! 🎉');
      setDeliverOtpOpen(false);
      setCelebrationData({
        order_id: primaryOrder.id,
        payout: res.data.payout,
        cod_mismatch: res.data.cod_mismatch_warning,
      });
      setCelebrationOpen(true);
      fetchActiveOrders();
      fetchEarningsData();
      fetchProfile();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'OTP verification failed');
    } finally {
      setDeliverSubmitting(false);
    }
  };

  // Step Cancel before pickup
  const handleCancelBeforePickup = async () => {
    if (!primaryOrder || !cancelReason) return;
    try {
      await api.post(`rider/orders/${primaryOrder.id}/cancel/`, { reason: cancelReason });
      toast.success('Order cancelled and returned to dispatch.');
      setCancelModalOpen(false);
      fetchActiveOrders();
      fetchProfile();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to cancel order');
    }
  };

  // In-App Chat
  const openChatModal = async () => {
    if (!primaryOrder) return;
    try {
      const res = await api.get(`rider/orders/${primaryOrder.id}/messages/`);
      setChatMessages(res.data);
      setChatModalOpen(true);
    } catch {
      toast.error('Failed to load chat');
    }
  };

  const handleSendChatMessage = async () => {
    if (!primaryOrder || !newChatText.trim()) return;
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/messages/`, { text: newChatText.trim() });
      setChatMessages((prev) => [...prev, res.data]);
      setNewChatText('');
    } catch {
      toast.error('Failed to send message');
    }
  };

  // Masked Proxy Call
  const handleInitiateCall = async (targetType) => {
    if (!primaryOrder) return;
    try {
      const res = await api.post(`rider/orders/${primaryOrder.id}/call/`, { target: targetType });
      setMaskedCallData(res.data);
      setCallModalOpen(true);
    } catch {
      toast.error('Failed to initiate proxy call');
    }
  };

  // SOS Hold
  const handleSosStart = () => {
    setSosPressTime(Date.now());
  };

  const handleSosEnd = async () => {
    const elapsed = Date.now() - sosPressTime;
    if (elapsed >= 1800) {
      // Hold for ~2 seconds
      try {
        const res = await api.post('rider/sos/', {
          lat: position?.lat || 13.0850,
          lng: position?.lng || 80.2101,
        });
        setSosDetails(res.data);
        setSosActiveModal(true);
        toast.error('🚨 EMERGENCY SOS SENT TO SUPER ADMIN & HELPLINE!');
      } catch {
        toast.error('Failed to dispatch SOS');
      }
    } else {
      toast('Hold SOS button for 2 seconds to trigger emergency alert.', { icon: 'ℹ️' });
    }
  };

  // Support Ticket
  const handleCreateTicket = async () => {
    if (!ticketMessage.trim()) return;
    try {
      await api.post('rider/support/tickets/', {
        type: ticketType,
        message: ticketMessage.trim(),
        order_id: primaryOrder?.id || null,
      });
      toast.success('Support ticket submitted. Partner desk will call you shortly.');
      setTicketModalOpen(false);
      setTicketMessage('');
    } catch {
      toast.error('Failed to create ticket');
    }
  };

  // -------------------------------------------------------------------------
  // Render Helpers
  // -------------------------------------------------------------------------
  const declineReasons = [
    'Vehicle breakdown / puncture',
    'Too far from current location',
    'Heavy rain / waterlogged route',
    'Personal emergency / ending shift',
    'Long wait time expected at restaurant',
  ];

  return (
    <div className="rider-page-root">
      {/* Top Floating App Bar */}
      <header className="rider-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div
            style={{
              width: 38,
              height: 38,
              borderRadius: '50%',
              backgroundColor: 'var(--primary)',
              color: '#fff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 800,
              fontSize: '1.05rem',
              boxShadow: '0 2px 8px rgba(255,107,53,0.3)',
            }}
          >
            🛵
          </div>
          <div>
            <div style={{ fontWeight: 900, fontSize: '1.02rem', lineHeight: 1.2, display: 'flex', alignItems: 'center', gap: 6 }}>
              <span>FoodZo</span>
              <span
                style={{
                  backgroundColor: 'rgba(255,107,53,0.12)',
                  color: 'var(--primary)',
                  fontSize: '0.68rem',
                  fontWeight: 800,
                  padding: '2px 7px',
                  borderRadius: 999,
                  letterSpacing: '0.5px',
                }}
              >
                CAPTAIN
              </span>
            </div>
            <div style={{ fontSize: '0.72rem', color: isOnline ? 'var(--success)' : 'var(--muted)', fontWeight: 700, display: 'flex', alignItems: 'center', gap: 4 }}>
              <span>{isOnline ? '● ONLINE' : '○ OFFLINE'}</span>
              {breakCountdown > 0 && <span style={{ color: 'var(--warning)' }}>· On Break ({Math.floor(breakCountdown / 60)}m)</span>}
            </div>
          </div>
        </div>

        {/* Desktop Tabs Bar */}
        <div className="rider-desktop-tabs">
          {[
            { key: 'home', label: 'Home / Duty', icon: Bike },
            { key: 'orders', label: 'Orders', icon: Clock, badge: activeOrders.length },
            { key: 'earnings', label: 'Earnings', icon: DollarSign },
            { key: 'help', label: 'Help & Safety', icon: HelpCircle },
            { key: 'profile', label: 'Profile', icon: User },
          ].map((tab) => {
            const Icon = tab.icon;
            const isActive = currentTab === tab.key;
            return (
              <button
                key={tab.key}
                onClick={() => setCurrentTab(tab.key)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  padding: '0.45rem 0.9rem',
                  borderRadius: 'var(--radius-pill)',
                  border: 'none',
                  backgroundColor: isActive ? 'var(--primary)' : 'transparent',
                  color: isActive ? '#fff' : 'var(--muted)',
                  fontWeight: isActive ? 800 : 600,
                  fontSize: '0.82rem',
                  cursor: 'pointer',
                  position: 'relative',
                  transition: 'all 0.15s ease',
                }}
              >
                <Icon size={15} strokeWidth={isActive ? 2.5 : 2} />
                <span>{tab.label}</span>
                {tab.badge > 0 && (
                  <span
                    style={{
                      backgroundColor: isActive ? '#fff' : 'var(--primary)',
                      color: isActive ? 'var(--primary)' : '#fff',
                      borderRadius: 999,
                      fontSize: '0.62rem',
                      fontWeight: 900,
                      padding: '1px 5px',
                      marginLeft: 2,
                    }}
                  >
                    {tab.badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {/* Desktop Quick Ticker */}
          <div className="rider-desktop-kpi">
            <div
              style={{
                backgroundColor: 'rgba(27,166,114,0.1)',
                padding: '0.35rem 0.75rem',
                borderRadius: 'var(--radius-md)',
                fontSize: '0.78rem',
                fontWeight: 800,
                color: 'var(--success)',
              }}
            >
              Today: ₹{profileData?.shift?.today_earnings || 0}
            </div>
          </div>

          {/* Quick SOS Trigger */}
          <button
            onMouseDown={handleSosStart}
            onMouseUp={handleSosEnd}
            onTouchStart={handleSosStart}
            onTouchEnd={handleSosEnd}
            style={{
              backgroundColor: 'rgba(229, 72, 77, 0.12)',
              border: '1.5px solid var(--danger)',
              color: 'var(--danger)',
              padding: '0.4rem 0.75rem',
              borderRadius: 999,
              fontWeight: 800,
              fontSize: '0.75rem',
              display: 'flex',
              alignItems: 'center',
              gap: 5,
              cursor: 'pointer',
            }}
            title="Hold 2 seconds for Emergency SOS"
          >
            <ShieldAlert size={14} />
            <span>SOS</span>
          </button>

          {/* Theme switch */}
          <button
            onClick={toggleTheme}
            style={{
              background: 'none',
              border: '1px solid var(--border)',
              borderRadius: '50%',
              width: 34,
              height: 34,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '0.9rem',
            }}
            title="Toggle theme"
          >
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>

          {/* Desktop Sign Out */}
          <button
            onClick={logout}
            className="rider-desktop-logout"
            title="Sign Out"
          >
            <LogOut size={13} />
            <span>Sign Out</span>
          </button>
        </div>
      </header>

      {/* Main Tab Content Area */}
      <main className="rider-container">
        {/* -------------------------------------------------------------------
            TAB 1: HOME
        ------------------------------------------------------------------- */}
        {currentTab === 'home' && (
          <div className="rider-home-grid">
            {/* Left Column: Active Order or Radar Waiting Card */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {/* Active Order Banner Card (if active order exists) */}
              {primaryOrder ? (
                <div
                  onClick={() => setCurrentTab('orders')}
                  style={{
                    backgroundColor: 'rgba(255,107,53,0.08)',
                    border: '1.5px solid var(--primary)',
                    borderRadius: 'var(--radius-lg)',
                    padding: '1.25rem',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    cursor: 'pointer',
                    boxShadow: 'var(--shadow-sm)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                    <div
                      style={{
                        width: 46,
                        height: 46,
                        borderRadius: '50%',
                        backgroundColor: 'var(--primary)',
                        color: '#fff',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '1.3rem',
                        boxShadow: '0 4px 12px rgba(255,107,53,0.3)',
                      }}
                    >
                      🛵
                    </div>
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span style={{ fontWeight: 900, fontSize: '1.05rem', color: 'var(--ink)' }}>
                          Active Order #{primaryOrder.id}
                        </span>
                        <span
                          style={{
                            backgroundColor: 'var(--primary)',
                            color: '#fff',
                            fontSize: '0.68rem',
                            fontWeight: 800,
                            padding: '2px 8px',
                            borderRadius: 999,
                          }}
                        >
                          {primaryOrder.delivery_step?.replace('_', ' ')}
                        </span>
                      </div>
                      <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 2 }}>
                        {primaryOrder.restaurant?.name} ➔ {primaryOrder.customer?.area || primaryOrder.address}
                      </div>
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--primary)', fontWeight: 800, fontSize: '0.88rem' }}>
                    <span>Live Tracking</span>
                    <ChevronRight size={18} />
                  </div>
                </div>
              ) : (
                <div
                  style={{
                    backgroundColor: 'var(--surface)',
                    borderRadius: 'var(--radius-lg)',
                    padding: '1.75rem 1.25rem',
                    border: '1px solid var(--border)',
                    boxShadow: 'var(--shadow-sm)',
                    textAlign: 'center',
                  }}
                >
                  <div
                    style={{
                      width: 56,
                      height: 56,
                      borderRadius: '50%',
                      backgroundColor: isOnline ? 'rgba(27,166,114,0.12)' : 'rgba(100,116,139,0.12)',
                      color: isOnline ? 'var(--success)' : 'var(--muted)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: '1.5rem',
                      margin: '0 auto 0.75rem',
                    }}
                  >
                    {isOnline ? '📡' : '💤'}
                  </div>
                  <div style={{ fontWeight: 800, fontSize: '1.05rem', color: 'var(--ink)' }}>
                    {isOnline ? 'Active Dispatch Radar Live' : 'Shift is Offline'}
                  </div>
                  <p style={{ fontSize: '0.82rem', color: 'var(--muted)', margin: '0.35rem auto 0', maxWidth: 460 }}>
                    {isOnline
                      ? 'You are online in your dispatch sector. High-payout customer orders will notify you with a loud chime.'
                      : 'Switch your status to Online to start receiving nearby restaurant delivery waves.'}
                  </p>
                </div>
              )}

              {/* Recommended Spot Chip */}
              {recommendedSpot && (
                <div
                  style={{
                    backgroundColor: 'rgba(59, 130, 246, 0.08)',
                    border: '1px solid rgba(59, 130, 246, 0.25)',
                    borderRadius: 'var(--radius-md)',
                    padding: '0.75rem 1rem',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    fontSize: '0.82rem',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span style={{ fontSize: '1.1rem' }}>🔥</span>
                    <span>
                      <strong>High Demand Hotspot:</strong> {recommendedSpot.name} (~{recommendedSpot.distance_km} km away, <strong>{recommendedSpot.waiting_orders} orders waiting</strong>)
                    </span>
                  </div>
                  <span style={{ color: '#2563EB', fontWeight: 700, fontSize: '0.75rem' }}>Surge Zone</span>
                </div>
              )}

              {/* Map with Demand Zones */}
              <div
                style={{
                  borderRadius: 'var(--radius-lg)',
                  overflow: 'hidden',
                  border: '1px solid var(--border)',
                  height: 320,
                  position: 'relative',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <LiveMap
                  order={primaryOrder}
                  role="partner"
                />
                <div
                  style={{
                    position: 'absolute',
                    top: 12,
                    right: 12,
                    backgroundColor: 'rgba(0,0,0,0.7)',
                    color: '#fff',
                    borderRadius: 999,
                    padding: '0.3rem 0.8rem',
                    fontSize: '0.72rem',
                    fontWeight: 700,
                    backdropFilter: 'blur(4px)',
                  }}
                >
                  {demandZones.length} Active Hotspot Sectors
                </div>
              </div>

              {/* Incentive / Announcement Banner */}
              <div
                style={{
                  background: 'linear-gradient(135deg, rgba(255,107,53,0.12), rgba(245,166,35,0.12))',
                  borderRadius: 'var(--radius-md)',
                  padding: '1rem',
                  border: '1px solid rgba(255,107,53,0.25)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 12,
                }}
              >
                <div style={{ fontSize: '1.6rem' }}>🎯</div>
                <div>
                  <div style={{ fontWeight: 800, fontSize: '0.9rem' }}>Weekly Milestone: Hit 25 Deliveries</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 2 }}>
                    Earn an extra ₹500 cash incentive payout directly to your bank account this Sunday!
                  </div>
                </div>
              </div>
            </div>

            {/* Right Column: Shift Status Controller, Stats & Demand Zones */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {/* Go Online / Go Offline Slide Switch */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.25rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
                  <div>
                    <div style={{ fontWeight: 800, fontSize: '1.05rem' }}>
                      {isOnline ? 'You are Online' : 'You are Offline'}
                    </div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 2 }}>
                      {isOnline ? 'Ready to receive high-paying delivery offers' : 'Click to go online and start earning'}
                    </div>
                  </div>

                  <button
                    onClick={handleToggleOnline}
                    disabled={togglingStatus}
                    style={{
                      backgroundColor: isOnline ? 'var(--danger)' : 'var(--success)',
                      color: '#fff',
                      border: 'none',
                      padding: '0.65rem 1.4rem',
                      borderRadius: 999,
                      fontWeight: 800,
                      fontSize: '0.85rem',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: 6,
                      boxShadow: isOnline ? '0 4px 12px rgba(229,72,77,0.3)' : '0 4px 12px rgba(27,166,114,0.3)',
                      transition: 'all 0.2s ease',
                    }}
                  >
                    <Power size={15} />
                    <span>{isOnline ? 'Go Offline' : 'Go Online'}</span>
                  </button>
                </div>

                {/* Location Consent Checkbox */}
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.75rem', color: 'var(--muted)', cursor: 'pointer', marginTop: 8 }}>
                  <input
                    type="checkbox"
                    checked={locationConsent}
                    onChange={(e) => setLocationConsent(e.target.checked)}
                  />
                  <span>I consent to share my live GPS location while on delivery shifts for auto-dispatch and safety.</span>
                </label>

                {/* Today's Shift Quick Strip */}
                <div
                  style={{
                    marginTop: '1rem',
                    paddingTop: '1rem',
                    borderTop: '1px solid var(--border)',
                    display: 'grid',
                    gridTemplateColumns: 'repeat(4, 1fr)',
                    textAlign: 'center',
                    gap: 6,
                  }}
                >
                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.5rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.68rem', color: 'var(--muted)', fontWeight: 600 }}>TODAY</div>
                    <div style={{ fontSize: '1rem', fontWeight: 900, color: 'var(--success)', marginTop: 2 }}>
                      ₹{profileData?.shift?.today_earnings || 0}
                    </div>
                  </div>
                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.5rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.68rem', color: 'var(--muted)', fontWeight: 600 }}>ORDERS</div>
                    <div style={{ fontSize: '1rem', fontWeight: 900, marginTop: 2 }}>
                      {profileData?.shift?.today_orders || 0}
                    </div>
                  </div>
                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.5rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.68rem', color: 'var(--muted)', fontWeight: 600 }}>ONLINE</div>
                    <div style={{ fontSize: '1rem', fontWeight: 900, marginTop: 2 }}>
                      {Math.round((profileData?.shift?.online_minutes || 0) / 60 * 10) / 10}h
                    </div>
                  </div>
                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.5rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.68rem', color: 'var(--muted)', fontWeight: 600 }}>ACCEPT %</div>
                    <div style={{ fontSize: '1rem', fontWeight: 900, color: (profileData?.acceptance_rate || 100) >= 60 ? 'var(--primary)' : 'var(--danger)', marginTop: 2 }}>
                      {profileData?.acceptance_rate || 100}%
                    </div>
                  </div>
                </div>
              </div>

              {/* Floating Cash Limit Tracker */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.25rem',
                  border: `1.5px solid ${(cashData?.cash_in_hand || 0) >= (cashData?.cash_limit || 2000) ? 'var(--danger)' : 'var(--border)'}`,
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--muted)' }}>CASH IN HAND (COD COLLECTED)</div>
                    <div style={{ fontSize: '1.35rem', fontWeight: 900, color: (cashData?.cash_in_hand || 0) >= (cashData?.cash_limit || 2000) ? 'var(--danger)' : 'var(--ink)' }}>
                      ₹{cashData?.cash_in_hand || 0}
                    </div>
                  </div>
                  <div style={{ textAlign: 'right', fontSize: '0.75rem', color: 'var(--muted)' }}>
                    Limit: <strong>₹{cashData?.cash_limit || 2000}</strong>
                  </div>
                </div>
                <div style={{ height: 6, backgroundColor: 'var(--bg)', borderRadius: 999, overflow: 'hidden', marginTop: 10 }}>
                  <div
                    style={{
                      height: '100%',
                      width: `${Math.min(100, Math.round(((cashData?.cash_in_hand || 0) / (cashData?.cash_limit || 2000)) * 100))}%`,
                      backgroundColor: (cashData?.cash_in_hand || 0) >= (cashData?.cash_limit || 2000) ? 'var(--danger)' : 'var(--primary)',
                      borderRadius: 999,
                    }}
                  />
                </div>
              </div>

              {/* Demand Zones Summary */}
              {demandZones.length > 0 && (
                <div
                  style={{
                    backgroundColor: 'var(--surface)',
                    borderRadius: 'var(--radius-lg)',
                    padding: '1.25rem',
                    border: '1px solid var(--border)',
                    boxShadow: 'var(--shadow-sm)',
                  }}
                >
                  <div style={{ fontWeight: 800, fontSize: '0.92rem', marginBottom: '0.75rem', display: 'flex', justifyContent: 'space-between' }}>
                    <span>Active Demand Sectors</span>
                    <span style={{ fontSize: '0.75rem', color: 'var(--primary)', fontWeight: 700 }}>● Live Surges</span>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {demandZones.slice(0, 3).map((dz, idx) => (
                      <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.8rem', padding: '0.4rem 0', borderBottom: idx < 2 ? '1px solid var(--border)' : 'none' }}>
                        <span style={{ fontWeight: 600 }}>{dz.name}</span>
                        <span style={{ backgroundColor: 'rgba(255,107,53,0.1)', color: 'var(--primary)', padding: '2px 8px', borderRadius: 999, fontWeight: 800, fontSize: '0.72rem' }}>
                          {dz.orders_ready || dz.waiting_orders || 1} orders ready
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* -------------------------------------------------------------------
            TAB 2: ORDERS (Active Step-by-Step & Past Orders)
        ------------------------------------------------------------------- */}
        {currentTab === 'orders' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {/* Orders Tab Switcher */}
            <div
              style={{
                display: 'flex',
                backgroundColor: 'var(--surface)',
                borderRadius: 'var(--radius-md)',
                padding: 4,
                border: '1px solid var(--border)',
              }}
            >
              <button
                onClick={() => setOrderTab('active')}
                style={{
                  flex: 1,
                  padding: '0.5rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: orderTab === 'active' ? 'var(--primary)' : 'transparent',
                  color: orderTab === 'active' ? '#fff' : 'var(--muted)',
                  fontWeight: 700,
                  fontSize: '0.82rem',
                  cursor: 'pointer',
                }}
              >
                Active Orders ({activeOrders.length})
              </button>
              <button
                onClick={() => setOrderTab('history')}
                style={{
                  flex: 1,
                  padding: '0.5rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: orderTab === 'history' ? 'var(--primary)' : 'transparent',
                  color: orderTab === 'history' ? '#fff' : 'var(--muted)',
                  fontWeight: 700,
                  fontSize: '0.82rem',
                  cursor: 'pointer',
                }}
              >
                Order History
              </button>
            </div>

            {/* ACTIVE ORDER STEP-BY-STEP */}
            {orderTab === 'active' && (
              <div>
                {!primaryOrder ? (
                  <div
                    style={{
                      padding: '3rem 1rem',
                      textAlign: 'center',
                      color: 'var(--muted)',
                      backgroundColor: 'var(--surface)',
                      borderRadius: 'var(--radius-lg)',
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div style={{ fontSize: '2.5rem', marginBottom: '0.5rem' }}>🛵</div>
                    <div style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--ink)' }}>No active orders right now</div>
                    <p style={{ fontSize: '0.8rem', margin: '0.3rem 0 0' }}>Stay online. Incoming orders will pop up with chime.</p>
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                    {/* Header Card */}
                    <div
                      style={{
                        backgroundColor: 'var(--surface)',
                        borderRadius: 'var(--radius-lg)',
                        padding: '1rem',
                        border: '1px solid var(--border)',
                        boxShadow: 'var(--shadow-sm)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                        <div>
                          <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--primary)', textTransform: 'uppercase' }}>
                            Order #{primaryOrder.id} · {primaryOrder.delivery_step?.replace('_', ' ')}
                          </div>
                          <div style={{ fontWeight: 800, fontSize: '1.1rem', marginTop: 2 }}>
                            {primaryOrder.restaurant.name}
                          </div>
                          <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                            {primaryOrder.restaurant.address}
                          </div>
                        </div>

                        <div style={{ textAlign: 'right' }}>
                          <div style={{ fontSize: '0.7rem', color: 'var(--muted)' }}>EST. PAYOUT</div>
                          <div style={{ fontSize: '1.2rem', fontWeight: 800, color: 'var(--success)' }}>
                            ₹{primaryOrder.estimated_payout}
                          </div>
                        </div>
                      </div>

                      {/* Stacked Order Indicator */}
                      {activeOrders.length > 1 && (
                        <div
                          style={{
                            marginTop: '0.75rem',
                            padding: '0.45rem 0.75rem',
                            backgroundColor: 'rgba(59, 130, 246, 0.08)',
                            borderRadius: 'var(--radius-sm)',
                            border: '1px solid rgba(59, 130, 246, 0.2)',
                            fontSize: '0.75rem',
                            fontWeight: 700,
                            color: '#2563EB',
                          }}
                        >
                          📦 Stacking Active: 2 orders queued in optimal sequence.
                        </div>
                      )}
                    </div>

                    {/* Quick Communication Actions (Masked Call & In-App Chat) */}
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                      <button
                        onClick={() => handleInitiateCall('RESTAURANT')}
                        style={{
                          backgroundColor: 'var(--surface)',
                          border: '1px solid var(--border)',
                          padding: '0.65rem',
                          borderRadius: 'var(--radius-md)',
                          fontWeight: 700,
                          fontSize: '0.8rem',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          gap: 6,
                          cursor: 'pointer',
                        }}
                      >
                        <Phone size={14} color="var(--primary)" />
                        <span>Call Kitchen</span>
                      </button>

                      <button
                        onClick={openChatModal}
                        style={{
                          backgroundColor: 'var(--surface)',
                          border: '1px solid var(--border)',
                          padding: '0.65rem',
                          borderRadius: 'var(--radius-md)',
                          fontWeight: 700,
                          fontSize: '0.8rem',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          gap: 6,
                          cursor: 'pointer',
                        }}
                      >
                        <MessageSquare size={14} color="#3B82F6" />
                        <span>Chat Customer</span>
                      </button>
                    </div>

                    {/* Step-by-Step Action Container */}
                    <div
                      style={{
                        backgroundColor: 'var(--surface)',
                        borderRadius: 'var(--radius-lg)',
                        padding: '1.25rem',
                        border: '1px solid var(--border)',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '1rem',
                      }}
                    >
                      {/* STEP 1: ASSIGNED (Go to restaurant) */}
                      {primaryOrder.delivery_step === 'ASSIGNED' && (
                        <div>
                          <div style={{ fontWeight: 800, fontSize: '0.95rem', marginBottom: 4 }}>
                            Step 1: Head to Restaurant
                          </div>
                          <p style={{ fontSize: '0.8rem', color: 'var(--muted)', margin: 0 }}>
                            Follow navigation directions to {primaryOrder.restaurant.name}.
                          </p>

                          <div style={{ display: 'flex', gap: 10, marginTop: '1rem' }}>
                            <a
                              href={`https://www.google.com/maps/dir/?api=1&destination=${primaryOrder.restaurant.lat},${primaryOrder.restaurant.lng}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              style={{
                                flex: 1,
                                textDecoration: 'none',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                gap: 6,
                                padding: '0.75rem',
                                backgroundColor: 'var(--bg)',
                                border: '1px solid var(--border)',
                                borderRadius: 'var(--radius-md)',
                                fontWeight: 700,
                                fontSize: '0.85rem',
                                color: 'var(--ink)',
                              }}
                            >
                              <Navigation size={15} color="var(--primary)" />
                              <span>Directions</span>
                            </a>

                            <Button
                              variant="primary"
                              style={{ flex: 1.5, padding: '0.75rem' }}
                              onClick={handleReachedRestaurant}
                            >
                              Reached Restaurant
                            </Button>
                          </div>

                          <div style={{ marginTop: '0.85rem', textAlign: 'center' }}>
                            <button
                              onClick={() => setCancelModalOpen(true)}
                              style={{ background: 'none', border: 'none', color: 'var(--danger)', fontSize: '0.75rem', fontWeight: 600, cursor: 'pointer' }}
                            >
                              Cannot fulfill order? Cancel before pickup
                            </button>
                          </div>
                        </div>
                      )}

                      {/* STEP 2: REACHED RESTAURANT */}
                      {primaryOrder.delivery_step === 'REACHED_RESTAURANT' && (
                        <div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <div style={{ fontWeight: 800, fontSize: '0.95rem' }}>Step 2: Waiting for Food</div>
                            <div style={{ fontSize: '0.85rem', fontWeight: 800, color: 'var(--primary)' }}>
                              ⏱️ {Math.floor(restaurantWaitSeconds / 60)}m {restaurantWaitSeconds % 60}s
                            </div>
                          </div>
                          <p style={{ fontSize: '0.8rem', color: 'var(--muted)', margin: '0.3rem 0 0' }}>
                            Handover Token: <strong>#{primaryOrder.handover_code}</strong>. Show this code to kitchen staff.
                          </p>

                          {restaurantWaitSeconds >= 600 && (
                            <button
                              onClick={handleReportDelayed}
                              style={{
                                marginTop: '0.75rem',
                                width: '100%',
                                padding: '0.5rem',
                                backgroundColor: 'rgba(245,166,35,0.12)',
                                border: '1px solid var(--warning)',
                                color: 'var(--ink)',
                                borderRadius: 'var(--radius-sm)',
                                fontWeight: 700,
                                fontSize: '0.78rem',
                                cursor: 'pointer',
                              }}
                            >
                              ⚠️ Kitchen is delayed? Tap to alert Owner & Admin
                            </button>
                          )}

                          <Button
                            variant="primary"
                            style={{ width: '100%', marginTop: '1rem', padding: '0.75rem' }}
                            onClick={() => {
                              setPickupOrderIdInput('');
                              setPickupVerifyOpen(true);
                            }}
                          >
                            Verify & Pick Up Food
                          </Button>
                        </div>
                      )}

                      {/* STEP 3 & 4: PICKED UP / GO TO CUSTOMER */}
                      {primaryOrder.delivery_step === 'PICKED_UP' && (
                        <div>
                          <div style={{ fontWeight: 800, fontSize: '0.95rem', marginBottom: 4 }}>
                            Step 3: Heading to Customer
                          </div>
                          <div style={{ fontSize: '0.82rem', fontWeight: 700 }}>
                            {primaryOrder.customer.name}
                          </div>
                          <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                            {primaryOrder.customer.address}
                          </div>

                          {primaryOrder.is_cod && (
                            <div
                              style={{
                                marginTop: '0.75rem',
                                padding: '0.6rem 0.85rem',
                                backgroundColor: 'rgba(245, 166, 35, 0.1)',
                                border: '1px solid rgba(245, 166, 35, 0.3)',
                                borderRadius: 'var(--radius-md)',
                                display: 'flex',
                                justifyContent: 'space-between',
                                alignItems: 'center',
                              }}
                            >
                              <span style={{ fontSize: '0.78rem', fontWeight: 700 }}>💵 CASH ON DELIVERY (COD):</span>
                              <span style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--ink)' }}>
                                Collect ₹{primaryOrder.cod_amount}
                              </span>
                            </div>
                          )}

                          {/* Part B: Verified Drop Point Badge */}
                          {(primaryOrder.customer?.has_verified_pin || primaryOrder.has_verified_pin) && (
                            <div style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 5,
                              padding: '3px 8px',
                              borderRadius: 999,
                              backgroundColor: 'rgba(46, 125, 50, 0.1)',
                              color: 'var(--success)',
                              fontSize: '0.72rem',
                              fontWeight: 700,
                              marginTop: '0.5rem',
                            }}>
                              <Check size={12} strokeWidth={3} />
                              <span>Verified Drop Point on File</span>
                            </div>
                          )}

                          {/* Part B: Active Pin Info & Customer Status */}
                          {activePin && (
                            <div style={{
                              marginTop: '0.75rem',
                              padding: '0.55rem 0.75rem',
                              backgroundColor: 'rgba(235, 94, 40, 0.08)',
                              borderRadius: 'var(--radius-sm)',
                              border: '1px solid rgba(235, 94, 40, 0.25)',
                              fontSize: '0.78rem',
                            }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                <span style={{ fontWeight: 700, color: 'var(--primary)' }}>
                                  📍 Drop Point: {activePin.kind}
                                </span>
                                <span style={{
                                  padding: '2px 8px',
                                  borderRadius: 999,
                                  fontSize: '0.7rem',
                                  fontWeight: 800,
                                  backgroundColor: activePin.customer_status === 'APPROVED' ? 'rgba(46, 125, 50, 0.15)' :
                                                   activePin.customer_status === 'ADJUSTED' ? 'rgba(33, 150, 243, 0.15)' :
                                                   activePin.customer_status === 'REJECTED' ? 'rgba(229, 72, 77, 0.15)' : 'rgba(245, 166, 35, 0.15)',
                                  color: activePin.customer_status === 'APPROVED' ? 'var(--success)' :
                                         activePin.customer_status === 'ADJUSTED' ? '#1976d2' :
                                         activePin.customer_status === 'REJECTED' ? 'var(--danger)' : 'var(--warning)',
                                }}>
                                  {activePin.customer_status === 'APPROVED' ? 'Customer Approved ✓' :
                                   activePin.customer_status === 'ADJUSTED' ? 'Customer Adjusted 📍' :
                                   activePin.customer_status === 'REJECTED' ? 'Customer Rejected ✗' : 'Customer Status: PENDING'}
                                </span>
                              </div>
                              {(activePin.landmark || activePin.gate || activePin.floor || activePin.note) && (
                                <div style={{ marginTop: 4, color: 'var(--muted)', fontSize: '0.72rem' }}>
                                  {[
                                    activePin.landmark && `Landmark: ${activePin.landmark}`,
                                    activePin.gate && `Gate: ${activePin.gate}`,
                                    activePin.floor && `Floor: ${activePin.floor}`,
                                    activePin.note && `Note: ${activePin.note}`
                                  ].filter(Boolean).join(' • ')}
                                </div>
                              )}
                            </div>
                          )}

                          {/* Address Action Bar (Mark Drop Point / Wrong Address) */}
                          <div style={{ display: 'flex', gap: 8, marginTop: '0.75rem' }}>
                            <Button
                              variant="outline"
                              size="sm"
                              style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6, fontSize: '0.78rem' }}
                              onClick={() => setDropPointModalOpen(true)}
                            >
                              <MapPin size={14} color="var(--primary)" />
                              <span>{activePin ? 'Update Pin' : 'Mark Drop Point'}</span>
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6, fontSize: '0.78rem', borderColor: 'var(--warning)', color: 'var(--warning)' }}
                              onClick={() => setAddressIssueModalOpen(true)}
                            >
                              <AlertTriangle size={14} />
                              <span>Wrong Address</span>
                            </Button>
                          </div>

                          <div style={{ display: 'flex', gap: 10, marginTop: '1rem' }}>
                            <a
                              href={`https://www.google.com/maps/dir/?api=1&destination=${activePin?.lat ? activePin.lat : primaryOrder.customer.lat},${activePin?.lng ? activePin.lng : primaryOrder.customer.lng}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              style={{
                                flex: 1,
                                textDecoration: 'none',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                gap: 6,
                                padding: '0.75rem',
                                backgroundColor: 'var(--bg)',
                                border: '1px solid var(--border)',
                                borderRadius: 'var(--radius-md)',
                                fontWeight: 700,
                                fontSize: '0.85rem',
                                color: 'var(--ink)',
                              }}
                            >
                              <Navigation size={15} color="var(--primary)" />
                              <span>Navigate</span>
                            </a>

                            <Button
                              variant="primary"
                              style={{ flex: 1.5, padding: '0.75rem' }}
                              onClick={handleReachedCustomer}
                            >
                              Reached Customer
                            </Button>
                          </div>
                        </div>
                      )}

                      {/* STEP 5: REACHED CUSTOMER */}
                      {primaryOrder.delivery_step === 'REACHED_CUSTOMER' && (
                        <div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <div style={{ fontWeight: 800, fontSize: '0.95rem' }}>Step 4: At Customer Doorstep</div>
                            <div style={{ fontSize: '0.85rem', fontWeight: 800, color: 'var(--danger)' }}>
                              ⏳ {Math.floor(customerWaitSeconds / 60)}m {customerWaitSeconds % 60}s
                            </div>
                          </div>

                          <p style={{ fontSize: '0.8rem', color: 'var(--muted)', margin: '0.4rem 0 0' }}>
                            Ring the bell and request the 4-digit Delivery OTP from the customer.
                          </p>

                          <div style={{ display: 'flex', gap: 8, marginTop: '0.85rem' }}>
                            <Button
                              variant="outline"
                              style={{ flex: 1, fontSize: '0.75rem', padding: '0.5rem' }}
                              onClick={handleCustomerUnreachable}
                            >
                              ⚠️ Customer Unreachable
                            </Button>
                            {customerWaitSeconds >= 300 && (
                              <Button
                                variant="outline"
                                style={{ flex: 1, fontSize: '0.75rem', padding: '0.5rem', borderColor: 'var(--danger)', color: 'var(--danger)' }}
                                onClick={() => setUnreachableModalOpen(true)}
                              >
                                Unable to Deliver
                              </Button>
                            )}
                          </div>

                          <Button
                            variant="primary"
                            style={{ width: '100%', marginTop: '1rem', padding: '0.75rem' }}
                            onClick={() => {
                              setOtpDigits(['', '', '', '']);
                              setCodCashCollected(primaryOrder.is_cod ? String(primaryOrder.cod_amount) : '');
                              setDeliverOtpOpen(true);
                            }}
                          >
                            Enter OTP & Complete Delivery
                          </Button>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* ORDER HISTORY */}
            {orderTab === 'history' && (
              <div className="rider-orders-grid">
                {pastOrders.length === 0 ? (
                  <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--muted)' }}>
                    No delivered orders in history.
                  </div>
                ) : (
                  pastOrders.map((p) => (
                    <div
                      key={p.id}
                      onClick={() => setSelectedHistoryOrder(p)}
                      style={{
                        backgroundColor: 'var(--surface)',
                        borderRadius: 'var(--radius-md)',
                        padding: '0.9rem',
                        border: '1px solid var(--border)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        cursor: 'pointer',
                      }}
                    >
                      <div>
                        <div style={{ fontWeight: 800, fontSize: '0.9rem' }}>Order #{p.id}</div>
                        <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                          {p.restaurant_name} · {new Date(p.delivered_at).toLocaleDateString()}
                        </div>
                        <span style={{ fontSize: '0.7rem', color: 'var(--success)', fontWeight: 700 }}>
                          ✓ DELIVERED
                        </span>
                      </div>

                      <div style={{ textAlign: 'right' }}>
                        <div style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--success)' }}>
                          ₹{p.payout}
                        </div>
                        <div style={{ fontSize: '0.7rem', color: 'var(--muted)' }}>View details →</div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        )}

        {/* -------------------------------------------------------------------
            TAB 3: EARNINGS & INCENTIVES
        ------------------------------------------------------------------- */}
        {currentTab === 'earnings' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {/* 4-Card Responsive KPI Grid */}
            <div className="rider-grid-4col">
              <div style={{ backgroundColor: 'var(--surface)', padding: '1rem', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)', textAlign: 'center', boxShadow: 'var(--shadow-sm)' }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700 }}>TODAY'S PAYOUT</div>
                <div style={{ fontSize: '1.45rem', fontWeight: 900, color: 'var(--success)', marginTop: 4 }}>
                  ₹{earningsSummary?.today?.earnings || 0}
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 2 }}>
                  {earningsSummary?.today?.orders || 0} completed trips
                </div>
              </div>

              <div style={{ backgroundColor: 'var(--surface)', padding: '1rem', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)', textAlign: 'center', boxShadow: 'var(--shadow-sm)' }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700 }}>THIS WEEK</div>
                <div style={{ fontSize: '1.45rem', fontWeight: 900, color: 'var(--primary)', marginTop: 4 }}>
                  ₹{earningsSummary?.week?.earnings || 0}
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 2 }}>
                  {earningsSummary?.week?.orders || 0} completed trips
                </div>
              </div>

              <div style={{ backgroundColor: 'var(--surface)', padding: '1rem', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)', textAlign: 'center', boxShadow: 'var(--shadow-sm)' }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700 }}>THIS MONTH</div>
                <div style={{ fontSize: '1.45rem', fontWeight: 900, marginTop: 4 }}>
                  ₹{earningsSummary?.month?.earnings || 0}
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 2 }}>
                  {earningsSummary?.month?.orders || 0} completed trips
                </div>
              </div>

              <div style={{ backgroundColor: 'var(--surface)', padding: '1rem', borderRadius: 'var(--radius-lg)', border: `1.5px solid ${(cashData?.cash_in_hand || 0) >= (cashData?.cash_limit || 2000) ? 'var(--danger)' : 'var(--border)'}`, textAlign: 'center', boxShadow: 'var(--shadow-sm)' }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700 }}>FLOATING COD CASH</div>
                <div style={{ fontSize: '1.45rem', fontWeight: 900, color: (cashData?.cash_in_hand || 0) >= (cashData?.cash_limit || 2000) ? 'var(--danger)' : 'var(--ink)', marginTop: 4 }}>
                  ₹{cashData?.cash_in_hand || 0}
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 2 }}>
                  Limit: ₹{cashData?.cash_limit || 2000}
                </div>
              </div>
            </div>

            {/* 2-Column Responsive Section */}
            <div className="rider-grid-2col">
              {/* Left Column: Weekly Target Incentives & Formula */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div
                  style={{
                    backgroundColor: 'var(--surface)',
                    borderRadius: 'var(--radius-lg)',
                    padding: '1.25rem',
                    border: '1px solid var(--border)',
                    boxShadow: 'var(--shadow-sm)',
                  }}
                >
                  <div style={{ fontWeight: 800, fontSize: '0.98rem', marginBottom: '0.85rem' }}>
                    Weekly Target Incentives
                  </div>

                  {incentivesData?.weekly_plans?.length === 0 ? (
                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>No active incentive plans this week.</div>
                  ) : (
                    incentivesData?.weekly_plans?.map((plan) => (
                      <div key={plan.plan_id} style={{ marginBottom: '1rem' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', fontWeight: 700, marginBottom: 4 }}>
                          <span>{plan.name}</span>
                          <span style={{ color: 'var(--success)' }}>+₹{plan.reward} Bonus</span>
                        </div>
                        <div style={{ height: 8, backgroundColor: 'var(--bg)', borderRadius: 999, overflow: 'hidden' }}>
                          <div
                            style={{
                              height: '100%',
                              width: `${plan.progress_percentage}%`,
                              backgroundColor: plan.is_reward_paid ? 'var(--success)' : 'var(--primary)',
                              borderRadius: 999,
                            }}
                          />
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--muted)', marginTop: 3 }}>
                          <span>{plan.completed_orders} of {plan.target_orders} completed ({plan.progress_percentage}%)</span>
                          <span>{plan.is_reward_paid ? '✓ Paid' : `${plan.target_orders - plan.completed_orders} orders to milestone`}</span>
                        </div>
                      </div>
                    ))
                  )}
                </div>

                {/* Platform Earning Rates */}
                <div
                  style={{
                    backgroundColor: 'var(--surface)',
                    borderRadius: 'var(--radius-lg)',
                    padding: '1.25rem',
                    border: '1px solid var(--border)',
                    boxShadow: 'var(--shadow-sm)',
                  }}
                >
                  <div style={{ fontWeight: 800, fontSize: '0.95rem', marginBottom: '0.75rem' }}>
                    Transparent Earning Rates
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', fontSize: '0.8rem' }}>
                    <div style={{ backgroundColor: 'var(--bg)', padding: '0.65rem', borderRadius: 'var(--radius-sm)' }}>
                      <div style={{ color: 'var(--muted)', fontSize: '0.7rem' }}>BASE FARE</div>
                      <div style={{ fontWeight: 800, marginTop: 2 }}>₹25.00 / order</div>
                    </div>
                    <div style={{ backgroundColor: 'var(--bg)', padding: '0.65rem', borderRadius: 'var(--radius-sm)' }}>
                      <div style={{ color: 'var(--muted)', fontSize: '0.7rem' }}>DISTANCE RATE</div>
                      <div style={{ fontWeight: 800, marginTop: 2 }}>₹8.00 / km</div>
                    </div>
                    <div style={{ backgroundColor: 'var(--bg)', padding: '0.65rem', borderRadius: 'var(--radius-sm)' }}>
                      <div style={{ color: 'var(--muted)', fontSize: '0.7rem' }}>WAITING COMPENSATION</div>
                      <div style={{ fontWeight: 800, marginTop: 2 }}>₹1.50 / min (after 5m)</div>
                    </div>
                    <div style={{ backgroundColor: 'var(--bg)', padding: '0.65rem', borderRadius: 'var(--radius-sm)' }}>
                      <div style={{ color: 'var(--muted)', fontSize: '0.7rem' }}>PEAK / RAIN SURGE</div>
                      <div style={{ fontWeight: 800, marginTop: 2 }}>+₹10 - ₹15 / order</div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Right Column: Trip Earning Breakdown */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.25rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ fontWeight: 800, fontSize: '0.98rem', marginBottom: '0.85rem' }}>
                  Recent Delivery Payouts
                </div>

                {earningsBreakdown.length === 0 ? (
                  <div style={{ fontSize: '0.85rem', color: 'var(--muted)', textAlign: 'center', padding: '2rem' }}>
                    No recent earnings records. Complete orders to see detailed trip compensation here.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {earningsBreakdown.slice(0, 8).map((e) => (
                      <div
                        key={e.id}
                        style={{
                          padding: '0.75rem 0',
                          borderBottom: '1px solid var(--border)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                        }}
                      >
                        <div>
                          <div style={{ fontWeight: 700, fontSize: '0.88rem' }}>{e.restaurant_name}</div>
                          <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 2 }}>
                            Base: ₹{e.base_fare} · Dist: ₹{e.distance_fare} · Wait: ₹{e.waiting_pay} {e.tip > 0 && `· Tip: ₹${e.tip}`}
                          </div>
                        </div>
                        <div style={{ fontWeight: 900, fontSize: '1.05rem', color: 'var(--success)' }}>
                          ₹{e.total}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* -------------------------------------------------------------------
            TAB 4: HELP & SOS
        ------------------------------------------------------------------- */}
        {currentTab === 'help' && (
          <div className="rider-grid-2col">
            {/* Left Column: Emergency SOS & Hotlines */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {/* Big SOS Emergency Button */}
              <div
                style={{
                  backgroundColor: 'rgba(229,72,77,0.06)',
                  border: '2px dashed var(--danger)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.75rem 1.25rem',
                  textAlign: 'center',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  gap: '0.85rem',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <button
                  onMouseDown={handleSosStart}
                  onMouseUp={handleSosEnd}
                  onTouchStart={handleSosStart}
                  onTouchEnd={handleSosEnd}
                  style={{
                    width: 96,
                    height: 96,
                    borderRadius: '50%',
                    backgroundColor: 'var(--danger)',
                    color: '#fff',
                    border: 'none',
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 900,
                    fontSize: '1.3rem',
                    boxShadow: '0 8px 24px rgba(229,72,77,0.4)',
                    cursor: 'pointer',
                    userSelect: 'none',
                  }}
                >
                  <ShieldAlert size={32} />
                  <span>SOS</span>
                </button>
                <div>
                  <div style={{ fontWeight: 900, fontSize: '1rem', color: 'var(--danger)' }}>
                    HOLD 2 SECONDS FOR EMERGENCY
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 4, maxWidth: 360 }}>
                    Transmits your real-time GPS coordinates directly to Super Admin Control HQ and triggers immediate emergency protocol.
                  </div>
                </div>
              </div>

              {/* Emergency Helplines */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.25rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ fontWeight: 800, fontSize: '0.95rem', marginBottom: '0.85rem' }}>
                  24x7 Emergency Helplines
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', fontSize: '0.85rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span>🚓 Police Emergency</span>
                    <a href="tel:112" style={{ fontWeight: 800, color: 'var(--primary)', textDecoration: 'none' }}>112</a>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span>🚑 Medical Ambulance</span>
                    <a href="tel:108" style={{ fontWeight: 800, color: 'var(--primary)', textDecoration: 'none' }}>108</a>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0' }}>
                    <span>🛵 FoodZo Partner Support</span>
                    <a href="tel:1800366396" style={{ fontWeight: 800, color: 'var(--primary)', textDecoration: 'none' }}>1800-366-396</a>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Column: Support Tickets & Guidelines */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {/* Report an Issue Support Card */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.25rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ fontWeight: 800, fontSize: '0.98rem', marginBottom: '0.4rem' }}>
                  Need Help with an Order or Account?
                </div>
                <p style={{ fontSize: '0.82rem', color: 'var(--muted)', margin: '0 0 1.25rem' }}>
                  Report a vehicle breakdown, delivery address dispute, spilled package, or customer escalation. Our partner resolution desk assists immediately.
                </p>

                <Button
                  variant="primary"
                  style={{ width: '100%', padding: '0.75rem', fontWeight: 800 }}
                  onClick={() => setTicketModalOpen(true)}
                >
                  Create Support Ticket
                </Button>
              </div>

              {/* Quick Training & Safety FAQs */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.25rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ fontWeight: 800, fontSize: '0.95rem', marginBottom: '0.85rem' }}>
                  Captain Safety & Delivery Rules
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.8rem', color: 'var(--muted)' }}>
                  <div>• <strong>Helmet Mandatory:</strong> Always strap ISI helmet before starting navigation.</div>
                  <div>• <strong>Cash Safety:</strong> Deposit COD collections regularly to keep your balance under ₹2,000.</div>
                  <div>• <strong>OTP Handover:</strong> Never hand over food before verifying the 4-digit customer OTP.</div>
                  <div>• <strong>Masked Calls:</strong> Never ask customers for their private number; use in-app masked calling.</div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* -------------------------------------------------------------------
            TAB 5: PROFILE & SCORECARD
        ------------------------------------------------------------------- */}
        {currentTab === 'profile' && (
          <div className="rider-grid-2col">
            {/* Left Column: Captain Identity & Vehicle Details */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.5rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                  <div
                    style={{
                      width: 68,
                      height: 68,
                      borderRadius: '50%',
                      backgroundColor: 'var(--primary)',
                      color: '#fff',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontWeight: 800,
                      fontSize: '1.6rem',
                      overflow: 'hidden',
                      boxShadow: '0 4px 12px rgba(255,107,53,0.25)',
                    }}
                  >
                    {profileData?.photo_url ? (
                      <img src={profileData.photo_url} alt="Profile" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                    ) : (
                      profileData?.name?.charAt(0) || user?.username?.charAt(0) || 'R'
                    )}
                  </div>

                  <div>
                    <div style={{ fontWeight: 900, fontSize: '1.25rem', color: 'var(--ink)' }}>
                      {profileData?.name || user?.username}
                    </div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--muted)', marginTop: 2 }}>
                      {profileData?.vehicle_type} · {profileData?.vehicle_number}
                    </div>
                    <div style={{ display: 'inline-flex', alignItems: 'center', gap: 4, backgroundColor: 'rgba(27,166,114,0.12)', color: 'var(--success)', padding: '2px 8px', borderRadius: 999, fontSize: '0.72rem', fontWeight: 800, marginTop: 4 }}>
                      ✓ Approved FoodZo Delivery Partner
                    </div>
                  </div>
                </div>

                {/* Verified Documents */}
                <div style={{ marginTop: '1.25rem', paddingTop: '1.25rem', borderTop: '1px solid var(--border)' }}>
                  <div style={{ fontWeight: 800, fontSize: '0.85rem', marginBottom: '0.65rem' }}>
                    Compliance & Document Status
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.65rem', fontSize: '0.78rem' }}>
                    <div style={{ backgroundColor: 'var(--bg)', padding: '0.6rem', borderRadius: 'var(--radius-sm)', display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span style={{ color: 'var(--success)', fontWeight: 800 }}>✓</span>
                      <span>Driving Licence (Verified)</span>
                    </div>
                    <div style={{ backgroundColor: 'var(--bg)', padding: '0.6rem', borderRadius: 'var(--radius-sm)', display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span style={{ color: 'var(--success)', fontWeight: 800 }}>✓</span>
                      <span>Vehicle RC (Verified)</span>
                    </div>
                  </div>
                </div>

                {/* Sign Out Button */}
                <div style={{ marginTop: '1.5rem' }}>
                  <Button
                    variant="outline"
                    style={{ width: '100%', borderColor: 'var(--danger)', color: 'var(--danger)', fontWeight: 800 }}
                    onClick={logout}
                  >
                    Sign Out of Captain App
                  </Button>
                </div>
              </div>
            </div>

            {/* Right Column: Scorecard & Bank Details */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {/* Performance Scorecard */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.5rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ fontWeight: 800, fontSize: '0.98rem', marginBottom: '1rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>Performance Scorecard</span>
                  <span style={{ backgroundColor: 'rgba(255,107,53,0.1)', color: 'var(--primary)', padding: '3px 9px', borderRadius: 999, fontSize: '0.75rem', fontWeight: 800 }}>
                    Gold Partner Tier
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10, textAlign: 'center' }}>
                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.85rem 0.5rem', borderRadius: 'var(--radius-md)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--muted)', fontWeight: 700 }}>ACCEPTANCE</div>
                    <div style={{ fontSize: '1.3rem', fontWeight: 900, color: (profileData?.acceptance_rate || 100) >= 60 ? 'var(--success)' : 'var(--danger)', marginTop: 2 }}>
                      {profileData?.acceptance_rate || 100}%
                    </div>
                  </div>

                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.85rem 0.5rem', borderRadius: 'var(--radius-md)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--muted)', fontWeight: 700 }}>RATING</div>
                    <div style={{ fontSize: '1.3rem', fontWeight: 900, color: 'var(--primary)', marginTop: 2 }}>
                      ★ {profileData?.rating || '5.0'}
                    </div>
                  </div>

                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.85rem 0.5rem', borderRadius: 'var(--radius-md)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--muted)', fontWeight: 700 }}>DELIVERIES</div>
                    <div style={{ fontSize: '1.3rem', fontWeight: 900, marginTop: 2 }}>
                      {profileData?.total_completed_orders || 0}
                    </div>
                  </div>
                </div>
              </div>

              {/* Settlement & Banking */}
              <div
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1.5rem',
                  border: '1px solid var(--border)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ fontWeight: 800, fontSize: '0.98rem', marginBottom: '0.85rem' }}>
                  Bank Settlement & Contact Details
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.82rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--muted)' }}>Bank Account</span>
                    <span style={{ fontWeight: 700 }}>{profileData?.bank_masked || 'HDFC Bank •••• 4821'}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--muted)' }}>UPI ID</span>
                    <span style={{ fontWeight: 700 }}>{user?.username || 'rider1'}@upi</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--muted)' }}>Emergency Contact</span>
                    <span style={{ fontWeight: 700 }}>{profileData?.emergency_contact || '+91 98765 00000'}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0' }}>
                    <span style={{ color: 'var(--muted)' }}>Settlement Cycle</span>
                    <span style={{ fontWeight: 700, color: 'var(--success)' }}>Weekly Direct Deposit (Tuesday)</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* -------------------------------------------------------------------
          INCOMING ORDER REQUEST FULL-SCREEN MODAL
      ------------------------------------------------------------------- */}
      <AnimatePresence>
        {activeOffer && (
          <motion.div
            initial={{ opacity: 0, y: 100 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 100 }}
            style={{
              position: 'fixed',
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              zIndex: 9999,
              backgroundColor: 'rgba(0,0,0,0.85)',
              backdropFilter: 'blur(8px)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '1.5rem',
            }}
          >
            <div
              style={{
                width: '100%',
                maxWidth: 380,
                backgroundColor: 'var(--surface)',
                borderRadius: 'var(--radius-xl)',
                padding: '1.5rem',
                display: 'flex',
                flexDirection: 'column',
                gap: '1rem',
                border: '2px solid var(--primary)',
                boxShadow: '0 20px 40px rgba(0,0,0,0.5)',
              }}
            >
              {/* Countdown Header */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <span style={{ width: 10, height: 10, borderRadius: '50%', backgroundColor: 'var(--danger)' }} />
                  <span style={{ fontWeight: 800, fontSize: '0.85rem', color: 'var(--danger)' }}>NEW ORDER REQUEST</span>
                </div>

                <div
                  style={{
                    width: 36,
                    height: 36,
                    borderRadius: '50%',
                    backgroundColor: 'rgba(255,107,53,0.15)',
                    color: 'var(--primary)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 900,
                    fontSize: '1rem',
                  }}
                >
                  {offerCountdown}s
                </div>
              </div>

              {/* Estimated Payout */}
              <div
                style={{
                  backgroundColor: 'var(--bg)',
                  borderRadius: 'var(--radius-md)',
                  padding: '1rem',
                  textAlign: 'center',
                }}
              >
                <div style={{ fontSize: '0.75rem', color: 'var(--muted)', fontWeight: 600 }}>ESTIMATED PAYOUT</div>
                <div style={{ fontSize: '2rem', fontWeight: 900, color: 'var(--success)', marginTop: 2 }}>
                  ₹{activeOffer.estimated_payout}
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 2 }}>
                  Base ₹{activeOffer.base_fare} + Dist ₹{activeOffer.distance_fare} + Incentive
                </div>
              </div>

              {/* Pickup & Drop Distances */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <div style={{ width: 12, height: 12, borderRadius: '50%', backgroundColor: 'var(--primary)' }} />
                  <div>
                    <div style={{ fontWeight: 800, fontSize: '0.95rem' }}>{activeOffer.restaurant_name}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                      Pickup: ~{activeOffer.pickup_distance_km} km away
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <div style={{ width: 12, height: 12, borderRadius: '50%', backgroundColor: 'var(--success)' }} />
                  <div>
                    <div style={{ fontWeight: 800, fontSize: '0.95rem' }}>Drop: {activeOffer.drop_area}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                      Distance: ~{activeOffer.drop_distance_km} km · {activeOffer.items_count} items
                    </div>
                  </div>
                </div>
              </div>

              {/* COD tag */}
              {activeOffer.is_cod && (
                <div style={{ padding: '0.5rem', backgroundColor: 'rgba(245,166,35,0.1)', borderRadius: 'var(--radius-sm)', fontSize: '0.78rem', fontWeight: 700, color: 'var(--warning)', textAlign: 'center' }}>
                  💵 Cash on Delivery: Collect ₹{activeOffer.cod_cash_to_collect}
                </div>
              )}

              {/* Action Buttons */}
              <div style={{ display: 'flex', gap: 10, marginTop: '0.5rem' }}>
                <Button
                  variant="outline"
                  style={{ flex: 1, padding: '0.75rem' }}
                  onClick={() => setDeclineReasonModal(true)}
                >
                  Decline
                </Button>
                <Button
                  variant="primary"
                  style={{ flex: 2, padding: '0.75rem', fontSize: '1rem', fontWeight: 800 }}
                  onClick={() => handleAcceptOffer(activeOffer.id)}
                >
                  Accept Order
                </Button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* -------------------------------------------------------------------
          DECLINE REASON MODAL
      ------------------------------------------------------------------- */}
      {declineReasonModal && (
        <Modal isOpen={true} onClose={() => setDeclineReasonModal(false)} title="Decline Delivery Offer">
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <p style={{ fontSize: '0.82rem', color: 'var(--muted)', margin: 0 }}>
              Please select a reason. Declining offers may reduce your acceptance rating.
            </p>
            {declineReasons.map((r) => (
              <button
                key={r}
                onClick={() => handleDeclineOffer(r)}
                style={{
                  textAlign: 'left',
                  padding: '0.75rem',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: 'var(--surface)',
                  border: '1px solid var(--border)',
                  fontSize: '0.82rem',
                  cursor: 'pointer',
                  fontWeight: 600,
                }}
              >
                {r}
              </button>
            ))}
          </div>
        </Modal>
      )}

      {/* -------------------------------------------------------------------
          PICKUP VERIFICATION MODAL
      ------------------------------------------------------------------- */}
      {pickupVerifyOpen && primaryOrder && (
        <Modal isOpen={true} onClose={() => setPickupVerifyOpen(false)} title="Verify Food Pickup">
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ fontSize: '0.82rem', color: 'var(--muted)', margin: 0 }}>
              Verify the order ID token and match items with the restaurant kitchen staff.
            </p>

            <div>
              <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: 4 }}>
                Enter Order ID Token to confirm:
              </label>
              <input
                type="text"
                placeholder={`Type #${primaryOrder.id}`}
                value={pickupOrderIdInput}
                onChange={(e) => setPickupOrderIdInput(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.65rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  backgroundColor: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '1rem',
                  fontWeight: 700,
                }}
              />
            </div>

            <div>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: 4 }}>Checklist ({primaryOrder.items?.length || 0} items):</div>
              {primaryOrder.items?.map((it, i) => (
                <label key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.82rem', padding: '0.35rem 0', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={Boolean(pickupItemsChecked[i])}
                    onChange={(e) => setPickupItemsChecked({ ...pickupItemsChecked, [i]: e.target.checked })}
                  />
                  <span>{it.quantity}x {it.name}</span>
                </label>
              ))}
            </div>

            <Button
              variant="primary"
              style={{ width: '100%', padding: '0.75rem', marginTop: 10 }}
              onClick={handleConfirmPickup}
            >
              Confirm Picked Up
            </Button>
          </div>
        </Modal>
      )}

      {/* -------------------------------------------------------------------
          DELIVERY 4-BOX OTP & COD CASH CONFIRMATION MODAL
      ------------------------------------------------------------------- */}
      {deliverOtpOpen && primaryOrder && (
        <Modal isOpen={true} onClose={() => setDeliverOtpOpen(false)} title="Complete Delivery">
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '0.85rem', fontWeight: 700 }}>Ask customer for 4-digit OTP:</div>
              <div style={{ display: 'flex', justifyContent: 'center', gap: 10, marginTop: '0.75rem' }}>
                {[0, 1, 2, 3].map((idx) => (
                  <input
                    key={idx}
                    id={`otp-box-${idx}`}
                    type="text"
                    maxLength={1}
                    value={otpDigits[idx]}
                    onChange={(e) => {
                      const val = e.target.value;
                      const next = [...otpDigits];
                      next[idx] = val;
                      setOtpDigits(next);
                      if (val && idx < 3) {
                        document.getElementById(`otp-box-${idx + 1}`)?.focus();
                      }
                    }}
                    style={{
                      width: 50,
                      height: 55,
                      textAlign: 'center',
                      fontSize: '1.5rem',
                      fontWeight: 800,
                      borderRadius: 'var(--radius-md)',
                      border: '2px solid var(--border)',
                      backgroundColor: 'var(--bg)',
                      color: 'var(--ink)',
                    }}
                  />
                ))}
              </div>
            </div>

            {primaryOrder.is_cod && (
              <div style={{ backgroundColor: 'rgba(245,166,35,0.08)', padding: '0.85rem', borderRadius: 'var(--radius-md)', border: '1px solid rgba(245,166,35,0.2)' }}>
                <div style={{ fontSize: '0.78rem', fontWeight: 700 }}>Confirm Cash Collected:</div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 4 }}>
                  <span style={{ fontSize: '1.1rem', fontWeight: 800 }}>₹</span>
                  <input
                    type="number"
                    value={codCashCollected}
                    onChange={(e) => setCodCashCollected(e.target.value)}
                    style={{
                      padding: '0.45rem',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border)',
                      backgroundColor: 'var(--bg)',
                      color: 'var(--ink)',
                      fontWeight: 800,
                      fontSize: '1rem',
                      width: 120,
                    }}
                  />
                  <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>(Must match ₹{primaryOrder.cod_amount})</span>
                </div>
              </div>
            )}

            <Button
              variant="primary"
              loading={deliverSubmitting}
              style={{ width: '100%', padding: '0.75rem', fontSize: '1rem', fontWeight: 800 }}
              onClick={handleDeliverOrder}
            >
              Verify OTP & Deliver
            </Button>
          </div>
        </Modal>
      )}

      {/* -------------------------------------------------------------------
          SUCCESS CELEBRATION MODAL
      ------------------------------------------------------------------- */}
      {celebrationOpen && celebrationData && (
        <Modal isOpen={true} onClose={() => setCelebrationOpen(false)} title="Delivery Completed! 🎉">
          <div style={{ textAlign: 'center', display: 'flex', flexDirection: 'column', gap: '1rem', padding: '1rem 0' }}>
            <div style={{ fontSize: '3.5rem' }}>💰</div>
            <div>
              <div style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>You Earned</div>
              <div style={{ fontSize: '2.5rem', fontWeight: 900, color: 'var(--success)' }}>
                ₹{celebrationData.payout}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 2 }}>
                Credited directly to your FoodZo partner wallet.
              </div>
            </div>

            {celebrationData.cod_mismatch && (
              <div style={{ padding: '0.5rem', backgroundColor: 'rgba(229,72,77,0.1)', color: 'var(--danger)', borderRadius: 'var(--radius-sm)', fontSize: '0.75rem' }}>
                ⚠️ Note: COD amount mismatch recorded and reported for audit.
              </div>
            )}

            <Button
              variant="primary"
              style={{ width: '100%', padding: '0.75rem' }}
              onClick={() => {
                setCelebrationOpen(false);
                setCurrentTab('home');
              }}
            >
              Back to Home / Next Order
            </Button>
          </div>
        </Modal>
      )}

      {/* -------------------------------------------------------------------
          IN-APP CHAT MODAL
      ------------------------------------------------------------------- */}
      {chatModalOpen && (
        <Modal isOpen={true} onClose={() => setChatModalOpen(false)} title="Chat with Customer">
          <div style={{ display: 'flex', flexDirection: 'column', height: 360 }}>
            <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 8, paddingRight: 4 }}>
              {chatMessages.length === 0 ? (
                <div style={{ textAlign: 'center', color: 'var(--muted)', fontSize: '0.8rem', marginTop: '2rem' }}>
                  No messages yet. Send a quick update.
                </div>
              ) : (
                chatMessages.map((m) => (
                  <div
                    key={m.id}
                    style={{
                      alignSelf: m.sender_role === 'RIDER' ? 'flex-end' : 'flex-start',
                      backgroundColor: m.sender_role === 'RIDER' ? 'var(--primary)' : 'var(--surface)',
                      color: m.sender_role === 'RIDER' ? '#fff' : 'var(--ink)',
                      padding: '0.5rem 0.8rem',
                      borderRadius: 'var(--radius-md)',
                      maxWidth: '75%',
                      fontSize: '0.82rem',
                    }}
                  >
                    <div>{m.text}</div>
                    <div style={{ fontSize: '0.65rem', opacity: 0.8, textAlign: 'right', marginTop: 2 }}>
                      {new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                  </div>
                ))
              )}
            </div>

            <div style={{ display: 'flex', gap: 8, marginTop: '0.75rem', paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
              <input
                type="text"
                placeholder="Type message to customer..."
                value={newChatText}
                onChange={(e) => setNewChatText(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSendChatMessage()}
                style={{
                  flex: 1,
                  padding: '0.6rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  backgroundColor: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '0.85rem',
                }}
              />
              <Button variant="primary" icon={<Send size={14} />} onClick={handleSendChatMessage}>
                Send
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* -------------------------------------------------------------------
          MASKED PROXY CALL MODAL
      ------------------------------------------------------------------- */}
      {callModalOpen && maskedCallData && (
        <Modal isOpen={true} onClose={() => setCallModalOpen(false)} title="Secure Masked Call">
          <div style={{ textAlign: 'center', display: 'flex', flexDirection: 'column', gap: '1rem', padding: '1rem 0' }}>
            <div style={{ fontSize: '2.5rem' }}>🛡️</div>
            <div>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Connecting via Protected Relay</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 800, marginTop: 4 }}>
                {maskedCallData.display_number}
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 4 }}>
                Your private phone number is completely masked and protected.
              </div>
            </div>

            <a
              href={`tel:${maskedCallData.proxy_number}`}
              style={{
                textDecoration: 'none',
                backgroundColor: 'var(--success)',
                color: '#fff',
                padding: '0.75rem',
                borderRadius: 'var(--radius-md)',
                fontWeight: 800,
                fontSize: '0.95rem',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 8,
              }}
            >
              <Phone size={16} />
              <span>Call via Secure Proxy</span>
            </a>
          </div>
        </Modal>
      )}

      {/* -------------------------------------------------------------------
          SUPPORT TICKET MODAL
      ------------------------------------------------------------------- */}
      {ticketModalOpen && (
        <Modal isOpen={true} onClose={() => setTicketModalOpen(false)} title="Report an Issue">
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div>
              <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: 4 }}>
                Issue Category:
              </label>
              <select
                value={ticketType}
                onChange={(e) => setTicketType(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.6rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  backgroundColor: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '0.85rem',
                }}
              >
                <option value="ORDER">Order or Packaging Issue</option>
                <option value="PAYMENT">Cash / Payout Issue</option>
                <option value="ACCOUNT">Account / Document Issue</option>
                <option value="OTHER">Other Emergency or Safety</option>
              </select>
            </div>

            <div>
              <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: 4 }}>
                Describe what happened:
              </label>
              <textarea
                rows={4}
                placeholder="Give details so our partner helpdesk can assist immediately..."
                value={ticketMessage}
                onChange={(e) => setTicketMessage(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.6rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  backgroundColor: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '0.85rem',
                }}
              />
            </div>

            <Button variant="primary" style={{ width: '100%', padding: '0.75rem' }} onClick={handleCreateTicket}>
              Submit Issue Ticket
            </Button>
          </div>
        </Modal>
      )}

      {/* -------------------------------------------------------------------
          RIDER DROP POINT MODAL (Part B)
      ------------------------------------------------------------------- */}
      {dropPointModalOpen && primaryOrder && (
        <RiderDropPointModal
          open={dropPointModalOpen}
          order={primaryOrder}
          initialPin={activePin}
          onClose={() => setDropPointModalOpen(false)}
          onPinSaved={(savedPin) => {
            setActivePin(savedPin);
            fetchOrderPins();
          }}
        />
      )}

      {/* -------------------------------------------------------------------
          RIDER ADDRESS DIFFICULTY / ISSUE MODAL (Part B)
      ------------------------------------------------------------------- */}
      {addressIssueModalOpen && primaryOrder && (
        <RiderAddressIssueModal
          open={addressIssueModalOpen}
          order={primaryOrder}
          onClose={() => setAddressIssueModalOpen(false)}
          onIssueReported={() => {
            fetchOrderPins();
          }}
        />
      )}

      {/* -------------------------------------------------------------------
          BOTTOM NAVIGATION BAR (Mobile view only - hidden on laptop/desktop)
      ------------------------------------------------------------------- */}
      <nav className="rider-bottom-nav">
        {[
          { key: 'home', label: 'Home', icon: Bike },
          { key: 'orders', label: 'Orders', icon: Clock, badge: activeOrders.length },
          { key: 'earnings', label: 'Earnings', icon: DollarSign },
          { key: 'help', label: 'Help', icon: HelpCircle },
          { key: 'profile', label: 'Profile', icon: User },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = currentTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setCurrentTab(tab.key)}
              style={{
                background: 'none',
                border: 'none',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                color: isActive ? 'var(--primary)' : 'var(--muted)',
                cursor: 'pointer',
                fontSize: '0.68rem',
                fontWeight: isActive ? 800 : 500,
                position: 'relative',
                transition: 'color 0.15s ease',
              }}
            >
              <Icon size={20} strokeWidth={isActive ? 2.5 : 1.8} />
              <span style={{ marginTop: 2 }}>{tab.label}</span>
              {tab.badge > 0 && (
                <span
                  style={{
                    position: 'absolute',
                    top: 8,
                    right: '25%',
                    backgroundColor: 'var(--primary)',
                    color: '#fff',
                    borderRadius: 999,
                    fontSize: '0.65rem',
                    fontWeight: 800,
                    padding: '0.1rem 0.35rem',
                  }}
                >
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Responsive Layout & Accessibility CSS */}
      <style>{`
        .rider-page-root {
          width: 100%;
          min-height: 100vh;
          background-color: var(--bg);
          color: var(--ink);
          display: flex;
          flex-direction: column;
        }
        .rider-header {
          position: sticky;
          top: 0;
          z-index: 80;
          background-color: var(--surface);
          border-bottom: 1px solid var(--border);
          padding: 0.75rem 1.5rem;
          display: flex;
          alignItems: center;
          justify-content: space-between;
          width: 100%;
          box-shadow: var(--shadow-sm);
        }
        .rider-desktop-tabs {
          display: none;
        }
        .rider-desktop-kpi {
          display: none;
        }
        .rider-desktop-logout {
          display: none;
        }
        .rider-bottom-nav {
          position: fixed;
          bottom: 0;
          left: 0;
          right: 0;
          width: 100%;
          background-color: var(--surface);
          border-top: 1px solid var(--border);
          display: grid;
          grid-template-columns: repeat(5, 1fr);
          height: 64px;
          z-index: 90;
        }
        .rider-container {
          width: 100%;
          max-width: 1380px;
          margin: 0 auto;
          padding: 1.5rem 2rem 4rem;
          flex: 1;
          display: flex;
          flex-direction: column;
          gap: 1.5rem;
        }
        .rider-grid-2col {
          display: grid;
          grid-template-columns: 1fr;
          gap: 1.25rem;
        }
        .rider-grid-4col {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 1rem;
        }
        .rider-orders-grid {
          display: flex;
          flex-direction: column;
          gap: 1rem;
        }

        @media (min-width: 768px) {
          .rider-desktop-tabs {
            display: flex;
            align-items: center;
            gap: 0.35rem;
            background-color: var(--bg);
            padding: 0.3rem 0.5rem;
            border-radius: var(--radius-pill);
            border: 1px solid var(--border);
          }
          .rider-desktop-kpi {
            display: flex;
            align-items: center;
            gap: 0.75rem;
          }
          .rider-desktop-logout {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.4rem 0.75rem;
            border-radius: var(--radius-md);
            border: 1px solid var(--border);
            background-color: var(--surface);
            color: var(--danger);
            font-size: 0.78rem;
            font-weight: 700;
            cursor: pointer;
            transition: all 0.15s ease;
          }
          .rider-desktop-logout:hover {
            background-color: rgba(229, 72, 77, 0.08);
          }
          .rider-bottom-nav {
            display: none !important;
          }
          .rider-grid-4col {
            grid-template-columns: repeat(4, 1fr);
          }
          .rider-orders-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
            gap: 1.25rem;
          }
          .rider-grid-2col {
            grid-template-columns: 1fr 1fr;
          }
        }

        @media (min-width: 1024px) {
          .rider-home-grid {
            display: grid;
            grid-template-columns: minmax(0, 1.65fr) minmax(340px, 1fr);
            gap: 1.5rem;
            align-items: start;
          }
        }
        @media (max-width: 1023px) {
          .rider-home-grid {
            display: flex;
            flex-direction: column;
            gap: 1.25rem;
          }
        }

        @media (max-width: 767px) {
          .rider-container {
            padding: 0.75rem 0.75rem 5.5rem;
          }
        }

        @media (prefers-reduced-motion: reduce) {
          * {
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: 0.01ms !important;
          }
        }
      `}</style>
    </div>
  );
}

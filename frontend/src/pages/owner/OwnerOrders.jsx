import React, { useState, useEffect, useRef } from 'react';
import {
  Download, Search, RefreshCw, Volume2, VolumeX, AlertCircle,
  Clock, ChefHat, CheckCircle2, Bike, Check, Eye, X, Power,
  ChevronRight, Calendar, ArrowRight, Phone, MapPin
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

// Web Audio sound synthesizer for order chime
class ChimeManager {
  constructor() {
    this.ctx = null;
    this.loopInterval = null;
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

  playSingleBeep() {
    try {
      this.init();
      if (!this.ctx) return;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();

      osc.type = 'triangle';
      osc.frequency.setValueAtTime(587.33, this.ctx.currentTime); // D5
      osc.frequency.setValueAtTime(880, this.ctx.currentTime + 0.14); // A5

      gain.gain.setValueAtTime(0.25, this.ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + 0.55);

      osc.connect(gain);
      gain.connect(this.ctx.destination);

      osc.start();
      osc.stop(this.ctx.currentTime + 0.55);
    } catch {}
  }

  startLoop() {
    if (this.loopInterval) return;
    this.playSingleBeep();
    this.loopInterval = setInterval(() => {
      this.playSingleBeep();
    }, 3500);
  }

  stopLoop() {
    if (this.loopInterval) {
      clearInterval(this.loopInterval);
      this.loopInterval = null;
    }
  }
}

const chimeManager = new ChimeManager();

export default function OwnerOrders() {
  const [activeTab, setActiveTab] = useState('kanban'); // 'kanban' | 'history'
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [lastSyncTime, setLastSyncTime] = useState(null);
  const [isMuted, setIsMuted] = useState(false);

  // Search & History Filter
  const [search, setSearch] = useState('');
  const [historyStatusFilter, setHistoryStatusFilter] = useState('ALL');

  // Modals
  const [actionModal, setActionModal] = useState(null); // 'accept' | 'reject' | 'details'
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [acceptPrepTime, setAcceptPrepTime] = useState(20);
  const [rejectReason, setRejectReason] = useState('');
  const [customReject, setCustomReject] = useState('');
  const [submittingAction, setSubmittingAction] = useState(false);

  const lastFetchIsoRef = useRef(null);
  const ordersRef = useRef(orders);
  ordersRef.current = orders;

  const quickPrepChips = [10, 15, 20, 25, 30, 45];
  const quickRejectReasons = [
    'Kitchen is currently overwhelmed with orders',
    'Out of key ingredients for items ordered',
    'Store closing early / maintenance',
    'Item no longer available on menu',
  ];

  // Fetch orders from API
  const fetchOrders = async (initial = false) => {
    try {
      const params = {};
      // If doing incremental polling, pass updated_after
      if (!initial && lastFetchIsoRef.current) {
        params.updated_after = lastFetchIsoRef.current;
      }

      const res = await api.get('owner/orders/', { params });
      const fetched = res.data;
      lastFetchIsoRef.current = new Date().toISOString();
      setLastSyncTime(new Date().toLocaleTimeString());

      if (initial) {
        setOrders(fetched);
      } else if (fetched.length > 0) {
        // Merge updates without UI flicker
        setOrders((prev) => {
          const map = new Map(prev.map((o) => [o.id, o]));
          for (const item of fetched) {
            map.set(item.id, item);
          }
          return Array.from(map.values()).sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
        });
      }
    } catch {
    } finally {
      if (initial) setLoading(false);
    }
  };

  // Setup 5s Polling with visibility detection
  useEffect(() => {
    fetchOrders(true);

    const poll = () => {
      if (!document.hidden) {
        fetchOrders(false);
      }
    };

    const interval = setInterval(poll, 5000);
    const handleVisibility = () => {
      if (!document.hidden) {
        fetchOrders(false);
      }
    };

    document.addEventListener('visibilitychange', handleVisibility);
    return () => {
      clearInterval(interval);
      document.removeEventListener('visibilitychange', handleVisibility);
      chimeManager.stopLoop();
    };
  }, []);

  // Manage Sound alert for new placed orders
  const placedOrders = orders.filter((o) => o.status === 'PLACED');
  useEffect(() => {
    if (placedOrders.length > 0 && !isMuted) {
      chimeManager.startLoop();
    } else {
      chimeManager.stopLoop();
    }
  }, [placedOrders.length, isMuted]);

  // Handle Accept Order
  const handleAccept = async () => {
    if (!selectedOrder) return;
    setSubmittingAction(true);
    try {
      const res = await api.post(`owner/orders/${selectedOrder.id}/accept/`, {
        prep_time_min: Number(acceptPrepTime),
      });
      toast.success(`Order #${selectedOrder.id} accepted! Estimated prep: ${acceptPrepTime} mins.`);
      setActionModal(null);
      // Update local state immediately
      setOrders((prev) =>
        prev.map((o) =>
          o.id === selectedOrder.id
            ? { ...o, status: 'ACCEPTED', prep_time_min: acceptPrepTime, delivery_otp: res.data.delivery_otp }
            : o
        )
      );
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to accept order');
    } finally {
      setSubmittingAction(false);
    }
  };

  // Handle Reject Order
  const handleReject = async () => {
    if (!selectedOrder) return;
    const finalReason = customReject.trim() || rejectReason || 'Kitchen is currently unable to accept this order.';
    setSubmittingAction(true);
    try {
      await api.post(`owner/orders/${selectedOrder.id}/reject/`, {
        reason: finalReason,
      });
      toast.success(`Order #${selectedOrder.id} rejected.`);
      setActionModal(null);
      setOrders((prev) =>
        prev.map((o) =>
          o.id === selectedOrder.id ? { ...o, status: 'REJECTED', rejection_reason: finalReason } : o
        )
      );
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to reject order');
    } finally {
      setSubmittingAction(false);
    }
  };

  // Handle Advance Status (PREPARING or READY)
  const handleAdvance = async (orderId, targetStatus) => {
    try {
      if (targetStatus === 'PREPARING') {
        await api.post(`owner/orders/${orderId}/preparing/`);
        toast.success(`Order #${orderId} marked as PREPARING.`);
        setOrders((prev) =>
          prev.map((o) => (o.id === orderId ? { ...o, status: 'PREPARING' } : o))
        );
      } else if (targetStatus === 'READY') {
        const res = await api.post(`owner/orders/${orderId}/ready/`);
        toast.success(`Order #${orderId} marked as READY for pickup!`);
        setOrders((prev) =>
          prev.map((o) =>
            o.id === orderId
              ? { ...o, status: 'READY', delivery_otp: res.data.delivery_otp || o.delivery_otp }
              : o
          )
        );
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Status transition failed.');
    }
  };

  // CSV Export
  const handleExportCSV = async () => {
    try {
      const res = await api.get('owner/orders/export/', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `orders_export_${Date.now()}.csv`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success('CSV exported successfully!');
    } catch {
      toast.error('Failed to export CSV');
    }
  };

  // 6 Kanban Columns
  const acceptedOrders = orders.filter((o) => o.status === 'ACCEPTED');
  const preparingOrders = orders.filter((o) => o.status === 'PREPARING');
  const readyOrders = orders.filter((o) => o.status === 'READY');
  const withRiderOrders = orders.filter((o) => o.status === 'OUT_FOR_DELIVERY');
  const completedTodayOrders = orders.filter(
    (o) =>
      o.status === 'DELIVERED' &&
      new Date(o.created_at).toDateString() === new Date().toDateString()
  );

  const columns = [
    {
      id: 'PLACED',
      title: 'New Orders',
      count: placedOrders.length,
      orders: placedOrders,
      color: 'var(--danger)',
      bg: 'rgba(229, 72, 77, 0.08)',
      icon: AlertCircle,
    },
    {
      id: 'ACCEPTED',
      title: 'Accepted',
      count: acceptedOrders.length,
      orders: acceptedOrders,
      color: '#3B82F6',
      bg: 'rgba(59, 130, 246, 0.08)',
      icon: Check,
    },
    {
      id: 'PREPARING',
      title: 'Preparing',
      count: preparingOrders.length,
      orders: preparingOrders,
      color: '#F59E0B',
      bg: 'rgba(245, 158, 11, 0.08)',
      icon: ChefHat,
    },
    {
      id: 'READY',
      title: 'Ready for Pickup',
      count: readyOrders.length,
      orders: readyOrders,
      color: 'var(--success)',
      bg: 'rgba(27, 166, 114, 0.08)',
      icon: CheckCircle2,
    },
    {
      id: 'OUT_FOR_DELIVERY',
      title: 'With Rider',
      count: withRiderOrders.length,
      orders: withRiderOrders,
      color: '#8B5CF6',
      bg: 'rgba(139, 92, 246, 0.08)',
      icon: Bike,
    },
    {
      id: 'DELIVERED',
      title: 'Completed Today',
      count: completedTodayOrders.length,
      orders: completedTodayOrders,
      color: 'var(--muted)',
      bg: 'rgba(107, 114, 128, 0.08)',
      icon: CheckCircle2,
    },
  ];

  // Calculate elapsed time from placement (5 min countdown)
  const getElapsedSeconds = (createdAt) => {
    return Math.max(0, Math.floor((Date.now() - new Date(createdAt).getTime()) / 1000));
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Top Header Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Live Orders & Dispatch</h2>
            {placedOrders.length > 0 && (
              <span
                style={{
                  backgroundColor: 'var(--danger)',
                  color: '#fff',
                  fontSize: '0.75rem',
                  fontWeight: 800,
                  padding: '0.2rem 0.6rem',
                  borderRadius: 999,
                  animation: 'pulse 1.5s infinite',
                }}
              >
                {placedOrders.length} ACTION REQUIRED
              </span>
            )}
          </div>
          <p style={{ color: 'var(--muted)', fontSize: '0.82rem', margin: '0.2rem 0 0' }}>
            Live sync: {lastSyncTime || 'Connecting...'} • Auto-polls every 5s
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {/* Mute / Unmute Button */}
          <button
            onClick={() => {
              const next = !isMuted;
              setIsMuted(next);
              if (next) chimeManager.stopLoop();
              else chimeManager.playSingleBeep();
            }}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              padding: '0.45rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: isMuted ? 'rgba(229, 72, 77, 0.08)' : 'var(--surface)',
              color: isMuted ? 'var(--danger)' : 'var(--ink)',
              fontSize: '0.82rem',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            {isMuted ? <VolumeX size={16} /> : <Volume2 size={16} />}
            <span>{isMuted ? 'Muted' : 'Sound On'}</span>
          </button>

          {/* Mode Switcher Tabs */}
          <div style={{ display: 'flex', backgroundColor: 'var(--surface)', padding: 4, borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
            <button
              onClick={() => setActiveTab('kanban')}
              style={{
                padding: '0.4rem 0.85rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                backgroundColor: activeTab === 'kanban' ? 'var(--primary)' : 'transparent',
                color: activeTab === 'kanban' ? '#fff' : 'var(--muted)',
                fontWeight: 700,
                fontSize: '0.82rem',
                cursor: 'pointer',
              }}
            >
              Live Board
            </button>
            <button
              onClick={() => setActiveTab('history')}
              style={{
                padding: '0.4rem 0.85rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                backgroundColor: activeTab === 'history' ? 'var(--primary)' : 'transparent',
                color: activeTab === 'history' ? '#fff' : 'var(--muted)',
                fontWeight: 700,
                fontSize: '0.82rem',
                cursor: 'pointer',
              }}
            >
              Order History
            </button>
          </div>

          <Button variant="outline" icon={<Download size={15} />} onClick={handleExportCSV}>
            Export CSV
          </Button>
        </div>
      </div>

      {/* VIEW 1: KANBAN BOARD */}
      {activeTab === 'kanban' && (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))',
            gap: '1rem',
            alignItems: 'start',
          }}
        >
          {columns.map((col) => {
            const Icon = col.icon;
            return (
              <div
                key={col.id}
                style={{
                  backgroundColor: 'var(--surface)',
                  borderRadius: 'var(--radius-lg)',
                  border: '1px solid var(--border)',
                  display: 'flex',
                  flexDirection: 'column',
                  maxHeight: 'calc(100vh - 180px)',
                  overflow: 'hidden',
                }}
              >
                {/* Column Header */}
                <div
                  style={{
                    padding: '0.85rem 1rem',
                    borderBottom: `2px solid ${col.color}`,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    backgroundColor: col.bg,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 800, fontSize: '0.88rem', color: col.color }}>
                    <Icon size={16} />
                    <span>{col.title}</span>
                  </div>
                  <span
                    style={{
                      backgroundColor: col.color,
                      color: '#fff',
                      fontSize: '0.72rem',
                      fontWeight: 800,
                      padding: '0.1rem 0.5rem',
                      borderRadius: 999,
                    }}
                  >
                    {col.count}
                  </span>
                </div>

                {/* Orders List in Column */}
                <div style={{ padding: '0.85rem', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  {col.orders.length === 0 ? (
                    <div style={{ padding: '2.5rem 1rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.82rem' }}>
                      No orders in this state
                    </div>
                  ) : (
                    col.orders.map((o) => {
                      const elapsed = getElapsedSeconds(o.created_at);
                      const isStalePlaced = o.status === 'PLACED' && elapsed > 240;

                      return (
                        <div
                          key={o.id}
                          style={{
                            backgroundColor: 'var(--bg)',
                            borderRadius: 'var(--radius-md)',
                            border: `1.5px solid ${
                              o.status === 'PLACED'
                                ? isStalePlaced
                                  ? 'var(--danger)'
                                  : 'rgba(255, 107, 53, 0.5)'
                                : 'var(--border)'
                            }`,
                            padding: '0.85rem',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: '0.6rem',
                            boxShadow: o.status === 'PLACED' ? '0 4px 12px rgba(229, 72, 77, 0.12)' : 'none',
                            animation: o.status === 'PLACED' ? 'pulse-border 2s infinite' : 'none',
                          }}
                        >
                          {/* Card Header: Order ID & Time */}
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                            <div>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>#{o.id}</span>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setSelectedOrder(o);
                                    setActionModal('details');
                                  }}
                                  title="View Order Breakdown"
                                  style={{
                                    background: 'none',
                                    border: 'none',
                                    color: 'var(--muted)',
                                    cursor: 'pointer',
                                    padding: '2px',
                                    display: 'inline-flex',
                                    alignItems: 'center',
                                  }}
                                >
                                  <Eye size={14} />
                                </button>
                              </div>
                              <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
                                {new Date(o.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                              </div>
                            </div>

                            <div style={{ textAlign: 'right' }}>
                              <div style={{ fontWeight: 800, color: 'var(--primary)', fontSize: '0.95rem' }}>₹{o.total}</div>
                              <Badge variant={o.payment_method === 'COD' ? 'warning' : 'success'} size="sm">
                                {o.payment_method}
                              </Badge>
                            </div>
                          </div>

                          {/* Customer Info */}
                          <div style={{ fontSize: '0.8rem', borderTop: '1px dashed var(--border)', paddingTop: '0.4rem' }}>
                            <div style={{ fontWeight: 700, color: 'var(--ink)' }}>{o.customer_username}</div>
                            <div style={{ color: 'var(--muted)', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                              <Phone size={11} />
                              <span>{o.phone}</span>
                            </div>
                          </div>

                          {/* Items List */}
                          <div style={{ fontSize: '0.8rem', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                            {o.items?.map((it, idx) => (
                              <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--ink)' }}>
                                <span>
                                  <strong style={{ color: 'var(--primary)' }}>{it.quantity}x</strong> {it.menu_item_name}
                                  {it.variant_name && <span style={{ color: 'var(--muted)', fontSize: '0.72rem' }}> ({it.variant_name})</span>}
                                </span>
                                <span style={{ color: 'var(--muted)', fontSize: '0.75rem' }}>₹{it.price}</span>
                              </div>
                            ))}
                          </div>

                          {/* Notes if any */}
                          {o.instructions && (
                            <div style={{ backgroundColor: 'rgba(245, 166, 35, 0.08)', padding: '0.35rem 0.5rem', borderRadius: 'var(--radius-sm)', fontSize: '0.72rem', color: 'var(--warning)', fontStyle: 'italic' }}>
                              Note: {o.instructions}
                            </div>
                          )}

                          {/* Rider or OTP Badge */}
                          {o.delivery_partner_username && (
                            <div style={{ backgroundColor: 'rgba(139, 92, 246, 0.08)', padding: '0.35rem 0.5rem', borderRadius: 'var(--radius-sm)', fontSize: '0.75rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                              <span style={{ color: '#8B5CF6', fontWeight: 600 }}>Rider: {o.delivery_partner_username}</span>
                              {o.delivery_otp && (
                                <span style={{ fontWeight: 800, color: '#8B5CF6' }}>OTP: {o.delivery_otp}</span>
                              )}
                            </div>
                          )}

                          {/* Action Buttons strictly for valid next transitions */}
                          <div style={{ marginTop: '0.25rem', paddingTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
                            {/* NEW / PLACED: Accept or Reject */}
                            {o.status === 'PLACED' && (
                              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                                <Button
                                  variant="primary"
                                  size="sm"
                                  onClick={() => {
                                    setSelectedOrder(o);
                                    setActionModal('accept');
                                  }}
                                >
                                  Accept
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  style={{ color: 'var(--danger)', border: '1px solid var(--danger)' }}
                                  onClick={() => {
                                    setSelectedOrder(o);
                                    setActionModal('reject');
                                  }}
                                >
                                  Reject
                                </Button>
                              </div>
                            )}

                            {/* ACCEPTED: Start Preparing */}
                            {o.status === 'ACCEPTED' && (
                              <Button
                                variant="primary"
                                size="sm"
                                style={{ width: '100%' }}
                                icon={<ChefHat size={14} />}
                                onClick={() => handleAdvance(o.id, 'PREPARING')}
                              >
                                Start Preparing ({o.prep_time_min || 20}m)
                              </Button>
                            )}

                            {/* PREPARING: Mark Ready */}
                            {o.status === 'PREPARING' && (
                              <Button
                                variant="primary"
                                size="sm"
                                style={{ width: '100%', backgroundColor: 'var(--success)' }}
                                icon={<CheckCircle2 size={14} />}
                                onClick={() => handleAdvance(o.id, 'READY')}
                              >
                                Mark Ready
                              </Button>
                            )}

                            {/* READY: Waiting for Rider */}
                            {o.status === 'READY' && (
                              <div style={{ textAlign: 'center', fontSize: '0.75rem', color: 'var(--muted)', fontWeight: 600 }}>
                                {o.delivery_partner_username
                                  ? `Rider ${o.delivery_partner_username} arriving for pickup`
                                  : 'Waiting for delivery partner assignment...'}
                              </div>
                            )}

                            {/* WITH RIDER / OUT_FOR_DELIVERY */}
                            {o.status === 'OUT_FOR_DELIVERY' && (
                              <div style={{ textAlign: 'center', fontSize: '0.75rem', color: '#8B5CF6', fontWeight: 700 }}>
                                In Transit to Customer
                              </div>
                            )}

                            {/* DELIVERED */}
                            {o.status === 'DELIVERED' && (
                              <div style={{ textAlign: 'center', fontSize: '0.75rem', color: 'var(--success)', fontWeight: 600 }}>
                                Completed • Payment {o.payment_status}
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* VIEW 2: ORDER HISTORY TABLE */}
      {activeTab === 'history' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <Card style={{ padding: '0.85rem 1rem' }}>
            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
              <div style={{ flex: 1, minWidth: 200 }}>
                <Input
                  placeholder="Search by order ID, customer or phone..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  icon={<Search size={16} />}
                />
              </div>

              <div style={{ display: 'flex', gap: '0.3rem', overflowX: 'auto' }}>
                {['ALL', 'PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED', 'REJECTED'].map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setHistoryStatusFilter(st)}
                    style={{
                      padding: '0.4rem 0.75rem',
                      borderRadius: 'var(--radius-sm)',
                      border: 'none',
                      backgroundColor: historyStatusFilter === st ? 'var(--primary)' : 'var(--bg)',
                      color: historyStatusFilter === st ? '#fff' : 'var(--muted)',
                      fontWeight: 600,
                      fontSize: '0.78rem',
                      cursor: 'pointer',
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>
          </Card>

          <Card style={{ overflow: 'hidden' }}>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.88rem' }}>
                <thead>
                  <tr style={{ backgroundColor: 'var(--bg)', borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.78rem' }}>
                    <th style={{ padding: '0.85rem 1rem' }}>ORDER ID</th>
                    <th style={{ padding: '0.85rem 1rem' }}>DATE & TIME</th>
                    <th style={{ padding: '0.85rem 1rem' }}>CUSTOMER</th>
                    <th style={{ padding: '0.85rem 1rem' }}>ITEMS</th>
                    <th style={{ padding: '0.85rem 1rem' }}>TOTAL</th>
                    <th style={{ padding: '0.85rem 1rem' }}>STATUS</th>
                  </tr>
                </thead>
                <tbody>
                  {orders
                    .filter((o) => {
                      if (historyStatusFilter !== 'ALL' && o.status !== historyStatusFilter) return false;
                      if (search) {
                        const term = search.toLowerCase();
                        return (
                          String(o.id).includes(term) ||
                          o.customer_username?.toLowerCase().includes(term) ||
                          o.phone?.includes(term)
                        );
                      }
                      return true;
                    })
                    .map((o) => (
                      <tr key={o.id} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '0.85rem 1rem', fontWeight: 800 }}>#{o.id}</td>
                        <td style={{ padding: '0.85rem 1rem', color: 'var(--muted)', fontSize: '0.82rem' }}>
                          {new Date(o.created_at).toLocaleString()}
                        </td>
                        <td style={{ padding: '0.85rem 1rem' }}>
                          <div style={{ fontWeight: 600 }}>{o.customer_username}</div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>{o.phone}</div>
                        </td>
                        <td style={{ padding: '0.85rem 1rem', maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {o.items?.map((it) => `${it.quantity}x ${it.menu_item_name}`).join(', ')}
                        </td>
                        <td style={{ padding: '0.85rem 1rem', fontWeight: 800 }}>₹{o.total}</td>
                        <td style={{ padding: '0.85rem 1rem' }}>
                          <Badge variant={o.status === 'DELIVERED' ? 'success' : o.status === 'REJECTED' || o.status === 'CANCELLED' ? 'danger' : 'primary'} size="sm">
                            {o.status}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* ACCEPT ORDER MODAL WITH PREP TIME CHIPS */}
      {actionModal === 'accept' && selectedOrder && (
        <Modal
          isOpen={true}
          onClose={() => setActionModal(null)}
          title={`Accept Order #${selectedOrder.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {/* 5-minute Auto-cancel reminder */}
            <div style={{ backgroundColor: 'rgba(255, 107, 53, 0.08)', padding: '0.75rem', borderRadius: 'var(--radius-md)', border: '1px solid rgba(255, 107, 53, 0.2)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Clock size={16} color="var(--primary)" />
              <span style={{ fontSize: '0.8rem', color: 'var(--ink)' }}>
                Please set estimated preparation time for this order. Orders not accepted within 5 minutes auto-cancel.
              </span>
            </div>

            {/* Quick Prep Time Selector Chips */}
            <div>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 700, marginBottom: '0.5rem' }}>
                Estimated Kitchen Prep Time: {acceptPrepTime} mins
              </label>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                {quickPrepChips.map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setAcceptPrepTime(m)}
                    style={{
                      padding: '0.5rem 1rem',
                      borderRadius: 999,
                      border: acceptPrepTime === m ? '2px solid var(--primary)' : '1px solid var(--border)',
                      backgroundColor: acceptPrepTime === m ? 'rgba(255, 107, 53, 0.12)' : 'var(--surface)',
                      color: acceptPrepTime === m ? 'var(--primary)' : 'var(--ink)',
                      fontWeight: acceptPrepTime === m ? 800 : 600,
                      cursor: 'pointer',
                      fontSize: '0.85rem',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    +{m} mins
                  </button>
                ))}
              </div>
            </div>

            {/* Order Items Preview */}
            <div style={{ backgroundColor: 'var(--bg)', padding: '0.75rem', borderRadius: 'var(--radius-md)', fontSize: '0.82rem' }}>
              <div style={{ fontWeight: 700, marginBottom: '0.35rem' }}>Items to Prepare:</div>
              {selectedOrder.items?.map((it, idx) => (
                <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.2rem 0' }}>
                  <span>{it.quantity}x {it.menu_item_name} {it.variant_name ? `(${it.variant_name})` : ''}</span>
                  <span style={{ fontWeight: 600 }}>₹{it.price}</span>
                </div>
              ))}
            </div>

            {/* Modal Actions */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
              <Button variant="ghost" onClick={() => setActionModal(null)} disabled={submittingAction}>
                Cancel
              </Button>
              <Button variant="primary" onClick={handleAccept} disabled={submittingAction}>
                {submittingAction ? 'Accepting...' : `Confirm & Accept (${acceptPrepTime}m)`}
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* FULL ORDER DETAILS MODAL */}
      {actionModal === 'details' && selectedOrder && (
        <Modal
          isOpen={true}
          onClose={() => setActionModal(null)}
          title={`Order #${selectedOrder.id} Full Breakdown`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', fontSize: '0.85rem' }}>
            {/* Status & PIN Banner */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', backgroundColor: 'var(--bg)', padding: '0.75rem 1rem', borderRadius: 'var(--radius-md)' }}>
              <div>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Current Status: </span>
                <Badge variant={selectedOrder.status === 'DELIVERED' ? 'success' : selectedOrder.status === 'PLACED' ? 'danger' : 'primary'}>
                  {selectedOrder.status}
                </Badge>
              </div>
              {selectedOrder.delivery_otp && (
                <div style={{ fontWeight: 800, color: 'var(--primary)', fontSize: '0.95rem' }}>
                  Handover OTP: {selectedOrder.delivery_otp}
                </div>
              )}
            </div>

            {/* Customer & Delivery Destination */}
            <div style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '0.85rem' }}>
              <div style={{ fontWeight: 700, marginBottom: '0.35rem' }}>Customer & Delivery Info</div>
              <div style={{ color: 'var(--ink)', fontWeight: 600 }}>{selectedOrder.customer_username}</div>
              {selectedOrder.phone && (
                <div style={{ color: 'var(--muted)', marginTop: '0.2rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                  <Phone size={13} />
                  <a href={`tel:${selectedOrder.phone}`} style={{ color: 'var(--primary)', textDecoration: 'none' }}>
                    {selectedOrder.phone}
                  </a>
                </div>
              )}
              {selectedOrder.address && (
                <div style={{ color: 'var(--muted)', marginTop: '0.3rem', display: 'flex', alignItems: 'flex-start', gap: '0.3rem' }}>
                  <MapPin size={13} style={{ flexShrink: 0, marginTop: 2 }} />
                  <span>{selectedOrder.address}</span>
                </div>
              )}
              {selectedOrder.instructions && (
                <div style={{ marginTop: '0.4rem', color: 'var(--warning)', fontStyle: 'italic', backgroundColor: 'rgba(245, 166, 35, 0.08)', padding: '0.35rem 0.6rem', borderRadius: 'var(--radius-sm)' }}>
                  Cooking Instructions: "{selectedOrder.instructions}"
                </div>
              )}
            </div>

            {/* Delivery Partner Info */}
            {selectedOrder.delivery_partner_username && (
              <div style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '0.85rem', backgroundColor: 'rgba(139, 92, 246, 0.05)' }}>
                <div style={{ fontWeight: 700, color: '#8B5CF6', marginBottom: '0.2rem' }}>Assigned Delivery Partner</div>
                <div style={{ fontWeight: 600 }}>{selectedOrder.delivery_partner_username}</div>
                {selectedOrder.delivery_partner_phone && (
                  <div style={{ color: 'var(--muted)', fontSize: '0.8rem', marginTop: '0.2rem' }}>
                    Rider Phone: {selectedOrder.delivery_partner_phone}
                  </div>
                )}
              </div>
            )}

            {/* Dishes / Items */}
            <div style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '0.85rem' }}>
              <div style={{ fontWeight: 700, marginBottom: '0.4rem' }}>Dishes Ordered</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {selectedOrder.items?.map((it, idx) => (
                  <div key={idx} style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>
                      <strong style={{ color: 'var(--primary)' }}>{it.quantity}x</strong> {it.menu_item_name}
                      {it.variant_name && <span style={{ color: 'var(--muted)', fontSize: '0.78rem' }}> ({it.variant_name})</span>}
                    </span>
                    <span style={{ fontWeight: 600 }}>₹{it.price}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Bill Financials */}
            <div style={{ backgroundColor: 'var(--bg)', padding: '0.85rem', borderRadius: 'var(--radius-md)', display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--muted)' }}>Food Subtotal</span>
                <span>₹{selectedOrder.subtotal || selectedOrder.total}</span>
              </div>
              {Number(selectedOrder.discount) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)' }}>
                  <span>Coupon Discount ({selectedOrder.coupon_code || 'PROMO'})</span>
                  <span>-₹{selectedOrder.discount}</span>
                </div>
              )}
              {Number(selectedOrder.delivery_fee) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                  <span>Delivery Fee</span>
                  <span>₹{selectedOrder.delivery_fee}</span>
                </div>
              )}
              {Number(selectedOrder.tax) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                  <span>Taxes & GST (5%)</span>
                  <span>₹{selectedOrder.tax}</span>
                </div>
              )}
              {Number(selectedOrder.platform_fee) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                  <span>Packaging & Platform</span>
                  <span>₹{selectedOrder.platform_fee}</span>
                </div>
              )}
              <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 800, fontSize: '1.05rem', borderTop: '1px solid var(--border)', paddingTop: '0.4rem', marginTop: '0.2rem' }}>
                <span>Order Total</span>
                <span style={{ color: 'var(--primary)' }}>₹{selectedOrder.total}</span>
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.2rem' }}>
                Payment Method: {selectedOrder.payment_method} · Settlement: {selectedOrder.payment_status}
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '0.4rem' }}>
              <Button variant="primary" onClick={() => setActionModal(null)}>
                Close
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* REJECT ORDER MODAL */}
      {actionModal === 'reject' && selectedOrder && (
        <Modal
          isOpen={true}
          onClose={() => setActionModal(null)}
          title={`Reject Order #${selectedOrder.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <div style={{ backgroundColor: 'rgba(229, 72, 77, 0.08)', padding: '0.75rem', borderRadius: 'var(--radius-md)', border: '1px solid rgba(229, 72, 77, 0.2)', fontSize: '0.8rem', color: 'var(--danger)' }}>
              Note: Rejecting will immediately refund ₹{selectedOrder.total} to the customer's wallet or payment source.
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 700, marginBottom: '0.5rem' }}>
                Select Rejection Reason:
              </label>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {quickRejectReasons.map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => {
                      setRejectReason(r);
                      setCustomReject('');
                    }}
                    style={{
                      textAlign: 'left',
                      padding: '0.6rem 0.85rem',
                      borderRadius: 'var(--radius-md)',
                      border: rejectReason === r ? '2px solid var(--danger)' : '1px solid var(--border)',
                      backgroundColor: rejectReason === r ? 'rgba(229, 72, 77, 0.08)' : 'var(--surface)',
                      color: rejectReason === r ? 'var(--danger)' : 'var(--ink)',
                      fontWeight: rejectReason === r ? 700 : 500,
                      cursor: 'pointer',
                      fontSize: '0.82rem',
                    }}
                  >
                    {r}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 700, marginBottom: '0.35rem' }}>
                Or Custom Reason:
              </label>
              <Input
                placeholder="Enter specific note for customer..."
                value={customReject}
                onChange={(e) => {
                  setCustomReject(e.target.value);
                  setRejectReason('');
                }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
              <Button variant="ghost" onClick={() => setActionModal(null)} disabled={submittingAction}>
                Go Back
              </Button>
              <Button
                variant="primary"
                style={{ backgroundColor: 'var(--danger)' }}
                onClick={handleReject}
                disabled={submittingAction}
              >
                {submittingAction ? 'Rejecting...' : 'Confirm Rejection & Refund'}
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* FULL ORDER DETAILS MODAL */}
      {actionModal === 'details' && selectedOrder && (
        <Modal
          isOpen={true}
          onClose={() => setActionModal(null)}
          title={`Order #${selectedOrder.id} Full Breakdown`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', fontSize: '0.85rem' }}>
            {/* Status & PIN Banner */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', backgroundColor: 'var(--bg)', padding: '0.75rem 1rem', borderRadius: 'var(--radius-md)' }}>
              <div>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Current Status: </span>
                <Badge variant={selectedOrder.status === 'DELIVERED' ? 'success' : selectedOrder.status === 'PLACED' ? 'danger' : 'primary'}>
                  {selectedOrder.status}
                </Badge>
              </div>
              {selectedOrder.delivery_otp && (
                <div style={{ fontWeight: 800, color: 'var(--primary)', fontSize: '0.95rem' }}>
                  Handover OTP: {selectedOrder.delivery_otp}
                </div>
              )}
            </div>

            {/* Customer & Delivery Destination */}
            <div style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '0.85rem' }}>
              <div style={{ fontWeight: 700, marginBottom: '0.35rem' }}>Customer & Delivery Info</div>
              <div style={{ color: 'var(--ink)', fontWeight: 600 }}>{selectedOrder.customer_username}</div>
              {selectedOrder.phone && (
                <div style={{ color: 'var(--muted)', marginTop: '0.2rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                  <Phone size={13} />
                  <a href={`tel:${selectedOrder.phone}`} style={{ color: 'var(--primary)', textDecoration: 'none' }}>
                    {selectedOrder.phone}
                  </a>
                </div>
              )}
              {selectedOrder.address && (
                <div style={{ color: 'var(--muted)', marginTop: '0.3rem', display: 'flex', alignItems: 'flex-start', gap: '0.3rem' }}>
                  <MapPin size={13} style={{ flexShrink: 0, marginTop: 2 }} />
                  <span>{selectedOrder.address}</span>
                </div>
              )}
              {selectedOrder.instructions && (
                <div style={{ marginTop: '0.4rem', color: 'var(--warning)', fontStyle: 'italic', backgroundColor: 'rgba(245, 166, 35, 0.08)', padding: '0.35rem 0.6rem', borderRadius: 'var(--radius-sm)' }}>
                  Cooking Instructions: "{selectedOrder.instructions}"
                </div>
              )}
            </div>

            {/* Delivery Partner Info */}
            {selectedOrder.delivery_partner_username && (
              <div style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '0.85rem', backgroundColor: 'rgba(139, 92, 246, 0.05)' }}>
                <div style={{ fontWeight: 700, color: '#8B5CF6', marginBottom: '0.2rem' }}>Assigned Delivery Partner</div>
                <div style={{ fontWeight: 600 }}>{selectedOrder.delivery_partner_username}</div>
                {selectedOrder.delivery_partner_phone && (
                  <div style={{ color: 'var(--muted)', fontSize: '0.8rem', marginTop: '0.2rem' }}>
                    Rider Phone: {selectedOrder.delivery_partner_phone}
                  </div>
                )}
              </div>
            )}

            {/* Dishes / Items */}
            <div style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '0.85rem' }}>
              <div style={{ fontWeight: 700, marginBottom: '0.4rem' }}>Dishes Ordered</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {selectedOrder.items?.map((it, idx) => (
                  <div key={idx} style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>
                      <strong style={{ color: 'var(--primary)' }}>{it.quantity}x</strong> {it.menu_item_name}
                      {it.variant_name && <span style={{ color: 'var(--muted)', fontSize: '0.78rem' }}> ({it.variant_name})</span>}
                    </span>
                    <span style={{ fontWeight: 600 }}>₹{it.price}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Bill Financials */}
            <div style={{ backgroundColor: 'var(--bg)', padding: '0.85rem', borderRadius: 'var(--radius-md)', display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--muted)' }}>Food Subtotal</span>
                <span>₹{selectedOrder.subtotal || selectedOrder.total}</span>
              </div>
              {Number(selectedOrder.discount) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)' }}>
                  <span>Coupon Discount ({selectedOrder.coupon_code || 'PROMO'})</span>
                  <span>-₹{selectedOrder.discount}</span>
                </div>
              )}
              {Number(selectedOrder.delivery_fee) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                  <span>Delivery Fee</span>
                  <span>₹{selectedOrder.delivery_fee}</span>
                </div>
              )}
              {Number(selectedOrder.tax) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                  <span>Taxes & GST (5%)</span>
                  <span>₹{selectedOrder.tax}</span>
                </div>
              )}
              {Number(selectedOrder.platform_fee) > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                  <span>Packaging & Platform</span>
                  <span>₹{selectedOrder.platform_fee}</span>
                </div>
              )}
              <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 800, fontSize: '1.05rem', borderTop: '1px solid var(--border)', paddingTop: '0.4rem', marginTop: '0.2rem' }}>
                <span>Order Total</span>
                <span style={{ color: 'var(--primary)' }}>₹{selectedOrder.total}</span>
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.2rem' }}>
                Payment Method: {selectedOrder.payment_method} · Settlement: {selectedOrder.payment_status}
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '0.4rem' }}>
              <Button variant="primary" onClick={() => setActionModal(null)}>
                Close
              </Button>
            </div>
          </div>
        </Modal>
      )}

      <style>{`
        @keyframes pulse-border {
          0% { box-shadow: 0 0 0 0 rgba(229, 72, 77, 0.4); }
          70% { box-shadow: 0 0 0 8px rgba(229, 72, 77, 0); }
          100% { box-shadow: 0 0 0 0 rgba(229, 72, 77, 0); }
        }
      `}</style>
    </div>
  );
}

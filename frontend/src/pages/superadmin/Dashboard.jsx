import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  TrendingUp, ShoppingBag, DollarSign, Users, Store, Bike,
  AlertTriangle, Clock, RefreshCw, Eye, ArrowUpRight
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Dashboard() {
  const navigate = useNavigate();
  const [range, setRange] = useState('today');
  const [data, setData] = useState(null);
  const [liveOrders, setLiveOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const fetchDashboard = async (silent = false) => {
    if (!silent) setIsRefreshing(true);
    try {
      const [dashRes, ordersRes] = await Promise.all([
        api.get(`superadmin/dashboard/?range=${range}`),
        api.get('superadmin/orders/?page_size=8'),
      ]);
      setData(dashRes.data);
      setLiveOrders(ordersRes.data.results || []);
    } catch {
      if (!silent) toast.error('Failed to load dashboard data');
    } finally {
      setLoading(false);
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    fetchDashboard(false);
    const interval = setInterval(() => {
      if (!document.hidden) {
        fetchDashboard(true);
      }
    }, 5000);
    return () => clearInterval(interval);
  }, [range]);

  const kpis = data?.kpis || {};
  const statusMap = data?.status_breakdown || {};
  const ordersByHour = data?.orders_by_hour || [];
  const topRestaurants = data?.top_restaurants || [];
  const topRiders = data?.top_riders || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Header controls */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.6rem', fontWeight: 800, margin: 0, letterSpacing: '-0.5px' }}>
            Operations & Analytics
          </h1>
          <p style={{ margin: '0.25rem 0 0', color: 'var(--muted)', fontSize: '0.85rem' }}>
            Live platform metrics, revenue telemetry, and active order monitoring
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {/* Range tabs */}
          <div style={{ display: 'flex', backgroundColor: 'var(--surface)', padding: 3, borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
            {['today', '7d', '30d'].map((r) => (
              <button
                key={r}
                onClick={() => setRange(r)}
                style={{
                  padding: '0.4rem 0.85rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: range === r ? '#E11D48' : 'transparent',
                  color: range === r ? '#fff' : 'var(--ink)',
                  fontWeight: 700,
                  fontSize: '0.8rem',
                  cursor: 'pointer',
                  textTransform: 'uppercase',
                  transition: 'all 0.15s ease',
                }}
              >
                {r === 'today' ? 'Today' : r === '7d' ? '7 Days' : '30 Days'}
              </button>
            ))}
          </div>

          <button
            onClick={() => fetchDashboard(false)}
            disabled={isRefreshing}
            data-testid="sa-dashboard-refresh"
            aria-label="Refresh Dashboard Metrics"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '0.45rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--surface)',
              color: 'var(--ink)',
              fontSize: '0.82rem',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            <RefreshCw size={14} className={isRefreshing ? 'spin' : ''} />
            <span>Sync</span>
          </button>
        </div>
      </div>

      {/* KPI Cards Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>TOTAL ORDERS</span>
            <ShoppingBag size={18} color="#E11D48" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem' }}>
            {kpis.orders ?? 0}
          </div>
          <div style={{ fontSize: '0.75rem', color: '#10B981', marginTop: '0.25rem' }}>
            All channel bookings
          </div>
        </Card>

        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>GROSS MERCHANDISE VALUE</span>
            <DollarSign size={18} color="#10B981" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem' }}>
            ₹{Number(kpis.gmv || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Total food spend
          </div>
        </Card>

        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>PLATFORM REVENUE</span>
            <TrendingUp size={18} color="#3B82F6" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem', color: '#3B82F6' }}>
            ₹{Number(kpis.platform_revenue || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Commission + platform fee
          </div>
        </Card>

        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>ACTIVE ORDERS</span>
            <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#F59E0B' }} />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem', color: '#F59E0B' }}>
            {kpis.active_orders ?? 0}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            In kitchen or in transit
          </div>
        </Card>

        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>ONLINE RIDERS</span>
            <Bike size={18} color="#10B981" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem' }}>
            {kpis.online_riders ?? 0}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Active on road
          </div>
        </Card>

        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>OPEN RESTAURANTS</span>
            <Store size={18} color="#8B5CF6" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem' }}>
            {kpis.open_restaurants ?? 0}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Accepting diners
          </div>
        </Card>

        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>PENDING APPROVALS</span>
            <Clock size={18} color="#EC4899" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem', color: kpis.pending_approvals > 0 ? '#EC4899' : 'var(--ink)' }}>
            {kpis.pending_approvals ?? 0}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Requires verification
          </div>
        </Card>

        <Card style={{ padding: '1.1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--muted)', fontSize: '0.8rem', fontWeight: 600 }}>
            <span>OPEN ALERTS</span>
            <AlertTriangle size={18} color="#EF4444" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, marginTop: '0.5rem', color: kpis.open_alerts > 0 ? '#EF4444' : '#10B981' }}>
            {kpis.open_alerts ?? 0}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Anomalies detected
          </div>
        </Card>
      </div>

      {/* SVG Charts Row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1.25rem' }}>
        {/* Hourly Volume Chart */}
        <Card style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: '0 0 1rem' }}>
            Order Volume by Hour
          </h3>
          <div style={{ height: 160, width: '100%' }}>
            <svg viewBox="0 0 480 140" style={{ width: '100%', height: '100%', overflow: 'visible' }}>
              {/* Bars */}
              {ordersByHour.map((item, idx) => {
                const maxVal = Math.max(1, ...ordersByHour.map((h) => h.orders));
                const barHeight = (item.orders / maxVal) * 100;
                const x = idx * 20;
                const y = 110 - barHeight;
                return (
                  <g key={idx}>
                    <rect
                      x={x + 2}
                      y={y}
                      width={14}
                      height={barHeight}
                      rx={3}
                      fill={item.orders > 0 ? '#E11D48' : 'var(--border)'}
                      opacity={item.orders > 0 ? 0.9 : 0.4}
                    />
                    {idx % 3 === 0 && (
                      <text x={x + 9} y={130} fontSize={8} fill="var(--muted)" textAnchor="middle">
                        {item.hour}h
                      </text>
                    )}
                  </g>
                );
              })}
            </svg>
          </div>
        </Card>

        {/* Status Breakdown Donut */}
        <Card style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: '0 0 1rem' }}>
            Order Status Breakdown
          </h3>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-around', gap: '1rem', flexWrap: 'wrap' }}>
            <div style={{ width: 120, height: 120, position: 'relative' }}>
              <svg viewBox="0 0 36 36" style={{ width: '100%', height: '100%', transform: 'rotate(-90deg)' }}>
                <circle cx="18" cy="18" r="15.915" fill="none" stroke="var(--border)" strokeWidth="3" />
                <circle
                  cx="18" cy="18" r="15.915" fill="none" stroke="#10B981" strokeWidth="3.5"
                  strokeDasharray={`${Math.min(100, ((statusMap.DELIVERED || 0) / Math.max(1, kpis.orders)) * 100)} 100`}
                />
                <circle
                  cx="18" cy="18" r="15.915" fill="none" stroke="#F59E0B" strokeWidth="3.5"
                  strokeDasharray={`${Math.min(100, ((statusMap.PREPARING || 0) + (statusMap.OUT_FOR_DELIVERY || 0)) / Math.max(1, kpis.orders) * 100)} 100`}
                  strokeDashoffset="-25"
                />
              </svg>
              <div style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
                <span style={{ fontSize: '1.1rem', fontWeight: 800 }}>{kpis.orders ?? 0}</span>
                <span style={{ fontSize: '0.62rem', color: 'var(--muted)' }}>TOTAL</span>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', fontSize: '0.8rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#10B981' }} />
                <span>Delivered: <strong>{statusMap.DELIVERED || 0}</strong></span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#F59E0B' }} />
                <span>Active Transit: <strong>{kpis.active_orders || 0}</strong></span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#EF4444' }} />
                <span>Cancelled: <strong>{statusMap.CANCELLED || 0}</strong></span>
              </div>
            </div>
          </div>
        </Card>
      </div>

      {/* Top Performers Row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1.25rem' }}>
        {/* Top Restaurants */}
        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>Top Restaurants</h3>
            <Button variant="ghost" size="sm" onClick={() => navigate('/superadmin/restaurants')}>View All</Button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {topRestaurants.length === 0 ? (
              <div style={{ color: 'var(--muted)', fontSize: '0.82rem', padding: '1rem 0', textAlign: 'center' }}>No restaurant order records</div>
            ) : (
              topRestaurants.map((r, i) => (
                <div key={r.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.45rem 0.5rem', borderRadius: 'var(--radius-sm)', backgroundColor: 'var(--bg)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span style={{ fontWeight: 800, color: 'var(--muted)', fontSize: '0.75rem', width: 14 }}>#{i + 1}</span>
                    <span style={{ fontWeight: 600, fontSize: '0.85rem' }}>{r.name}</span>
                  </div>
                  <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#E11D48' }}>
                    {r.orders_count} orders
                  </span>
                </div>
              ))
            )}
          </div>
        </Card>

        {/* Top Riders */}
        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>Top Delivery Partners</h3>
            <Button variant="ghost" size="sm" onClick={() => navigate('/superadmin/riders')}>View All</Button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {topRiders.length === 0 ? (
              <div style={{ color: 'var(--muted)', fontSize: '0.82rem', padding: '1rem 0', textAlign: 'center' }}>No completed rider deliveries</div>
            ) : (
              topRiders.map((rd, i) => (
                <div key={rd.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.45rem 0.5rem', borderRadius: 'var(--radius-sm)', backgroundColor: 'var(--bg)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span style={{ fontWeight: 800, color: 'var(--muted)', fontSize: '0.75rem', width: 14 }}>#{i + 1}</span>
                    <span style={{ fontWeight: 600, fontSize: '0.85rem' }}>{rd.username}</span>
                  </div>
                  <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#10B981' }}>
                    {rd.delivered_count} deliveries
                  </span>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      {/* Live Orders Table */}
      <Card style={{ padding: '1.25rem', overflow: 'hidden' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
          <div>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 800, margin: 0 }}>
              Live Dispatch Board
            </h3>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
              Auto-refreshes every 5s • Stuck orders highlighted
            </span>
          </div>
          <Button variant="primary" size="sm" onClick={() => navigate('/superadmin/orders')}>
            All Orders
          </Button>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.75rem' }}>
                <th style={{ padding: '0.6rem 0.75rem' }}>ORDER ID</th>
                <th style={{ padding: '0.6rem 0.75rem' }}>RESTAURANT</th>
                <th style={{ padding: '0.6rem 0.75rem' }}>CUSTOMER</th>
                <th style={{ padding: '0.6rem 0.75rem' }}>RIDER</th>
                <th style={{ padding: '0.6rem 0.75rem' }}>STATUS</th>
                <th style={{ padding: '0.6rem 0.75rem' }}>AGE</th>
                <th style={{ padding: '0.6rem 0.75rem' }}>TOTAL</th>
                <th style={{ padding: '0.6rem 0.75rem', textAlign: 'right' }}>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {liveOrders.length === 0 ? (
                <tr>
                  <td colSpan={8} style={{ padding: '2rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No orders placed yet
                  </td>
                </tr>
              ) : (
                liveOrders.map((o) => (
                  <tr
                    key={o.id}
                    style={{
                      borderBottom: '1px solid var(--border)',
                      backgroundColor: o.is_stuck ? 'rgba(239, 68, 68, 0.06)' : 'transparent',
                    }}
                  >
                    <td style={{ padding: '0.65rem 0.75rem', fontWeight: 700 }}>
                      #{o.id}
                      {o.is_stuck && (
                        <span style={{ marginLeft: 6, color: '#EF4444', fontSize: '0.68rem', fontWeight: 800 }}>STUCK</span>
                      )}
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem', fontWeight: 600 }}>{o.restaurant_name}</td>
                    <td style={{ padding: '0.65rem 0.75rem' }}>{o.customer_name} ({o.customer_phone})</td>
                    <td style={{ padding: '0.65rem 0.75rem' }}>{o.rider_name || <span style={{ color: 'var(--muted)' }}>Unassigned</span>}</td>
                    <td style={{ padding: '0.65rem 0.75rem' }}>
                      <Badge variant={o.status === 'DELIVERED' ? 'success' : o.status === 'CANCELLED' ? 'danger' : 'warning'}>
                        {o.status}
                      </Badge>
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem', color: o.is_stuck ? '#EF4444' : 'var(--muted)' }}>
                      {o.age_minutes}m
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem', fontWeight: 700 }}>₹{o.total}</td>
                    <td style={{ padding: '0.65rem 0.75rem', textAlign: 'right' }}>
                      <Button size="sm" variant="ghost" onClick={() => navigate('/superadmin/orders')}>
                        Inspect
                      </Button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

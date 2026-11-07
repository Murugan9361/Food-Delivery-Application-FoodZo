import React, { useState, useEffect } from 'react';
import { BarChart2, TrendingUp, DollarSign, ShoppingBag, Award } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import api from '../../api';

export default function OwnerAnalytics() {
  const [data, setData] = useState(null);
  const [days, setDays] = useState(30);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api.get(`owner/analytics/?days=${days}`).then((res) => {
      setData(res.data);
    }).finally(() => {
      setLoading(false);
    });
  }, [days]);

  if (loading && !data) {
    return <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)' }}>Calculating analytics...</div>;
  }

  const daily = data?.daily || [];
  const maxRev = Math.max(...daily.map((d) => d.revenue || 0), 100);

  const byHour = data?.by_hour || [];
  const maxHourOrders = Math.max(...byHour.map((h) => h.count || 0), 5);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Business Analytics</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Track sales trends, peak ordering windows, and bestselling catalog items.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.3rem', backgroundColor: 'var(--surface)', padding: '0.25rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
          {[7, 14, 30].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDays(d)}
              style={{
                padding: '0.4rem 0.8rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                backgroundColor: days === d ? 'var(--primary)' : 'transparent',
                color: days === d ? '#fff' : 'var(--muted)',
                fontWeight: 600,
                fontSize: '0.82rem',
                cursor: 'pointer',
              }}
            >
              Last {d} Days
            </button>
          ))}
        </div>
      </div>

      {/* Summary KPI Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>GROSS SALES</span>
            <DollarSign size={20} color="var(--success)" />
          </div>
          <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.5rem', color: 'var(--ink)' }}>
            ₹{data?.total_revenue?.toLocaleString() || '0'}
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Across {data?.total_orders || 0} delivered orders
          </div>
        </Card>

        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>AVG ORDER VALUE</span>
            <TrendingUp size={20} color="var(--primary)" />
          </div>
          <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.5rem', color: 'var(--ink)' }}>
            ₹{data?.avg_order_value ? Math.round(data.avg_order_value) : '0'}
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Average basket size
          </div>
        </Card>

        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>TOTAL VOLUME</span>
            <ShoppingBag size={20} color="#3B82F6" />
          </div>
          <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.5rem', color: 'var(--ink)' }}>
            {data?.total_orders || 0}
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Orders fulfilled
          </div>
        </Card>
      </div>

      {/* SVG Daily Revenue Chart */}
      <Card style={{ padding: '1.5rem' }}>
        <h3 style={{ fontSize: '1.05rem', fontWeight: 700, marginBottom: '1.25rem' }}>
          Daily Revenue Growth (₹)
        </h3>
        {daily.length === 0 ? (
          <div style={{ height: 180, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--muted)' }}>
            No revenue records during this period.
          </div>
        ) : (
          <div style={{ height: 200, display: 'flex', alignItems: 'flex-end', gap: '0.5rem', paddingBottom: '1rem', borderBottom: '1px solid var(--border)' }}>
            {daily.map((d, i) => {
              const heightPct = Math.max(10, Math.min(100, (d.revenue / maxRev) * 100));
              return (
                <div key={i} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', height: '100%', justifyContent: 'flex-end' }}>
                  <div
                    style={{
                      width: '100%',
                      maxWidth: 24,
                      height: `${heightPct}%`,
                      backgroundColor: 'var(--primary)',
                      borderRadius: '4px 4px 0 0',
                      transition: 'height 0.3s ease',
                    }}
                    title={`${d.date}: ₹${d.revenue} (${d.orders} orders)`}
                  />
                  <span style={{ fontSize: '0.68rem', color: 'var(--muted)', marginTop: '0.5rem', whiteSpace: 'nowrap' }}>
                    {String(d.date).slice(8, 10)}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {/* Grid: Peak Hours & Top Dishes */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>
        {/* Peak Hours Bar Chart */}
        <Card style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, marginBottom: '1rem' }}>
            Ordering Windows by Hour
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {byHour.map((h) => {
              const pct = (h.count / maxHourOrders) * 100;
              const hourLabel = `${h.hour % 12 || 12} ${h.hour >= 12 ? 'PM' : 'AM'}`;
              return (
                <div key={h.hour} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontSize: '0.82rem' }}>
                  <span style={{ width: 55, color: 'var(--muted)' }}>{hourLabel}</span>
                  <div style={{ flex: 1, height: 16, backgroundColor: 'var(--bg)', borderRadius: 999, overflow: 'hidden' }}>
                    <div style={{ width: `${pct}%`, height: '100%', backgroundColor: '#3B82F6', borderRadius: 999 }} />
                  </div>
                  <span style={{ width: 25, fontWeight: 700, textAlign: 'right' }}>{h.count}</span>
                </div>
              );
            })}
          </div>
        </Card>

        {/* Top 5 Dishes */}
        <Card style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, marginBottom: '1rem' }}>
            Top Selling Dishes
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {data?.top_items?.length === 0 ? (
              <div style={{ color: 'var(--muted)', fontSize: '0.85rem' }}>No item sales logged yet.</div>
            ) : (
              data?.top_items?.map((it, idx) => (
                <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.5rem 0', borderBottom: '1px solid var(--border)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                    <span style={{ width: 22, height: 22, borderRadius: '50%', backgroundColor: 'rgba(255,107,53,0.1)', color: 'var(--primary)', fontWeight: 800, fontSize: '0.75rem', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                      {idx + 1}
                    </span>
                    <span style={{ fontWeight: 600, fontSize: '0.88rem' }}>{it.menu_item__name}</span>
                  </div>
                  <span style={{ fontWeight: 700, color: 'var(--muted)', fontSize: '0.85rem' }}>
                    {it.total_qty} ordered
                  </span>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}

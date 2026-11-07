import React, { useState, useEffect } from 'react';
import { Download, Search, Calendar, ChevronRight, Eye } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

export default function OwnerOrders() {
  const [orders, setOrders] = useState([]);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [selectedOrder, setSelectedOrder] = useState(null);

  const fetchOrders = async () => {
    try {
      const params = {};
      if (statusFilter !== 'ALL') params.status = statusFilter;
      const res = await api.get('owner/orders/', { params });
      setOrders(res.data);
    } catch {
      toast.error('Failed to load orders history');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
  }, [statusFilter]);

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
      toast.success('CSV downloaded successfully!');
    } catch {
      toast.error('Failed to export CSV');
    }
  };

  const filteredOrders = orders.filter((o) => {
    if (search) {
      const term = search.toLowerCase();
      return (
        String(o.id).includes(term) ||
        o.customer_username?.toLowerCase().includes(term) ||
        o.phone?.includes(term)
      );
    }
    return true;
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Order History & Logs</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Review past orders, customer phone numbers, receipts, and export statements.
          </p>
        </div>

        <Button variant="outline" icon={<Download size={16} />} onClick={handleExportCSV}>
          Export CSV
        </Button>
      </div>

      {/* Filters */}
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
                onClick={() => setStatusFilter(st)}
                style={{
                  padding: '0.4rem 0.75rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: statusFilter === st ? 'var(--primary)' : 'var(--bg)',
                  color: statusFilter === st ? '#fff' : 'var(--muted)',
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

      {/* Orders Table */}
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
                <th style={{ padding: '0.85rem 1rem' }}>EARNING</th>
                <th style={{ padding: '0.85rem 1rem' }}>STATUS</th>
                <th style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {filteredOrders.length === 0 ? (
                <tr>
                  <td colSpan={8} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No matching orders found
                  </td>
                </tr>
              ) : (
                filteredOrders.map((o) => (
                  <tr key={o.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>#{o.id}</td>
                    <td style={{ padding: '0.85rem 1rem', color: 'var(--muted)', fontSize: '0.82rem' }}>
                      {new Date(o.created_at).toLocaleString()}
                    </td>
                    <td style={{ padding: '0.85rem 1rem' }}>
                      <div style={{ fontWeight: 600 }}>{o.customer_username}</div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>{o.phone}</div>
                    </td>
                    <td style={{ padding: '0.85rem 1rem', maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {o.items?.map((it) => `${it.quantity}x ${it.menu_item_name}`).join(', ')}
                    </td>
                    <td style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>₹{o.total}</td>
                    <td style={{ padding: '0.85rem 1rem', fontWeight: 700, color: 'var(--success)' }}>
                      ₹{o.restaurant_earning || (o.total * 0.85).toFixed(0)}
                    </td>
                    <td style={{ padding: '0.85rem 1rem' }}>
                      <Badge
                        variant={
                          o.status === 'DELIVERED'
                            ? 'success'
                            : o.status === 'CANCELLED' || o.status === 'REJECTED'
                            ? 'danger'
                            : 'primary'
                        }
                      >
                        {o.status}
                      </Badge>
                    </td>
                    <td style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>
                      <Button size="sm" variant="ghost" onClick={() => setSelectedOrder(o)}>
                        View
                      </Button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Order Detail Modal */}
      <Modal
        isOpen={!!selectedOrder}
        onClose={() => setSelectedOrder(null)}
        title={`Order Details #${selectedOrder?.id}`}
      >
        {selectedOrder && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', fontSize: '0.9rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border)', paddingBottom: '0.75rem' }}>
              <div>
                <div style={{ fontWeight: 700 }}>Customer: {selectedOrder.customer_username}</div>
                <div style={{ color: 'var(--muted)', fontSize: '0.82rem' }}>Phone: {selectedOrder.phone}</div>
                <div style={{ color: 'var(--muted)', fontSize: '0.82rem', marginTop: 4 }}>
                  Address: {selectedOrder.address}
                </div>
              </div>
              <Badge variant="primary">{selectedOrder.status}</Badge>
            </div>

            <div>
              <div style={{ fontWeight: 700, marginBottom: '0.4rem' }}>Ordered Items:</div>
              {selectedOrder.items?.map((it, idx) => (
                <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.3rem' }}>
                  <span>{it.quantity}x {it.menu_item_name} {it.variant_name ? `(${it.variant_name})` : ''}</span>
                  <span style={{ fontWeight: 600 }}>₹{it.price}</span>
                </div>
              ))}
            </div>

            <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                <span>Subtotal</span>
                <span>₹{selectedOrder.subtotal}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)' }}>
                <span>Commission (15%)</span>
                <span>-₹{selectedOrder.commission_amount || (selectedOrder.subtotal * 0.15).toFixed(2)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 800, marginTop: '0.4rem', fontSize: '1.05rem', color: 'var(--success)' }}>
                <span>Net Store Earning</span>
                <span>₹{selectedOrder.restaurant_earning || (selectedOrder.subtotal * 0.85).toFixed(2)}</span>
              </div>
            </div>

            <Button variant="outline" onClick={() => setSelectedOrder(null)} style={{ alignSelf: 'flex-end', marginTop: '0.5rem' }}>
              Close
            </Button>
          </div>
        )}
      </Modal>
    </div>
  );
}

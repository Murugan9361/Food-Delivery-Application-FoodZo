import React, { useState, useEffect } from 'react';
import { DollarSign, Download, ArrowUpRight, CheckCircle2 } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import api from '../../api';
import toast from 'react-hot-toast';

export default function OwnerSettlements() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('owner/settlements/?days=30').then((res) => {
      setData(res.data);
    }).finally(() => {
      setLoading(false);
    });
  }, []);

  const handleExportCSV = () => {
    if (!data?.daily || data.daily.length === 0) {
      toast.error('No settlement data to export');
      return;
    }
    const headers = ['Date', 'Delivered Orders', 'Gross Sales', 'Commission', 'Net Payout', 'Status'];
    const rows = data.daily.map((d) => [
      d.date,
      d.orders,
      d.gross,
      d.commission || (d.gross * 0.15).toFixed(2),
      d.earning || (d.gross * 0.85).toFixed(2),
      'Settled',
    ]);
    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `settlements_report_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    toast.success('Settlements statement downloaded');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Partner Settlements & Payouts</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Daily breakdown of food earnings, net payout amounts, and platform fees.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <Button variant="outline" icon={<Download size={15} />} onClick={handleExportCSV}>
            Export Statement
          </Button>

          <Card style={{ padding: '0.75rem 1.25rem', backgroundColor: 'rgba(27, 166, 114, 0.08)', border: '1px solid var(--success)' }}>
            <div style={{ fontSize: '0.78rem', color: 'var(--muted)', fontWeight: 600 }}>TOTAL 30-DAY EARNINGS</div>
            <div style={{ fontSize: '1.4rem', fontWeight: 800, color: 'var(--success)' }}>
              ₹{data?.total_earning ? Number(data.total_earning).toFixed(2) : '0.00'}
            </div>
          </Card>
        </div>
      </div>

      <Card style={{ overflow: 'hidden' }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.88rem' }}>
            <thead>
              <tr style={{ backgroundColor: 'var(--bg)', borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.78rem' }}>
                <th style={{ padding: '0.85rem 1rem' }}>DATE</th>
                <th style={{ padding: '0.85rem 1rem' }}>DELIVERED ORDERS</th>
                <th style={{ padding: '0.85rem 1rem' }}>GROSS ORDER VALUE</th>
                <th style={{ padding: '0.85rem 1rem' }}>COMMISSION ({data?.commission_percent || 15}%)</th>
                <th style={{ padding: '0.85rem 1rem' }}>NET STORE PAYOUT</th>
                <th style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>STATUS</th>
              </tr>
            </thead>
            <tbody>
              {data?.daily?.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No settlements history during this period.
                  </td>
                </tr>
              ) : (
                data?.daily?.map((d, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '0.85rem 1rem', fontWeight: 600 }}>{d.date}</td>
                    <td style={{ padding: '0.85rem 1rem' }}>{d.orders} orders</td>
                    <td style={{ padding: '0.85rem 1rem', fontWeight: 600 }}>₹{d.gross}</td>
                    <td style={{ padding: '0.85rem 1rem', color: 'var(--danger)' }}>
                      -₹{d.commission || (d.gross * 0.15).toFixed(2)}
                    </td>
                    <td style={{ padding: '0.85rem 1rem', fontWeight: 800, color: 'var(--success)', fontSize: '0.95rem' }}>
                      ₹{d.earning || (d.gross * 0.85).toFixed(2)}
                    </td>
                    <td style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>
                      <Badge variant="success">Settled</Badge>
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

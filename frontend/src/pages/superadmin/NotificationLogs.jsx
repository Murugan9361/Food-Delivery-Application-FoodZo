import React, { useState, useEffect, useCallback } from 'react';
import {
  Bell, Mail, Smartphone, RefreshCw, Download, CheckCircle2,
  AlertTriangle, Clock, RotateCcw, Search, Filter, ExternalLink,
  ShieldAlert, Info
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

const EVENT_LABELS = {
  ORDER_PLACED: 'Order Placed',
  ORDER_ACCEPTED: 'Kitchen Accepted',
  DELIVERY_OTP: 'Delivery Code (OTP)',
  DELIVERY_OTP_REISSUED: 'Code Reissued',
  ORDER_DELIVERED: 'Order Delivered',
  ORDER_REJECTED: 'Order Rejected',
  ORDER_CANCELLED: 'Order Cancelled',
};

const ERROR_HINTS = {
  '21608': 'Twilio trial account restriction: messages can only be sent to pre-verified numbers. Verify this phone number in your Twilio Console or upgrade to a production account.',
  '21211': 'Invalid phone number format: check the country code and ensure valid E.164 syntax.',
  '21408': 'Permission to send an SMS to this region has not been enabled in your Twilio Geo-Permissions.',
  '21614': 'To number is not a mobile number and cannot receive SMS.',
  '30008': 'Carrier delivery failure: recipient device unreachable, roaming, or blocked.',
};

export default function NotificationLogs() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [channelFilter, setChannelFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [eventFilter, setEventFilter] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedLog, setSelectedLog] = useState(null);
  const [resendingId, setResendingId] = useState(null);

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    try {
      const params = {};
      if (channelFilter) params.channel = channelFilter;
      if (statusFilter) params.status = statusFilter;
      if (eventFilter) params.event = eventFilter;
      if (searchQuery.trim()) params.q = searchQuery.trim();

      const res = await api.get('superadmin/notifications/logs/', { params });
      setLogs(res.data?.results || res.data || []);
    } catch {
      toast.error('Failed to load notification logs');
    } finally {
      setLoading(false);
    }
  }, [channelFilter, statusFilter, eventFilter, searchQuery]);

  useEffect(() => {
    fetchLogs();
  }, [fetchLogs]);

  const handleExportCsv = async () => {
    try {
      const res = await api.get('superadmin/notifications/logs/export/', { responseType: 'blob' });
      const blob = new Blob([res.data], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `notification_logs_${new Date().toISOString().slice(0, 10)}.csv`;
      a.click();
      window.URL.revokeObjectURL(url);
      toast.success('Notification logs CSV exported successfully');
    } catch {
      toast.error('Failed to export notification CSV');
    }
  };

  const handleResend = async (log) => {
    if (log.event.includes('OTP')) {
      toast.error('Security OTP codes cannot be manually resent by administrators.');
      return;
    }
    setResendingId(log.id);
    try {
      const channel = (log.channel || 'SMS').toLowerCase();
      await api.post(`superadmin/notifications/logs/${channel}/${log.id}/resend/`);
      toast.success(`Resent ${channel.toUpperCase()} notification successfully!`);
      fetchLogs();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to resend notification');
    } finally {
      setResendingId(null);
    }
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'DELIVERED':
        return <span style={{ backgroundColor: 'rgba(27, 166, 114, 0.12)', color: 'var(--success)', padding: '2px 8px', borderRadius: 4, fontWeight: 700, fontSize: '0.74rem' }}>DELIVERED</span>;
      case 'SENT':
        return <span style={{ backgroundColor: 'rgba(59, 130, 246, 0.12)', color: '#2563EB', padding: '2px 8px', borderRadius: 4, fontWeight: 700, fontSize: '0.74rem' }}>SENT</span>;
      case 'QUEUED':
        return <span style={{ backgroundColor: 'rgba(245, 158, 11, 0.12)', color: '#D97706', padding: '2px 8px', borderRadius: 4, fontWeight: 700, fontSize: '0.74rem' }}>QUEUED</span>;
      case 'FAILED':
      case 'UNDELIVERED':
        return <span style={{ backgroundColor: 'rgba(225, 29, 72, 0.12)', color: '#E11D48', padding: '2px 8px', borderRadius: 4, fontWeight: 700, fontSize: '0.74rem' }}>{status}</span>;
      default:
        return <span style={{ backgroundColor: 'var(--bg)', color: 'var(--muted)', padding: '2px 8px', borderRadius: 4, fontWeight: 600, fontSize: '0.74rem' }}>{status}</span>;
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Top Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Bell size={22} color="#E11D48" /> Notification & SMS Audit Logs
          </h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Monitor Twilio SMS and SMTP email transmissions, delivery statuses, webhook callbacks, and failure diagnostics.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Button variant="outline" size="sm" icon={<Download size={14} />} onClick={handleExportCsv}>
            Export CSV
          </Button>
          <Button variant="outline" size="sm" icon={<RefreshCw size={14} className={loading ? 'spin' : ''} />} onClick={fetchLogs} disabled={loading}>
            Refresh
          </Button>
        </div>
      </div>

      {/* Filters Card */}
      <Card style={{ padding: '1rem', display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center', backgroundColor: 'var(--surface)' }}>
        <div style={{ flex: 1, minWidth: 200 }}>
          <Input
            placeholder="Search by masked recipient, order ID, or provider SID..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        <select
          value={channelFilter}
          data-testid="sa-notifications-tab"
          aria-label="Filter Notification Channels"
          onChange={(e) => setChannelFilter(e.target.value)}
          style={{ padding: '0.55rem 0.75rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', background: 'var(--bg)', fontSize: '0.85rem' }}
        >
          <option value="">All Channels</option>
          <option value="SMS">SMS (Twilio)</option>
          <option value="EMAIL">Email (SMTP)</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          style={{ padding: '0.55rem 0.75rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', background: 'var(--bg)', fontSize: '0.85rem' }}
        >
          <option value="">All Statuses</option>
          <option value="DELIVERED">Delivered</option>
          <option value="SENT">Sent</option>
          <option value="QUEUED">Queued</option>
          <option value="FAILED">Failed</option>
          <option value="UNDELIVERED">Undelivered</option>
        </select>

        <select
          value={eventFilter}
          onChange={(e) => setEventFilter(e.target.value)}
          style={{ padding: '0.55rem 0.75rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', background: 'var(--bg)', fontSize: '0.85rem' }}
        >
          <option value="">All Events</option>
          <option value="ORDER_PLACED">Order Placed</option>
          <option value="ORDER_ACCEPTED">Kitchen Accepted</option>
          <option value="DELIVERY_OTP">Delivery Code (OTP)</option>
          <option value="DELIVERY_OTP_REISSUED">Code Reissued</option>
          <option value="ORDER_DELIVERED">Order Delivered</option>
          <option value="ORDER_REJECTED">Order Rejected</option>
          <option value="ORDER_CANCELLED">Order Cancelled</option>
        </select>
      </Card>

      {/* Logs Table Card */}
      <Card style={{ overflow: 'hidden', padding: 0 }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ backgroundColor: 'var(--bg)', borderBottom: '1px solid var(--border)' }}>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Timestamp</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Channel</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Event</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Order #</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Recipient (Masked)</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Status</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Attempts</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700 }}>Diagnostics</th>
                <th style={{ padding: '0.85rem 1rem', fontWeight: 700, textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={9} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    Loading notification audit records...
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={9} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No notification logs match your filters.
                  </td>
                </tr>
              ) : (
                logs.map((log) => {
                  const hint = log.error_code ? ERROR_HINTS[String(log.error_code)] : null;
                  const isFailed = log.status === 'FAILED' || log.status === 'UNDELIVERED';
                  const isOtp = log.event?.includes('OTP');

                  return (
                    <tr
                      key={`${log.channel || 'SMS'}-${log.id}`}
                      style={{ borderBottom: '1px solid var(--border)' }}
                    >
                      <td style={{ padding: '0.85rem 1rem', whiteSpace: 'nowrap', color: 'var(--muted)', fontSize: '0.8rem' }}>
                        {new Date(log.created_at).toLocaleString()}
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 4,
                            fontSize: '0.75rem',
                            fontWeight: 700,
                            padding: '2px 6px',
                            borderRadius: 4,
                            backgroundColor: log.channel === 'EMAIL' ? 'rgba(59, 130, 246, 0.1)' : 'rgba(16, 185, 129, 0.1)',
                            color: log.channel === 'EMAIL' ? '#2563EB' : 'var(--success)',
                          }}
                        >
                          {log.channel === 'EMAIL' ? <Mail size={12} /> : <Smartphone size={12} />}
                          {log.channel || 'SMS'}
                        </span>
                      </td>

                      <td style={{ padding: '0.85rem 1rem', fontWeight: 600 }}>
                        {EVENT_LABELS[log.event] || log.event}
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        {log.order_id || log.order ? (
                          <span style={{ fontWeight: 700, color: 'var(--primary)' }}>
                            #{log.order_id || log.order}
                          </span>
                        ) : (
                          <span style={{ color: 'var(--muted)' }}>—</span>
                        )}
                      </td>

                      <td style={{ padding: '0.85rem 1rem', fontFamily: 'monospace', fontSize: '0.82rem' }}>
                        {log.to_phone || log.recipient_email || '—'}
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        {getStatusBadge(log.status)}
                      </td>

                      <td style={{ padding: '0.85rem 1rem', textAlign: 'center' }}>
                        {log.attempts ?? 1}
                      </td>

                      <td style={{ padding: '0.85rem 1rem' }}>
                        {log.error_code ? (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                            <span style={{ color: '#E11D48', fontWeight: 700, fontSize: '0.78rem' }}>
                              Error {log.error_code}
                            </span>
                            {hint && (
                              <span style={{ fontSize: '0.72rem', color: '#B91C1C', maxWidth: 220, lineHeight: 1.3 }}>
                                {hint}
                              </span>
                            )}
                          </div>
                        ) : log.provider_sid ? (
                          <span style={{ fontSize: '0.75rem', color: 'var(--muted)', fontFamily: 'monospace' }}>
                            {log.provider_sid}
                          </span>
                        ) : (
                          <span style={{ color: 'var(--muted)', fontSize: '0.75rem' }}>OK</span>
                        )}
                      </td>

                      <td style={{ padding: '0.85rem 1rem', textAlign: 'right', whiteSpace: 'nowrap' }}>
                        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.4rem' }}>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setSelectedLog(log)}
                            style={{ fontSize: '0.76rem', padding: '0.2rem 0.5rem' }}
                          >
                            Details
                          </Button>

                          {isFailed && !isOtp && (
                            <Button
                              variant="outline"
                              size="sm"
                              data-testid="sa-notifications-retry"
                              aria-label="Retry Notification Dispatch"
                              icon={<RotateCcw size={12} className={resendingId === log.id ? 'spin' : ''} />}
                              onClick={() => handleResend(log)}
                              disabled={resendingId === log.id}
                              style={{ fontSize: '0.76rem', padding: '0.2rem 0.5rem' }}
                            >
                              Resend
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Log Detail Modal */}
      {selectedLog && (
        <Modal
          open={true}
          onClose={() => setSelectedLog(null)}
          title={`${selectedLog.channel || 'SMS'} Log Details #${selectedLog.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.75rem', padding: '0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
              <div>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Event:</span>
                <div style={{ fontWeight: 700 }}>{EVENT_LABELS[selectedLog.event] || selectedLog.event}</div>
              </div>
              <div>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Status:</span>
                <div>{getStatusBadge(selectedLog.status)}</div>
              </div>
              <div>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Recipient (Masked):</span>
                <div style={{ fontFamily: 'monospace', fontWeight: 600 }}>{selectedLog.to_phone || selectedLog.recipient_email}</div>
              </div>
              <div>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Provider SID:</span>
                <div style={{ fontFamily: 'monospace', fontSize: '0.8rem' }}>{selectedLog.provider_sid || 'None'}</div>
              </div>
            </div>

            {selectedLog.error_message && (
              <div style={{ backgroundColor: 'rgba(225, 29, 72, 0.08)', border: '1px solid rgba(225, 29, 72, 0.25)', borderRadius: 'var(--radius-md)', padding: '0.75rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#E11D48', fontWeight: 700, fontSize: '0.85rem' }}>
                  <AlertTriangle size={15} /> Error Diagnostics ({selectedLog.error_code || 'General'})
                </div>
                <div style={{ fontSize: '0.8rem', marginTop: 4, color: '#B91C1C' }}>
                  {selectedLog.error_message}
                </div>
                {selectedLog.error_code && ERROR_HINTS[String(selectedLog.error_code)] && (
                  <div style={{ fontSize: '0.78rem', marginTop: 6, color: 'var(--ink)', backgroundColor: '#fff', padding: '0.5rem', borderRadius: 4 }}>
                    <strong>Resolution Hint:</strong> {ERROR_HINTS[String(selectedLog.error_code)]}
                  </div>
                )}
              </div>
            )}

            <div>
              <span style={{ fontSize: '0.75rem', color: 'var(--muted)', display: 'block', marginBottom: 4 }}>
                Masked Message Content (Security Redacted):
              </span>
              <pre style={{ margin: 0, padding: '0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)', fontSize: '0.8rem', whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontFamily: 'monospace' }}>
                {selectedLog.body_masked || selectedLog.subject || 'Content redacted for customer data privacy'}
              </pre>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <Button variant="outline" size="sm" onClick={() => setSelectedLog(null)}>
                Close
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

import React, { useState, useEffect } from 'react';
import { ShieldCheck, Download, Search, RefreshCw, ChevronDown, ChevronRight } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import api from '../../api';
import toast from 'react-hot-toast';

export default function AuditLog() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [expandedId, setExpandedId] = useState(null);

  const fetchLogs = async () => {
    try {
      setLoading(true);
      const res = await api.get('superadmin/audit/');
      const list = res.data.results || res.data.logs || (Array.isArray(res.data) ? res.data : []);
      setLogs(list);
    } catch {
      toast.error('Failed to load audit logs.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, []);

  const handleExportCSV = async () => {
    try {
      const res = await api.get('superadmin/exports/audit/', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `audit_logs_${Date.now()}.csv`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success('Audit log CSV exported.');
    } catch {
      toast.error('Failed to export CSV.');
    }
  };

  const filtered = logs.filter((l) => {
    const q = search.toLowerCase();
    return (
      (l.action || '').toLowerCase().includes(q) ||
      (l.actor || l.user?.username || '').toLowerCase().includes(q) ||
      (l.reason || '').toLowerCase().includes(q) ||
      (l.target_type || '').toLowerCase().includes(q)
    );
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Immutable Audit Trail</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Cryptographically sealed and append-only record of all administrative overrides, approvals, cancellations, and phone reveals.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={fetchLogs} disabled={loading}>
            Refresh
          </Button>
          <Button
            variant="primary"
            size="sm"
            data-testid="sa-audit-export"
            aria-label="Export Audit Logs CSV"
            icon={<Download size={14} />}
            onClick={handleExportCSV}
          >
            Export CSV
          </Button>
        </div>
      </div>

      <Card style={{ padding: '0.85rem 1rem' }}>
        <Input
          data-testid="sa-audit-search"
          aria-label="Search Audit Trail"
          placeholder="Search by action, administrator, reason, or target type..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </Card>

      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
            <thead>
              <tr style={{ backgroundColor: 'var(--bg)', borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.75rem', textTransform: 'uppercase' }}>
                <th style={{ padding: '0.75rem 1rem', width: 40 }}></th>
                <th style={{ padding: '0.75rem 1rem' }}>Timestamp</th>
                <th style={{ padding: '0.75rem 1rem' }}>Admin Actor</th>
                <th style={{ padding: '0.75rem 1rem' }}>Action</th>
                <th style={{ padding: '0.75rem 1rem' }}>Target</th>
                <th style={{ padding: '0.75rem 1rem' }}>Reason</th>
                <th style={{ padding: '0.75rem 1rem' }}>IP Address</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No audit records found.
                  </td>
                </tr>
              ) : (
                filtered.map((l) => {
                  const isExpanded = expandedId === l.id;
                  return (
                    <React.Fragment key={l.id}>
                      <tr
                        onClick={() => setExpandedId(isExpanded ? null : l.id)}
                        style={{
                          borderBottom: '1px solid var(--border)',
                          cursor: 'pointer',
                          backgroundColor: isExpanded ? 'rgba(255, 107, 53, 0.03)' : 'transparent',
                        }}
                      >
                        <td style={{ padding: '0.75rem 0.5rem', textAlign: 'center' }}>
                          {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                        </td>
                        <td style={{ padding: '0.75rem 1rem', whiteSpace: 'nowrap', fontSize: '0.78rem', color: 'var(--muted)' }}>
                          {new Date(l.created_at || l.timestamp).toLocaleString()}
                        </td>
                        <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>
                          {l.actor || l.user?.username || 'Super Admin'}
                        </td>
                        <td style={{ padding: '0.75rem 1rem' }}>
                          <Badge variant="primary">{l.action}</Badge>
                        </td>
                        <td style={{ padding: '0.75rem 1rem' }}>
                          {l.target_type} #{l.target_id}
                        </td>
                        <td style={{ padding: '0.75rem 1rem', maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {l.reason || 'N/A'}
                        </td>
                        <td style={{ padding: '0.75rem 1rem', fontSize: '0.75rem', color: 'var(--muted)' }}>
                          {l.ip_address || '127.0.0.1'}
                        </td>
                      </tr>

                      {isExpanded && (
                        <tr style={{ backgroundColor: 'var(--bg)', borderBottom: '1px solid var(--border)' }}>
                          <td colSpan={7} style={{ padding: '1rem 1.5rem' }}>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem', fontSize: '0.8rem' }}>
                              <div>
                                <span style={{ fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: '0.25rem' }}>
                                  State Before Mutation:
                                </span>
                                <pre style={{ margin: 0, padding: '0.5rem', backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', overflowX: 'auto' }}>
                                  {JSON.stringify(l.before_state || l.before || {}, null, 2)}
                                </pre>
                              </div>
                              <div>
                                <span style={{ fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: '0.25rem' }}>
                                  State After Mutation:
                                </span>
                                <pre style={{ margin: 0, padding: '0.5rem', backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', overflowX: 'auto' }}>
                                  {JSON.stringify(l.after_state || l.after || {}, null, 2)}
                                </pre>
                              </div>
                            </div>
                            <div style={{ marginTop: '0.75rem', fontSize: '0.8rem' }}>
                              <strong>Audit Note / Justification:</strong> {l.reason}
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

import React, { useState } from 'react';
import { AlertTriangle, MapPin, X } from 'lucide-react';
import Modal from '../ui/Modal';
import Button from '../ui/Button';
import Input from '../ui/Input';
import toast from 'react-hot-toast';
import api from '../../api';

export default function RiderAddressIssueModal({ order, open, onClose, onIssueReported }) {
  const [issueType, setIssueType] = useState('WRONG_PIN');
  const [note, setNote] = useState('');
  const [correctedLat, setCorrectedLat] = useState('');
  const [correctedLng, setCorrectedLng] = useState('');
  const [reporting, setReporting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!note.trim()) {
      toast.error('Please describe the address difficulty or what is missing.');
      return;
    }

    const payload = {
      type: issueType,
      note: note.trim(),
    };

    if (correctedLat && correctedLng) {
      const latF = parseFloat(correctedLat);
      const lngF = parseFloat(correctedLng);
      if (!isNaN(latF) && !isNaN(lngF) && latF >= -90 && latF <= 90 && lngF >= -180 && lngF <= 180) {
        payload.corrected_lat = latF;
        payload.corrected_lng = lngF;
      }
    }

    setReporting(true);
    try {
      const res = await api.post(`rider/orders/${order.id}/address-issue/`, payload);
      toast.success('Address issue reported. Customer, owner, and support notified.');
      onIssueReported && onIssueReported(res.data);
      onClose();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to report address issue.');
    } finally {
      setReporting(false);
    }
  };

  if (!open) return null;

  return (
    <Modal open={true} onClose={onClose} title="Report Address Difficulty">
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
        <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--muted)' }}>
          Let customer and ops know what is wrong with the delivery address so they can assist immediately.
        </p>

        {/* Issue Type Selection */}
        <div>
          <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.4rem' }}>
            Problem Category:
          </label>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {[
              { type: 'WRONG_PIN', label: 'Wrong Pin Location', desc: 'The map pin points to the wrong building or street.' },
              { type: 'INCOMPLETE', label: 'Incomplete Address Details', desc: 'Missing door number, block, tower, or gate info.' },
              { type: 'NOT_FOUND', label: 'Address Cannot Be Located', desc: 'Street or building does not appear to exist nearby.' },
            ].map((opt) => (
              <label
                key={opt.type}
                onClick={() => setIssueType(opt.type)}
                style={{
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: 8,
                  padding: '0.5rem 0.75rem',
                  borderRadius: 'var(--radius-sm)',
                  border: `1px solid ${issueType === opt.type ? 'var(--primary)' : 'var(--border)'}`,
                  backgroundColor: issueType === opt.type ? 'rgba(255, 107, 53, 0.05)' : 'var(--bg)',
                  cursor: 'pointer',
                }}
              >
                <input
                  type="radio"
                  name="issueType"
                  checked={issueType === opt.type}
                  onChange={() => setIssueType(opt.type)}
                  style={{ marginTop: 3 }}
                />
                <div>
                  <div style={{ fontWeight: 700, fontSize: '0.82rem' }}>{opt.label}</div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>{opt.desc}</div>
                </div>
              </label>
            ))}
          </div>
        </div>

        {/* Details Note */}
        <div>
          <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
            Issue Details (Mandatory):
          </label>
          <textarea
            rows={3}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. Pin shows inside an empty field. Security at Gate 1 says customer is in Tower B..."
            required
            style={{ width: '100%', padding: '0.5rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', background: 'var(--bg)', fontSize: '0.82rem' }}
          />
        </div>

        {/* Optional Corrected Coordinates */}
        <div>
          <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
            Corrected Coordinates (Optional):
          </label>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
            <Input
              placeholder="Corrected Lat"
              type="number"
              step="0.000001"
              value={correctedLat}
              onChange={(e) => setCorrectedLat(e.target.value)}
            />
            <Input
              placeholder="Corrected Lng"
              type="number"
              step="0.000001"
              value={correctedLng}
              onChange={(e) => setCorrectedLng(e.target.value)}
            />
          </div>
        </div>

        {/* Actions */}
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
          <Button type="button" variant="outline" size="sm" onClick={onClose} disabled={reporting}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" size="sm" loading={reporting} disabled={reporting || !note.trim()}>
            Submit Address Issue
          </Button>
        </div>
      </form>
    </Modal>
  );
}

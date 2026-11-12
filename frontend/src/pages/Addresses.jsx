import React, { useState, useEffect, useCallback } from 'react';
import { MapPin, Plus, Trash2, CheckCircle2, Home, Briefcase, MoreHorizontal } from 'lucide-react';
import api from '../api';
import AddressPicker from '../components/AddressPicker';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';
import toast from 'react-hot-toast';

export default function Addresses() {
  const [addresses, setAddresses] = useState([]);
  const [loading, setLoading] = useState(true);

  // Add modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [label, setLabel] = useState('Home');
  const [addressLine, setAddressLine] = useState('');
  const [landmark, setLandmark] = useState('');
  const [coords, setCoords] = useState({ lat: 13.0418, lng: 80.2341 });
  const [isDefault, setIsDefault] = useState(false);
  const [saving, setSaving] = useState(false);

  const fetchAddresses = useCallback(async () => {
    try {
      const res = await api.get('addresses/');
      setAddresses(res.data);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAddresses();
  }, [fetchAddresses]);

  const handleAddAddress = async (e) => {
    e.preventDefault();
    if (!addressLine.trim()) {
      toast.error('Please enter the street address');
      return;
    }
    setSaving(true);
    try {
      await api.post('addresses/', {
        label,
        address_line: addressLine,
        landmark,
        lat: coords.lat,
        lng: coords.lng,
        is_default: isDefault,
      });
      toast.success('Address added!');
      setModalOpen(false);
      setAddressLine('');
      setLandmark('');
      await fetchAddresses();
    } catch {
      toast.error('Could not save address');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this address?')) return;
    try {
      await api.delete(`addresses/${id}/`);
      toast.success('Address removed');
      setAddresses((prev) => prev.filter((a) => a.id !== id));
    } catch {
      toast.error('Could not delete address');
    }
  };

  const handleSetDefault = async (id) => {
    try {
      await api.patch(`addresses/${id}/`, { is_default: true });
      toast.success('Default address updated');
      await fetchAddresses();
    } catch {
      toast.error('Could not update default');
    }
  };

  return (
    <div style={{ maxWidth: 720, margin: '0 auto', paddingBottom: '6rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
        <h1 style={{ fontSize: '1.75rem' }}>Saved Addresses</h1>
        <Button variant="primary" size="sm" icon={Plus} onClick={() => setModalOpen(true)}>
          Add New Address
        </Button>
      </div>

      {loading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {[1, 2].map((i) => (
            <Skeleton key={i} height={110} borderRadius="var(--radius-md)" />
          ))}
        </div>
      ) : addresses.length === 0 ? (
        <EmptyState
          icon={MapPin}
          title="No addresses saved yet"
          subtitle="Save your home, office, and other delivery addresses for fast checkout."
          actionLabel="Add Address"
          onAction={() => setModalOpen(true)}
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {addresses.map((addr) => (
            <div
              key={addr.id}
              style={{
                background: 'var(--surface)',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
                padding: '1.25rem',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'flex-start',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                  <strong style={{ fontSize: '1rem', color: 'var(--ink)' }}>{addr.label}</strong>
                  {addr.has_verified_pin && (
                    <span
                      style={{
                        fontSize: '0.72rem',
                        fontWeight: 700,
                        color: 'var(--success)',
                        background: 'rgba(46, 125, 50, 0.1)',
                        padding: '2px 8px',
                        borderRadius: 999,
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 4,
                      }}
                    >
                      <CheckCircle2 size={12} />
                      Verified drop point
                    </span>
                  )}
                  {addr.is_default && (
                    <span
                      style={{
                        fontSize: '0.72rem',
                        fontWeight: 700,
                        color: 'var(--success)',
                        background: 'var(--success-bg)',
                        padding: '2px 8px',
                        borderRadius: 999,
                      }}
                    >
                      DEFAULT
                    </span>
                  )}
                </div>
                <p style={{ fontSize: '0.88rem', color: 'var(--muted)', lineHeight: 1.4, maxWidth: 480 }}>
                  {addr.address_line}
                  {addr.landmark && ` (Landmark: ${addr.landmark})`}
                </p>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                {!addr.is_default && (
                  <button
                    type="button"
                    onClick={() => handleSetDefault(addr.id)}
                    style={{ fontSize: '0.8rem', color: 'var(--primary)', fontWeight: 600, cursor: 'pointer' }}
                  >
                    Set Default
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleDelete(addr.id)}
                  style={{
                    color: 'var(--danger)',
                    cursor: 'pointer',
                    padding: 4,
                  }}
                  title="Delete address"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Add Address Modal with Map */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Add Delivery Address"
        maxWidth="580px"
      >
        <form onSubmit={handleAddAddress}>
          <div style={{ display: 'flex', gap: 8, marginBottom: '1rem' }}>
            {['Home', 'Work', 'Other'].map((lbl) => (
              <button
                key={lbl}
                type="button"
                onClick={() => setLabel(lbl)}
                style={{
                  flex: 1,
                  padding: '8px 12px',
                  borderRadius: 'var(--radius-pill)',
                  border: label === lbl ? '1.5px solid var(--primary)' : '1px solid var(--border)',
                  background: label === lbl ? 'var(--primary-light)' : 'var(--surface)',
                  color: label === lbl ? 'var(--primary)' : 'var(--ink)',
                  fontWeight: 700,
                  fontSize: '0.88rem',
                  cursor: 'pointer',
                }}
              >
                {lbl}
              </button>
            ))}
          </div>

          <div style={{ marginBottom: '1rem' }}>
            <AddressPicker
              onSelect={(loc) => {
                setAddressLine(loc.address);
                setCoords({ lat: loc.lat, lng: loc.lng });
              }}
            />
          </div>

          <div style={{ marginBottom: '1rem' }}>
            <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
              House / Flat / Building Name
            </label>
            <input
              type="text"
              value={addressLine}
              onChange={(e) => setAddressLine(e.target.value)}
              placeholder="e.g. Flat 302, Green Valley Apartments"
              required
            />
          </div>

          <div style={{ marginBottom: '1rem' }}>
            <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
              Landmark (Optional)
            </label>
            <input
              type="text"
              value={landmark}
              onChange={(e) => setLandmark(e.target.value)}
              placeholder="e.g. Opposite Park / Near Bus Stop"
            />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: '1.5rem' }}>
            <input
              type="checkbox"
              id="set-as-default"
              checked={isDefault}
              onChange={(e) => setIsDefault(e.target.checked)}
              style={{ width: 'auto' }}
            />
            <label htmlFor="set-as-default" style={{ fontSize: '0.88rem', cursor: 'pointer', fontWeight: 500 }}>
              Make this my default delivery address
            </label>
          </div>

          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <Button variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" loading={saving}>
              Save Address
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}


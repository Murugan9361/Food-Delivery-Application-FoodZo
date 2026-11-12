import React, { useState, useEffect, useCallback } from 'react';
import { MapPin, Navigation, RotateCcw, AlertTriangle, Check, X, ShieldAlert } from 'lucide-react';
import Modal from '../ui/Modal';
import Button from '../ui/Button';
import Input from '../ui/Input';
import { useGoogleMaps } from '../../map/useGoogleMaps';
import MapPlaceholder from '../../map/MapPlaceholder';
import toast from 'react-hot-toast';
import api from '../../api';

export default function RiderDropPointModal({ order, open, onClose, onPinSaved, initialPin = null }) {
  const { isLoaded, loadError } = useGoogleMaps();
  const defaultLat = Number(order?.customer?.lat || order?.dest_lat || 13.0827);
  const defaultLng = Number(order?.customer?.lng || order?.dest_lng || 80.2707);

  const [lat, setLat] = useState(initialPin?.lat ? Number(initialPin.lat) : defaultLat);
  const [lng, setLng] = useState(initialPin?.lng ? Number(initialPin.lng) : defaultLng);
  const [accuracy, setAccuracy] = useState(initialPin?.accuracy_m || null);
  const [source, setSource] = useState(initialPin?.source || 'GPS');
  const [kind, setKind] = useState(initialPin?.kind || 'DROP_POINT');
  const [landmark, setLandmark] = useState(initialPin?.landmark || '');
  const [gate, setGate] = useState(initialPin?.gate || '');
  const [floor, setFloor] = useState(initialPin?.floor || '');
  const [note, setNote] = useState(initialPin?.note || '');
  const [saving, setSaving] = useState(false);
  const [locating, setLocating] = useState(false);

  // Sync offline queued pins
  const queueOfflinePin = (pinPayload) => {
    try {
      const stored = JSON.parse(localStorage.getItem('foodzo_offline_pins') || '[]');
      stored.push(pinPayload);
      localStorage.setItem('foodzo_offline_pins', JSON.stringify(stored));
      toast.success('Offline mode: Drop point saved locally and will sync when reconnected.');
    } catch {
      toast.error('Failed to store pin in offline cache.');
    }
  };

  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      toast.error('Geolocation is not supported by your device.');
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(Number(pos.coords.latitude.toFixed(6)));
        setLng(Number(pos.coords.longitude.toFixed(6)));
        setAccuracy(Math.round(pos.coords.accuracy));
        setSource('GPS');
        setLocating(false);
        toast.success(`Location locked (±${Math.round(pos.coords.accuracy)}m)`);
      },
      (err) => {
        setLocating(false);
        setSource('MANUAL');
        toast.error(`Unable to retrieve GPS: ${err.message}. Switched to manual approximate mode.`);
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 10000 }
    );
  };

  const handleRecenter = () => {
    setLat(defaultLat);
    setLng(defaultLng);
    setSource('MANUAL');
    toast('Recentered to original order coordinates.');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (lat === null || lng === null || isNaN(lat) || isNaN(lng)) {
      toast.error('Please enter or select valid latitude and longitude.');
      return;
    }
    if (lat < -90 || lat > 90 || lng < -180 || lng > 180) {
      toast.error('Coordinates out of range (-90..90, -180..180).');
      return;
    }

    const payload = {
      lat: Number(lat),
      lng: Number(lng),
      accuracy_m: accuracy,
      source: source,
      kind: kind,
      landmark: landmark.trim(),
      gate: gate.trim(),
      floor: floor.trim(),
      note: note.trim(),
    };

    setSaving(true);
    if (!navigator.onLine) {
      queueOfflinePin({ order_id: order.id, ...payload });
      setSaving(false);
      onPinSaved && onPinSaved({ ...payload, id: `offline-${Date.now()}`, customer_status: 'PENDING' });
      onClose();
      return;
    }

    try {
      const res = await api.post(`rider/orders/${order.id}/pins/`, payload);
      if (res.data?.warning) {
        toast((t) => (
          <span>⚠️ {res.data.warning}</span>
        ), { duration: 5000, icon: '⚠️' });
      }
      toast.success('Exact drop point marked successfully!');
      onPinSaved && onPinSaved(res.data);
      onClose();
    } catch (err) {
      if (!err.response) {
        // Network offline error
        queueOfflinePin({ order_id: order.id, ...payload });
        onPinSaved && onPinSaved({ ...payload, id: `offline-${Date.now()}`, customer_status: 'PENDING' });
        onClose();
      } else {
        toast.error(err.response?.data?.detail || 'Failed to save drop point pin.');
      }
    } finally {
      setSaving(false);
    }
  };

  if (!open) return null;

  return (
    <Modal open={true} onClose={onClose} title="Mark Exact Drop Point">
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem', maxHeight: '78vh', overflowY: 'auto' }}>
        {/* Source & Approximate Badge */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div style={{ display: 'flex', gap: '0.35rem' }}>
            <span
              style={{
                fontSize: '0.72rem',
                padding: '2px 8px',
                borderRadius: '12px',
                fontWeight: 700,
                backgroundColor: source === 'GPS' ? 'rgba(27,166,114,0.15)' : 'rgba(245,158,11,0.15)',
                color: source === 'GPS' ? 'var(--success)' : '#D97706',
              }}
            >
              {source === 'GPS' ? '📍 GPS Position' : '⚠️ Manual / Approximate'}
            </span>
            {accuracy && (
              <span style={{ fontSize: '0.72rem', padding: '2px 8px', borderRadius: '12px', backgroundColor: 'var(--bg)', color: 'var(--muted)' }}>
                ±{accuracy}m accuracy
              </span>
            )}
          </div>

          <div style={{ display: 'flex', gap: '0.35rem' }}>
            <Button
              type="button"
              variant="outline"
              size="sm"
              icon={<Navigation size={12} />}
              onClick={handleUseCurrentLocation}
              disabled={locating}
            >
              {locating ? 'Locating...' : 'Use Current GPS'}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              icon={<RotateCcw size={12} />}
              onClick={handleRecenter}
            >
              Reset
            </Button>
          </div>
        </div>

        {/* Map Display / Manual Fallback */}
        <div style={{ width: '100%', height: 180, borderRadius: 'var(--radius-md)', overflow: 'hidden', border: '1px solid var(--border)', position: 'relative' }}>
          {!isLoaded || loadError ? (
            <div style={{ padding: '1rem', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', backgroundColor: 'var(--bg)' }}>
              <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginBottom: '0.5rem', textAlign: 'center' }}>
                Map preview unavailable. Enter manual latitude and longitude below:
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                <Input
                  label="Latitude"
                  type="number"
                  step="0.000001"
                  value={lat}
                  onChange={(e) => {
                    setLat(Number(e.target.value));
                    setSource('MANUAL');
                  }}
                />
                <Input
                  label="Longitude"
                  type="number"
                  step="0.000001"
                  value={lng}
                  onChange={(e) => {
                    setLng(Number(e.target.value));
                    setSource('MANUAL');
                  }}
                />
              </div>
            </div>
          ) : (
            <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'var(--bg)' }}>
              <div style={{ textAlign: 'center' }}>
                <MapPin size={28} color="var(--primary)" style={{ animation: 'bounce 1s infinite' }} />
                <div style={{ fontSize: '0.75rem', fontWeight: 700, marginTop: 4 }}>
                  Pin Location: {lat.toFixed(5)}, {lng.toFixed(5)}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Manual Coordinates Grid */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
          <div>
            <label style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: 2 }}>Latitude</label>
            <Input
              type="number"
              step="0.000001"
              value={lat}
              onChange={(e) => {
                setLat(Number(e.target.value));
                setSource('MANUAL');
              }}
            />
          </div>
          <div>
            <label style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: 2 }}>Longitude</label>
            <Input
              type="number"
              step="0.000001"
              value={lng}
              onChange={(e) => {
                setLng(Number(e.target.value));
                setSource('MANUAL');
              }}
            />
          </div>
        </div>

        {/* Detailed Drop Location Notes */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
          <div>
            <label style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: 2 }}>Gate / Entrance</label>
            <Input
              placeholder="e.g. Gate 2 / North Wing"
              value={gate}
              onChange={(e) => setGate(e.target.value)}
              maxLength={50}
            />
          </div>
          <div>
            <label style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: 2 }}>Floor / Door</label>
            <Input
              placeholder="e.g. 3rd Floor, Flat 302"
              value={floor}
              onChange={(e) => setFloor(e.target.value)}
              maxLength={50}
            />
          </div>
        </div>

        <div>
          <label style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: 2 }}>Prominent Landmark</label>
          <Input
            placeholder="e.g. Opposite Green Park Bank ATM"
            value={landmark}
            onChange={(e) => setLandmark(e.target.value)}
            maxLength={150}
          />
        </div>

        <div>
          <label style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)', display: 'block', marginBottom: 2 }}>
            Rider Navigation Notes (Max 200 chars)
          </label>
          <textarea
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. Call guard on arrival, lift is on the left corner..."
            maxLength={200}
            style={{ width: '100%', padding: '0.5rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', background: 'var(--bg)', fontSize: '0.82rem', resize: 'none' }}
          />
          <div style={{ fontSize: '0.68rem', color: 'var(--muted)', textAlign: 'right' }}>
            {note.length}/200
          </div>
        </div>

        {/* Action Buttons */}
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.25rem' }}>
          <Button type="button" variant="outline" size="sm" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" size="sm" loading={saving} disabled={saving}>
            Save Drop Point
          </Button>
        </div>
      </form>
    </Modal>
  );
}

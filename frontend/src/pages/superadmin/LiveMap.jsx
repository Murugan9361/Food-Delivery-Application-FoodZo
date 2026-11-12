import React, { useState, useEffect } from 'react';
import { GoogleMap, MarkerF, InfoWindowF } from '@react-google-maps/api';
import { useGoogleMaps } from '../../map/useGoogleMaps';
import { Bike, Store, ShoppingBag, RefreshCw, AlertTriangle, Layers, Navigation } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import api from '../../api';

const DEFAULT_CENTER = { lat: 13.0418, lng: 80.2341 }; // T. Nagar, Chennai

export default function LiveMap() {
  const { isLoaded, loadError, hasApiKey } = useGoogleMaps();
  const [mapData, setMapData] = useState({ restaurants: [], riders: [], orders: [] });
  const [selectedMarker, setSelectedMarker] = useState(null);
  const [filterType, setFilterType] = useState('ALL'); // 'ALL' | 'RIDERS' | 'ORDERS' | 'RESTAURANTS'
  const [loading, setLoading] = useState(true);

  const fetchMapData = async () => {
    try {
      const res = await api.get('superadmin/map/');
      setMapData(res.data);
    } catch {}
    finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMapData();
    const interval = setInterval(() => {
      if (!document.hidden) fetchMapData();
    }, 5000);
    return () => clearInterval(interval);
  }, []);

  const restaurants = mapData.restaurants || [];
  const riders = mapData.riders || [];
  const orders = mapData.orders || mapData.active_orders || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', height: 'calc(100vh - 120px)' }}>
      {/* Top Controls Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>
            Live Geolocation Telemetry
          </h1>
          <p style={{ margin: '0.2rem 0 0', color: 'var(--muted)', fontSize: '0.8rem' }}>
            Real-time coordinates of active restaurants, GPS riders, and delivery destinations
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          {/* Filters */}
          <div style={{ display: 'flex', backgroundColor: 'var(--surface)', padding: 3, borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
            {['ALL', 'RIDERS', 'ORDERS', 'RESTAURANTS'].map((f) => (
              <button
                key={f}
                onClick={() => setFilterType(f)}
                style={{
                  padding: '0.35rem 0.65rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: filterType === f ? '#E11D48' : 'transparent',
                  color: filterType === f ? '#fff' : 'var(--ink)',
                  fontWeight: 700,
                  fontSize: '0.75rem',
                  cursor: 'pointer',
                }}
              >
                {f}
              </button>
            ))}
          </div>

          <Button
            size="sm"
            variant="ghost"
            data-testid="sa-map-refresh"
            aria-label="Refresh Live Fleet Tracking Map"
            onClick={fetchMapData}
          >
            <RefreshCw size={14} />
          </Button>
        </div>
      </div>

      {/* Main Map Container */}
      <div style={{ flex: 1, display: 'flex', gap: '1rem', position: 'relative', overflow: 'hidden', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)' }}>
        {/* Map View */}
        <div style={{ flex: 1, position: 'relative', height: '100%', backgroundColor: 'var(--surface)' }}>
          {!hasApiKey ? (
            <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '2rem', textAlign: 'center' }}>
              <AlertTriangle size={36} color="#F59E0B" style={{ marginBottom: '1rem' }} />
              <h3 style={{ margin: 0, fontWeight: 700 }}>Google Maps Key Not Configured</h3>
              <p style={{ color: 'var(--muted)', fontSize: '0.88rem', maxWidth: 420, marginTop: '0.5rem' }}>
                Google Maps preview placeholder. Add <code>VITE_GOOGLE_MAPS_API_KEY</code> to <code>frontend/.env</code> to enable the live interactive vector map.
              </p>
              <div style={{ display: 'flex', gap: '1rem', marginTop: '1rem', fontSize: '0.85rem' }}>
                <span>🏪 <strong>{restaurants.length}</strong> Restaurants</span>
                <span>🛵 <strong>{riders.length}</strong> Riders</span>
                <span>📦 <strong>{orders.length}</strong> Active Orders</span>
              </div>
            </div>
          ) : !isLoaded ? (
            <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--muted)' }}>
              Loading Google Maps Platform...
            </div>
          ) : (
            <GoogleMap
              mapContainerStyle={{ width: '100%', height: '100%' }}
              center={DEFAULT_CENTER}
              zoom={13}
              options={{
                disableDefaultUI: false,
                zoomControl: true,
                mapTypeControl: false,
                streetViewControl: false,
                fullscreenControl: true,
              }}
            >
              {/* Restaurant Markers */}
              {(filterType === 'ALL' || filterType === 'RESTAURANTS') &&
                restaurants.map((r) => (
                  <MarkerF
                    key={`resto-${r.id}`}
                    position={{ lat: r.lat, lng: r.lng }}
                    onClick={() => setSelectedMarker({ type: 'RESTAURANT', data: r })}
                  />
                ))}

              {/* Rider Markers */}
              {(filterType === 'ALL' || filterType === 'RIDERS') &&
                riders.map((rd) => (
                  <MarkerF
                    key={`rider-${rd.id}`}
                    position={{ lat: rd.lat, lng: rd.lng }}
                    onClick={() => setSelectedMarker({ type: 'RIDER', data: rd })}
                  />
                ))}

              {/* Order Destination Markers */}
              {(filterType === 'ALL' || filterType === 'ORDERS') &&
                orders.map((o) => (
                  <MarkerF
                    key={`order-${o.id}`}
                    position={{ lat: o.dest_lat, lng: o.dest_lng }}
                    onClick={() => setSelectedMarker({ type: 'ORDER', data: o })}
                  />
                ))}

              {selectedMarker && (
                <InfoWindowF
                  position={{
                    lat: selectedMarker.data.lat || selectedMarker.data.dest_lat,
                    lng: selectedMarker.data.lng || selectedMarker.data.dest_lng,
                  }}
                  onCloseClick={() => setSelectedMarker(null)}
                >
                  <div style={{ padding: 4, minWidth: 160, color: '#1E293B' }}>
                    <div style={{ fontWeight: 800, fontSize: '0.9rem' }}>
                      {selectedMarker.type === 'RESTAURANT' && `🏪 ${selectedMarker.data.name}`}
                      {selectedMarker.type === 'RIDER' && `🛵 ${selectedMarker.data.username}`}
                      {selectedMarker.type === 'ORDER' && `📦 Order #${selectedMarker.data.id}`}
                    </div>
                    <div style={{ fontSize: '0.75rem', marginTop: 4, color: '#64748B' }}>
                      {selectedMarker.type === 'RESTAURANT' && `${selectedMarker.data.address || selectedMarker.data.cuisine}`}
                      {selectedMarker.type === 'RIDER' && `Status: ${selectedMarker.data.status} • Battery: OK`}
                      {selectedMarker.type === 'ORDER' && `Status: ${selectedMarker.data.status} • Total: ₹${selectedMarker.data.total}`}
                    </div>
                  </div>
                </InfoWindowF>
              )}
            </GoogleMap>
          )}
        </div>

        {/* Side Telemetry Drawer */}
        <div
          style={{
            width: 320,
            backgroundColor: 'var(--surface)',
            borderLeft: '1px solid var(--border)',
            display: 'flex',
            flexDirection: 'column',
            overflowY: 'auto',
            padding: '1rem',
            gap: '1rem',
          }}
          className="hide-mobile"
        >
          <div style={{ fontSize: '0.85rem', fontWeight: 800, textTransform: 'uppercase', color: 'var(--muted)' }}>
            Live Entities on Map
          </div>

          <div>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: '0.4rem', color: '#10B981' }}>
              Riders Active ({riders.length})
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
              {riders.map((rd) => (
                <div key={rd.id} style={{ padding: '0.45rem', borderRadius: 'var(--radius-sm)', backgroundColor: 'var(--bg)', fontSize: '0.8rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>{rd.username}</span>
                  <span style={{ fontSize: '0.7rem', color: rd.is_stale ? '#EF4444' : '#10B981', fontWeight: 700 }}>
                    {rd.is_stale ? 'GPS Stale' : 'Live'}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: '0.4rem', color: '#E11D48' }}>
              Active Orders in Transit ({orders.length})
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
              {orders.map((o) => (
                <div key={o.id} style={{ padding: '0.45rem', borderRadius: 'var(--radius-sm)', backgroundColor: 'var(--bg)', fontSize: '0.8rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700 }}>
                    <span>#{o.id}</span>
                    <span style={{ color: '#E11D48' }}>{o.status}</span>
                  </div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 2 }}>
                    {o.restaurant_name} ➔ {o.delivery_address || 'Customer'}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

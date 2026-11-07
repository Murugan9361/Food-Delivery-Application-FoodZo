import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { GoogleMap, OverlayView, DirectionsRenderer } from '@react-google-maps/api';
import { useGoogleMaps } from '../map/useGoogleMaps';
import MapPlaceholder from '../map/MapPlaceholder';
import { lightMapStyle, darkMapStyle } from '../map/mapStyles';
import { useTheme } from '../context/ThemeContext';
import { RestaurantPin, CustomerPin, RiderPin, DestinationPin } from './map/CustomMarkers';
import { Navigation, Clock, Compass } from 'lucide-react';
import Button from './ui/Button';

const DEFAULT_CENTER = { lat: 13.0827, lng: 80.2707 };

function calculateDistanceMeters(p1, p2) {
  if (!p1 || !p2) return Infinity;
  const R = 6371e3;
  const φ1 = (p1.lat * Math.PI) / 180;
  const φ2 = (p2.lat * Math.PI) / 180;
  const Δφ = ((p2.lat - p1.lat) * Math.PI) / 180;
  const Δλ = ((p2.lng - p1.lng) * Math.PI) / 180;
  const a = Math.sin(Δφ / 2) * Math.sin(Δφ / 2) +
            Math.cos(φ1) * Math.cos(φ2) *
            Math.sin(Δλ / 2) * Math.sin(Δλ / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

function calculateHeading(from, to) {
  if (!from || !to) return 0;
  const y = Math.sin((to.lng - from.lng) * (Math.PI / 180)) * Math.cos(to.lat * (Math.PI / 180));
  const x = Math.cos(from.lat * (Math.PI / 180)) * Math.sin(to.lat * (Math.PI / 180)) -
            Math.sin(from.lat * (Math.PI / 180)) * Math.cos(to.lat * (Math.PI / 180)) * Math.cos((to.lng - from.lng) * (Math.PI / 180));
  const brng = Math.atan2(y, x) * (180 / Math.PI);
  return (brng + 360) % 360;
}

function secsAgo(ts) {
  if (!ts) return null;
  return Math.round((Date.now() - new Date(ts).getTime()) / 1000);
}

export default function LiveMap({ order }) {
  const { isLoaded, isLoading, loadError, hasKey } = useGoogleMaps();
  const { theme } = useTheme();

  const [map, setMap] = useState(null);
  const [directions, setDirections] = useState(null);
  const [riderHeading, setRiderHeading] = useState(0);

  const directionsServiceRef = useRef(null);
  const lastDirectionsTimeRef = useRef(0);
  const lastOriginRef = useRef(null);
  const lastStatusRef = useRef(null);
  const directionsCacheRef = useRef(new Map());
  const lastRiderPosRef = useRef(null);

  const restaurantPos = useMemo(() => (
    order?.restaurant_lat ? { lat: parseFloat(order.restaurant_lat), lng: parseFloat(order.restaurant_lng) } : null
  ), [order?.restaurant_lat, order?.restaurant_lng]);

  const destPos = useMemo(() => (
    order?.dest_lat ? { lat: parseFloat(order.dest_lat), lng: parseFloat(order.dest_lng) } : null
  ), [order?.dest_lat, order?.dest_lng]);

  const riderPos = useMemo(() => (
    order?.partner_lat ? { lat: parseFloat(order.partner_lat), lng: parseFloat(order.partner_lng) } : null
  ), [order?.partner_lat, order?.partner_lng]);

  const customerLivePos = useMemo(() => (
    order?.customer_live_lat ? { lat: parseFloat(order.customer_live_lat), lng: parseFloat(order.customer_live_lng) } : null
  ), [order?.customer_live_lat, order?.customer_live_lng]);

  const riderUpdatedAgo = secsAgo(order?.location_updated_at);

  // Update rider heading when position moves
  useEffect(() => {
    if (riderPos) {
      if (lastRiderPosRef.current) {
        const dist = calculateDistanceMeters(lastRiderPosRef.current, riderPos);
        if (dist > 3) {
          const heading = calculateHeading(lastRiderPosRef.current, riderPos);
          setRiderHeading(heading);
        }
      }
      lastRiderPosRef.current = { ...riderPos };
    }
  }, [riderPos]);

  // Directions API with strict rate-limiting, >50m threshold, status change check, and caching
  const fetchDirections = useCallback(() => {
    if (!window.google?.maps || !isLoaded) return;
    if (!directionsServiceRef.current) {
      directionsServiceRef.current = new window.google.maps.DirectionsService();
    }

    let origin = null;
    let destination = null;

    if (order?.status === 'OUT_FOR_DELIVERY' && riderPos) {
      origin = riderPos;
      destination = customerLivePos || destPos;
    } else if (['PLACED', 'ACCEPTED', 'PREPARING', 'READY'].includes(order?.status) && restaurantPos) {
      origin = restaurantPos;
      destination = customerLivePos || destPos;
    }

    if (!origin || !destination) return;

    const now = Date.now();
    const statusChanged = lastStatusRef.current !== order?.status;
    const originDistanceMoved = lastOriginRef.current
      ? calculateDistanceMeters(lastOriginRef.current, origin)
      : Infinity;

    // Cache key based on status and rounded coordinates
    const cacheKey = `${order?.status}-${origin.lat.toFixed(4)},${origin.lng.toFixed(4)}->${destination.lat.toFixed(4)},${destination.lng.toFixed(4)}`;

    // Rule: Directions only when status changes, or origin moved > 50m, and at most once every 30s
    const timeSinceLastFetch = now - lastDirectionsTimeRef.current;
    if (!statusChanged && originDistanceMoved < 50 && timeSinceLastFetch < 30000) {
      return;
    }

    // Check memory cache first
    if (directionsCacheRef.current.has(cacheKey)) {
      setDirections(directionsCacheRef.current.get(cacheKey));
      lastDirectionsTimeRef.current = now;
      lastStatusRef.current = order?.status;
      lastOriginRef.current = { ...origin };
      return;
    }

    // Rate-limit API network call to once every 30s unless status changed
    if (!statusChanged && timeSinceLastFetch < 30000) {
      return;
    }

    lastDirectionsTimeRef.current = now;
    lastStatusRef.current = order?.status;
    lastOriginRef.current = { ...origin };

    directionsServiceRef.current.route(
      {
        origin,
        destination,
        travelMode: window.google.maps.TravelMode.DRIVING,
      },
      (result, status) => {
        if (status === window.google.maps.DirectionsStatus.OK && result) {
          directionsCacheRef.current.set(cacheKey, result);
          setDirections(result);
        }
      }
    );
  }, [isLoaded, order?.status, riderPos, customerLivePos, destPos, restaurantPos]);

  useEffect(() => {
    fetchDirections();
  }, [fetchDirections]);

  // Fit bounds to include all relevant points
  const recenter = useCallback(() => {
    if (!map || !window.google?.maps) return;
    const bounds = new window.google.maps.LatLngBounds();
    [restaurantPos, destPos, riderPos, customerLivePos].forEach((p) => {
      if (p) bounds.extend(p);
    });
    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, { top: 50, bottom: 50, left: 50, right: 50 });
    }
  }, [map, restaurantPos, destPos, riderPos, customerLivePos]);

  useEffect(() => {
    recenter();
  }, [recenter]);

  // If no API key or load error, render friendly placeholder card with coordinates summary
  if (!hasKey || loadError) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <MapPlaceholder
          height="320px"
          error={loadError}
          title="Live Tracking Map (Offline Preview)"
          subtitle="Map service unavailable. Live coordinates received from server:"
        >
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              gap: '0.5rem',
              width: '100%',
              maxWidth: 420,
              textAlign: 'left',
              marginTop: '0.5rem',
              fontSize: '0.8rem',
            }}
          >
            {restaurantPos && (
              <div style={{ padding: '0.5rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)' }}>
                🍴 <strong>Kitchen:</strong> {restaurantPos.lat.toFixed(4)}, {restaurantPos.lng.toFixed(4)}
              </div>
            )}
            {destPos && (
              <div style={{ padding: '0.5rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)' }}>
                🏠 <strong>Drop:</strong> {destPos.lat.toFixed(4)}, {destPos.lng.toFixed(4)}
              </div>
            )}
            {riderPos && (
              <div style={{ padding: '0.5rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)' }}>
                🚴 <strong>Rider:</strong> {riderPos.lat.toFixed(4)}, {riderPos.lng.toFixed(4)}
              </div>
            )}
            {customerLivePos && (
              <div style={{ padding: '0.5rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)' }}>
                👤 <strong>Live You:</strong> {customerLivePos.lat.toFixed(4)}, {customerLivePos.lng.toFixed(4)}
              </div>
            )}
          </div>
        </MapPlaceholder>
      </div>
    );
  }

  if (isLoading) {
    return <MapPlaceholder height="350px" isLoading={true} />;
  }

  const leg = directions?.routes?.[0]?.legs?.[0];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
      {/* Route Distance & Duration Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          {leg && (
            <>
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 4,
                  padding: '3px 10px',
                  borderRadius: 999,
                  backgroundColor: 'rgba(59, 130, 246, 0.1)',
                  color: '#2563EB',
                  fontSize: '0.82rem',
                  fontWeight: 700,
                }}
              >
                <Compass size={14} /> {leg.distance?.text}
              </span>
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 4,
                  padding: '3px 10px',
                  borderRadius: 999,
                  backgroundColor: 'rgba(27, 166, 114, 0.1)',
                  color: 'var(--success)',
                  fontSize: '0.82rem',
                  fontWeight: 700,
                }}
              >
                <Clock size={14} /> ETA: {leg.duration?.text}
              </span>
            </>
          )}

          {riderUpdatedAgo !== null && (
            <span
              style={{
                fontSize: '0.75rem',
                color: riderUpdatedAgo > 60 ? 'var(--warning)' : 'var(--muted)',
                fontWeight: 600,
              }}
            >
              {riderUpdatedAgo > 60
                ? `⚠ Rider location idle (${riderUpdatedAgo}s ago)`
                : `🟢 Rider active (${riderUpdatedAgo}s ago)`}
            </span>
          )}
        </div>

        <Button variant="ghost" size="sm" onClick={recenter} icon={<Navigation size={14} />}>
          Recenter
        </Button>
      </div>

      {/* Styled Interactive Google Map */}
      <div
        style={{
          width: '100%',
          height: 380,
          borderRadius: 'var(--radius-lg)',
          overflow: 'hidden',
          border: '1px solid var(--border)',
          position: 'relative',
        }}
      >
        <GoogleMap
          mapContainerStyle={{ width: '100%', height: '100%' }}
          center={restaurantPos || destPos || DEFAULT_CENTER}
          zoom={14}
          onLoad={setMap}
          options={{
            styles: theme === 'dark' ? darkMapStyle : lightMapStyle,
            disableDefaultUI: true,
            zoomControl: true,
            gestureHandling: 'greedy',
          }}
        >
          {/* Custom HTML Restaurant Pin */}
          {restaurantPos && (
            <OverlayView
              position={restaurantPos}
              mapPaneName={OverlayView.OVERLAY_MOUSE_TARGET}
            >
              <div style={{ transform: 'translate(-50%, -100%)' }}>
                <RestaurantPin
                  restaurant={{
                    name: order?.restaurant_name || 'Kitchen',
                    logo: order?.restaurant_logo,
                    delivery_time_min: 30,
                  }}
                  isSelected={true}
                />
              </div>
            </OverlayView>
          )}

          {/* Custom HTML Customer Drop Location Pin */}
          {destPos && (
            <OverlayView
              position={destPos}
              mapPaneName={OverlayView.OVERLAY_MOUSE_TARGET}
            >
              <div style={{ transform: 'translate(-50%, -100%)' }}>
                <DestinationPin />
              </div>
            </OverlayView>
          )}

          {/* Customer Live GPS Position Pin */}
          {customerLivePos && (
            <OverlayView
              position={customerLivePos}
              mapPaneName={OverlayView.OVERLAY_MOUSE_TARGET}
            >
              <div style={{ transform: 'translate(-50%, -50%)' }}>
                <CustomerPin />
              </div>
            </OverlayView>
          )}

          {/* Custom HTML Animated Delivery Rider Bike Pin with Heading */}
          {riderPos && (
            <OverlayView
              position={riderPos}
              mapPaneName={OverlayView.OVERLAY_MOUSE_TARGET}
            >
              <div style={{ transform: 'translate(-50%, -100%)' }}>
                <RiderPin heading={riderHeading} />
              </div>
            </OverlayView>
          )}

          {/* Directions Polyline with FoodZo Primary Accent Color */}
          {directions && (
            <DirectionsRenderer
              directions={directions}
              options={{
                suppressMarkers: true,
                polylineOptions: {
                  strokeColor: '#FF6B35',
                  strokeWeight: 5,
                  strokeOpacity: 0.85,
                },
              }}
            />
          )}
        </GoogleMap>
      </div>
    </div>
  );
}

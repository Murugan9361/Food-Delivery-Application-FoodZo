import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { useJsApiLoader, GoogleMap, Marker, DirectionsRenderer } from '@react-google-maps/api';

const LIBRARIES = ['places'];
const MAP_OPTS = { disableDefaultUI: true, zoomControl: true };
const DEFAULT_CENTER = { lat: 13.0418, lng: 80.2341 };

function secsAgo(ts) {
  if (!ts) return null;
  return Math.round((Date.now() - new Date(ts).getTime()) / 1000);
}

function lerp(a, b, t) { return a + (b - a) * t; }

function animateMarker(markerRef, fromPos, toPos, duration = 800) {
  const start = performance.now();
  function step(now) {
    const t = Math.min((now - start) / duration, 1);
    if (markerRef.current) {
      markerRef.current.setPosition({
        lat: lerp(fromPos.lat, toPos.lat, t),
        lng: lerp(fromPos.lng, toPos.lng, t),
      });
    }
    if (t < 1) requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

export default function LiveMap({ order }) {
  const apiKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY;
  const { isLoaded, loadError } = useJsApiLoader({
    googleMapsApiKey: apiKey || '',
    libraries: LIBRARIES,
  });

  const [directions, setDirections] = useState(null);
  const [map, setMap] = useState(null);
  const riderMarkerRef = useRef(null);
  const lastRiderPos = useRef(null);
  const lastDirectionsFetch = useRef(0);
  const lastOriginRef = useRef(null);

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

  // Animate rider marker smoothly
  useEffect(() => {
    if (!riderPos || !riderMarkerRef.current) return;
    if (lastRiderPos.current) {
      animateMarker(riderMarkerRef.current, lastRiderPos.current, riderPos);
    }
    lastRiderPos.current = { ...riderPos };
  }, [riderPos?.lat, riderPos?.lng]);

  // Fetch directions (rate-limited, only when status or origin changes meaningfully)
  const fetchDirections = useCallback(() => {
    if (!window.google || !isLoaded) return;
    const now = Date.now();
    if (now - lastDirectionsFetch.current < 30000) return;

    let origin, destination;
    if (order?.status === 'OUT_FOR_DELIVERY' && riderPos) {
      origin = riderPos;
      destination = customerLivePos || destPos;
    } else if ((order?.status === 'READY' || order?.status === 'PLACED' || order?.status === 'PREPARING') && restaurantPos) {
      origin = restaurantPos;
      destination = customerLivePos || destPos;
    } else {
      return;
    }
    if (!origin || !destination) return;

    // Skip if origin hasn't moved > 50m
    if (lastOriginRef.current) {
      const dLat = Math.abs(origin.lat - lastOriginRef.current.lat) * 111000;
      const dLng = Math.abs(origin.lng - lastOriginRef.current.lng) * 111000;
      if (Math.sqrt(dLat * dLat + dLng * dLng) < 50 && now - lastDirectionsFetch.current < 30000) return;
    }

    lastDirectionsFetch.current = now;
    lastOriginRef.current = { ...origin };

    const service = new window.google.maps.DirectionsService();
    service.route(
      { origin, destination, travelMode: window.google.maps.TravelMode.DRIVING },
      (result, status) => { if (status === 'OK') setDirections(result); }
    );
  }, [isLoaded, order?.status, riderPos, customerLivePos, destPos, restaurantPos]);

  useEffect(() => {
    if (order?.status && ['READY', 'OUT_FOR_DELIVERY', 'PREPARING', 'PLACED'].includes(order.status)) {
      fetchDirections();
    }
  }, [fetchDirections, order?.status]);

  // Auto-fit bounds
  useEffect(() => {
    if (!map || !window.google) return;
    const bounds = new window.google.maps.LatLngBounds();
    [restaurantPos, destPos, riderPos, customerLivePos].forEach(p => { if (p) bounds.extend(p); });
    if (!bounds.isEmpty()) map.fitBounds(bounds);
  }, [map, restaurantPos?.lat, destPos?.lat, riderPos?.lat, customerLivePos?.lat]);

  const recenter = useCallback(() => {
    if (!map || !window.google) return;
    const bounds = new window.google.maps.LatLngBounds();
    [restaurantPos, destPos, riderPos, customerLivePos].forEach(p => { if (p) bounds.extend(p); });
    if (!bounds.isEmpty()) map.fitBounds(bounds);
  }, [map, restaurantPos, destPos, riderPos, customerLivePos]);

  if (!apiKey) {
    return (
      <div className="alert alert-warning">
        <strong>Map not available</strong> — Google Maps key not configured.
        <br />
        {restaurantPos && <span>🍴 Restaurant: {restaurantPos.lat.toFixed(5)}, {restaurantPos.lng.toFixed(5)}<br /></span>}
        {riderPos && <span>🚴 Rider: {riderPos.lat.toFixed(5)}, {riderPos.lng.toFixed(5)}<br /></span>}
        {customerLivePos && <span>👤 Customer: {customerLivePos.lat.toFixed(5)}, {customerLivePos.lng.toFixed(5)}<br /></span>}
        {destPos && <span>📍 Drop: {destPos.lat.toFixed(5)}, {destPos.lng.toFixed(5)}</span>}
      </div>
    );
  }
  if (loadError) return <div className="alert alert-error">Failed to load map.</div>;
  if (!isLoaded) return <div className="alert alert-info">Loading map…</div>;

  const leg = directions?.routes?.[0]?.legs?.[0];

  return (
    <div>
      {leg && (
        <div className="flex gap-2 mb-2" style={{ flexWrap: 'wrap' }}>
          <span className="badge badge-blue">📏 {leg.distance?.text}</span>
          <span className="badge badge-green">⏱ ETA: {leg.duration?.text}</span>
        </div>
      )}
      {riderUpdatedAgo !== null && (
        <div className={`mb-1 ${riderUpdatedAgo > 60 ? 'alert alert-warning' : 'text-muted'}`} style={{ fontSize: '0.82rem' }}>
          {riderUpdatedAgo > 60
            ? `⚠ Rider location paused (${riderUpdatedAgo}s ago)`
            : `🟢 Rider location updated ${riderUpdatedAgo}s ago`}
        </div>
      )}
      <div className="map-container">
        <GoogleMap
          mapContainerStyle={{ width: '100%', height: '350px' }}
          center={restaurantPos || DEFAULT_CENTER}
          zoom={14}
          options={MAP_OPTS}
          onLoad={setMap}
        >
          {restaurantPos && (
            <Marker position={restaurantPos} label={{ text: '🍴', fontSize: '20px' }} title="Restaurant" />
          )}
          {destPos && (
            <Marker position={destPos} label={{ text: '🏠', fontSize: '20px' }} title="Delivery location" />
          )}
          {customerLivePos && (
            <Marker position={customerLivePos} label={{ text: '👤', fontSize: '20px' }} title="Customer live location" />
          )}
          {riderPos && (
            <Marker
              position={riderPos}
              label={{ text: '🚴', fontSize: '20px' }}
              title="Delivery partner"
              onLoad={m => {
                riderMarkerRef.current = m;
                lastRiderPos.current = { ...riderPos };
              }}
            />
          )}
          {directions && (
            <DirectionsRenderer directions={directions} options={{ suppressMarkers: true, polylineOptions: { strokeColor: '#0B2A5B', strokeWeight: 4 } }} />
          )}
        </GoogleMap>
      </div>
      <button className="btn-outline btn-sm mt-1" onClick={recenter} style={{ fontSize: '0.8rem' }}>⊕ Re-center</button>
    </div>
  );
}


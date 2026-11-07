import React, { useState, useEffect, useCallback, useRef } from 'react';
import { GoogleMap, useJsApiLoader, OverlayView } from '@react-google-maps/api';
import { Navigation, ZoomIn, ZoomOut, Layers } from 'lucide-react';
import { lightMapStyle, darkMapStyle } from '../../map/mapStyles';
import { useTheme } from '../../context/ThemeContext';
import IconButton from '../ui/IconButton';

const GOOGLE_MAPS_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY || '';

const libraries = ['places', 'geometry'];

export default function CustomMap({
  center = { lat: 13.0827, lng: 80.2707 },
  zoom = 14,
  markers = [], // [{ id, lat, lng, component }]
  onMapClick,
  interactive = true,
  height = '350px',
  children,
}) {
  const { theme } = useTheme();
  const [map, setMap] = useState(null);
  const [currentZoom, setCurrentZoom] = useState(zoom);

  const { isLoaded, loadError } = useJsApiLoader({
    googleMapsApiKey: GOOGLE_MAPS_API_KEY,
    libraries,
    id: 'foodzo-map-script',
  });

  const onLoad = useCallback((m) => {
    setMap(m);
  }, []);

  const onUnmount = useCallback(() => {
    setMap(null);
  }, []);

  const handleZoomIn = () => {
    if (map) map.setZoom(map.getZoom() + 1);
    setCurrentZoom((z) => Math.min(20, z + 1));
  };

  const handleZoomOut = () => {
    if (map) map.setZoom(map.getZoom() - 1);
    setCurrentZoom((z) => Math.max(10, z - 1));
  };

  const handleRecenter = () => {
    if (map && center) {
      map.panTo(center);
    }
  };

  // Fallback map view if no Google Maps API key provided or load error
  if (!GOOGLE_MAPS_API_KEY || loadError) {
    return (
      <div
        style={{
          width: '100%',
          height,
          position: 'relative',
          backgroundColor: theme === 'dark' ? '#181920' : '#F4F5F8',
          borderRadius: 'var(--radius-lg)',
          overflow: 'hidden',
          border: '1px solid var(--border)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundImage: `radial-gradient(${theme === 'dark' ? '#272935' : '#E2E4E9'} 1.5px, transparent 1.5px)`,
          backgroundSize: '24px 24px',
        }}
        onClick={(e) => {
          if (onMapClick) {
            const rect = e.currentTarget.getBoundingClientRect();
            const x = (e.clientX - rect.left) / rect.width;
            const y = (e.clientY - rect.top) / rect.height;
            // approximate coordinate offset
            const offsetLat = (0.5 - y) * 0.05;
            const offsetLng = (x - 0.5) * 0.05;
            onMapClick({
              latLng: {
                lat: () => center.lat + offsetLat,
                lng: () => center.lng + offsetLng,
              },
            });
          }
        }}
      >
        {/* Render markers overlayed on relative canvas */}
        <div style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
          {markers.map((m) => {
            // Map lat/lng relative to center into percent coordinates
            const deltaLat = m.lat - center.lat;
            const deltaLng = m.lng - center.lng;
            const topPct = 50 - deltaLat * 1400;
            const leftPct = 50 + deltaLng * 1400;

            if (topPct < 5 || topPct > 95 || leftPct < 5 || leftPct > 95) return null;

            return (
              <div
                key={m.id}
                style={{
                  position: 'absolute',
                  top: `${topPct}%`,
                  left: `${leftPct}%`,
                  transform: 'translate(-50%, -100%)',
                  pointerEvents: 'auto',
                }}
              >
                {m.component}
              </div>
            );
          })}
        </div>

        {/* Center crosshair */}
        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            transform: 'translate(-50%, -50%)',
            pointerEvents: 'none',
          }}
        >
          <div
            style={{
              width: 14,
              height: 14,
              borderRadius: '50%',
              border: '2px solid var(--primary)',
              backgroundColor: 'rgba(255, 107, 53, 0.3)',
            }}
          />
        </div>

        {/* Floating Controls */}
        <div
          style={{
            position: 'absolute',
            bottom: '1rem',
            right: '1rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.4rem',
            zIndex: 10,
          }}
        >
          <IconButton
            icon={<Navigation size={18} />}
            variant="surface"
            onClick={(e) => {
              e.stopPropagation();
              handleRecenter();
            }}
            title="Locate Me"
            style={{ boxShadow: 'var(--shadow-md)' }}
          />
        </div>

        {children}
      </div>
    );
  }

  if (!isLoaded) {
    return (
      <div
        style={{
          width: '100%',
          height,
          backgroundColor: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--muted)',
        }}
      >
        Loading map...
      </div>
    );
  }

  return (
    <div
      style={{
        width: '100%',
        height,
        position: 'relative',
        borderRadius: 'var(--radius-lg)',
        overflow: 'hidden',
        border: '1px solid var(--border)',
      }}
    >
      <GoogleMap
        mapContainerStyle={{ width: '100%', height: '100%' }}
        center={center}
        zoom={zoom}
        onLoad={onLoad}
        onUnmount={onUnmount}
        onClick={onMapClick}
        options={{
          styles: theme === 'dark' ? darkMapStyle : lightMapStyle,
          disableDefaultUI: true,
          zoomControl: false,
          gestureHandling: interactive ? 'greedy' : 'none',
        }}
      >
        {markers.map((m) => (
          <OverlayView
            key={m.id}
            position={{ lat: m.lat, lng: m.lng }}
            mapPaneName={OverlayView.OVERLAY_MOUSE_TARGET}
          >
            <div style={{ transform: 'translate(-50%, -100%)' }}>
              {m.component}
            </div>
          </OverlayView>
        ))}

        {children}
      </GoogleMap>

      {/* Floating Map Controls */}
      <div
        style={{
          position: 'absolute',
          bottom: '1rem',
          right: '1rem',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.4rem',
          zIndex: 10,
        }}
      >
        <IconButton
          icon={<ZoomIn size={18} />}
          variant="surface"
          onClick={handleZoomIn}
          title="Zoom In"
          style={{ boxShadow: 'var(--shadow-md)' }}
        />
        <IconButton
          icon={<ZoomOut size={18} />}
          variant="surface"
          onClick={handleZoomOut}
          title="Zoom Out"
          style={{ boxShadow: 'var(--shadow-md)' }}
        />
        <IconButton
          icon={<Navigation size={18} />}
          variant="surface"
          onClick={handleRecenter}
          title="Center Location"
          style={{ boxShadow: 'var(--shadow-md)' }}
        />
      </div>
    </div>
  );
}

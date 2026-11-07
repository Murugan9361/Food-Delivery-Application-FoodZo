import React, { useState, useRef, useEffect, useCallback } from 'react';
import { GoogleMap, Marker } from '@react-google-maps/api';
import { MapPin, Navigation, Search, Check, AlertCircle } from 'lucide-react';
import { useGoogleMaps } from '../map/useGoogleMaps';
import MapPlaceholder from '../map/MapPlaceholder';
import { lightMapStyle, darkMapStyle } from '../map/mapStyles';
import { useTheme } from '../context/ThemeContext';
import Button from './ui/Button';

const DEFAULT_CENTER = { lat: 13.0827, lng: 80.2707 }; // Chennai

export default function AddressPicker({ initialAddress = '', initialPos = null, onSelect }) {
  const { isLoaded, isLoading, loadError, hasKey } = useGoogleMaps();
  const { theme } = useTheme();

  const [address, setAddress] = useState(initialAddress);
  const [query, setQuery] = useState(initialAddress);
  const [predictions, setPredictions] = useState([]);
  const [isSearching, setIsSearching] = useState(false);
  const [center, setCenter] = useState(initialPos || DEFAULT_CENTER);
  const [pinPos, setPinPos] = useState(initialPos || DEFAULT_CENTER);
  const [locating, setLocating] = useState(false);
  const [accuracyNote, setAccuracyNote] = useState('');
  const [geoError, setGeoError] = useState('');

  const sessionTokenRef = useRef(null);
  const autocompleteServiceRef = useRef(null);
  const geocoderRef = useRef(null);
  const debounceTimerRef = useRef(null);
  const mapRef = useRef(null);

  // Initialize Places & Geocoder services when Google Maps is ready
  useEffect(() => {
    if (isLoaded && window.google?.maps?.places) {
      autocompleteServiceRef.current = new window.google.maps.places.AutocompleteService();
      geocoderRef.current = new window.google.maps.Geocoder();
      sessionTokenRef.current = new window.google.maps.places.AutocompleteSessionToken();
    }
  }, [isLoaded]);

  // Debounced 300ms Places Autocomplete predictions
  const handleInputChange = (e) => {
    const val = e.target.value;
    setQuery(val);
    setAddress(val);

    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    if (!val || val.trim().length < 2 || !isLoaded || !autocompleteServiceRef.current) {
      setPredictions([]);
      setIsSearching(false);
      return;
    }

    setIsSearching(true);
    debounceTimerRef.current = setTimeout(() => {
      try {
        if (!sessionTokenRef.current && window.google?.maps?.places) {
          sessionTokenRef.current = new window.google.maps.places.AutocompleteSessionToken();
        }

        autocompleteServiceRef.current.getPlacePredictions(
          {
            input: val,
            sessionToken: sessionTokenRef.current,
            componentRestrictions: { country: 'in' },
          },
          (results, status) => {
            setIsSearching(false);
            if (status === window.google.maps.places.PlacesServiceStatus.OK && results) {
              setPredictions(results);
            } else {
              setPredictions([]);
            }
          }
        );
      } catch (err) {
        setIsSearching(false);
        setPredictions([]);
      }
    }, 300);
  };

  // Select place from autocomplete dropdown
  const handleSelectPrediction = (item) => {
    setQuery(item.description);
    setAddress(item.description);
    setPredictions([]);

    if (!geocoderRef.current) return;

    geocoderRef.current.geocode({ placeId: item.place_id }, (results, status) => {
      if (status === 'OK' && results[0]?.geometry) {
        const loc = results[0].geometry.location;
        const pos = { lat: loc.lat(), lng: loc.lng() };
        setCenter(pos);
        setPinPos(pos);
        if (mapRef.current) mapRef.current.panTo(pos);

        const formatted = results[0].formatted_address || item.description;
        setAddress(formatted);
        setQuery(formatted);
        if (onSelect) onSelect({ address: formatted, lat: pos.lat, lng: pos.lng });

        // Refresh session token for subsequent searches
        if (window.google?.maps?.places) {
          sessionTokenRef.current = new window.google.maps.places.AutocompleteSessionToken();
        }
      }
    });
  };

  // Reverse Geocoding Helper
  const reverseGeocode = useCallback((pos) => {
    if (!geocoderRef.current && window.google?.maps) {
      geocoderRef.current = new window.google.maps.Geocoder();
    }
    if (!geocoderRef.current) return;

    geocoderRef.current.geocode({ location: pos }, (results, status) => {
      if (status === 'OK' && results && results[0]) {
        const formatted = results[0].formatted_address;
        setAddress(formatted);
        setQuery(formatted);
        if (onSelect) onSelect({ address: formatted, lat: pos.lat, lng: pos.lng });
      }
    });
  }, [onSelect]);

  // Handle Drag Pin End
  const handleMarkerDragEnd = useCallback((e) => {
    if (!e.latLng) return;
    const newPos = { lat: e.latLng.lat(), lng: e.latLng.lng() };
    setPinPos(newPos);
    reverseGeocode(newPos);
  }, [reverseGeocode]);

  // Handle Map Click
  const handleMapClick = useCallback((e) => {
    if (!e.latLng) return;
    const newPos = { lat: e.latLng.lat(), lng: e.latLng.lng() };
    setPinPos(newPos);
    reverseGeocode(newPos);
  }, [reverseGeocode]);

  // Use My Current Location
  const handleUseCurrentLocation = useCallback(() => {
    if (!navigator.geolocation) {
      setGeoError('Geolocation is not supported by your browser.');
      return;
    }
    setLocating(true);
    setGeoError('');
    setAccuracyNote('Acquiring GPS coordinates…');

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        const p = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        setCenter(p);
        setPinPos(p);
        if (mapRef.current) mapRef.current.panTo(p);
        setAccuracyNote(`GPS Accuracy: ~${Math.round(pos.coords.accuracy)}m`);
        reverseGeocode(p);
      },
      (err) => {
        setLocating(false);
        setAccuracyNote('');
        if (err.code === 1) {
          setGeoError('Location permission denied. Please allow location access in your browser or search manually.');
        } else {
          setGeoError('Unable to detect location: ' + err.message);
        }
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 }
    );
  }, [reverseGeocode]);

  // If no API key configured or script failed, render friendly manual fallback
  if (!hasKey || loadError) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <MapPlaceholder
          height="180px"
          error={loadError}
          title="Interactive Map Offline"
          subtitle="You can still enter your delivery address manually below."
        />

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
          <label style={{ fontSize: '0.85rem', fontWeight: 600 }}>Delivery Address</label>
          <div style={{ position: 'relative' }}>
            <MapPin size={18} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--primary)' }} />
            <input
              type="text"
              value={address}
              onChange={(e) => {
                setAddress(e.target.value);
                if (onSelect) onSelect({ address: e.target.value, lat: DEFAULT_CENTER.lat, lng: DEFAULT_CENTER.lng });
              }}
              placeholder="e.g. Flat 4B, Emerald Heights, Anna Nagar, Chennai"
              style={{
                width: '100%',
                padding: '0.65rem 0.85rem 0.65rem 2.4rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
                backgroundColor: 'var(--surface)',
                color: 'var(--ink)',
                fontSize: '0.9rem',
              }}
            />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      {/* Places Search Input with 300ms Debounce and Session Token */}
      <div style={{ position: 'relative' }}>
        <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
          <Search size={18} style={{ position: 'absolute', left: 12, color: 'var(--muted)', pointerEvents: 'none' }} />
          <input
            type="text"
            value={query}
            onChange={handleInputChange}
            placeholder="Search street, building, or area in Chennai..."
            style={{
              width: '100%',
              padding: '0.7rem 0.85rem 0.7rem 2.4rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--surface)',
              color: 'var(--ink)',
              fontSize: '0.9rem',
              outline: 'none',
              boxShadow: 'var(--shadow-sm)',
            }}
          />
          {isSearching && (
            <div
              style={{
                position: 'absolute',
                right: 12,
                width: 16,
                height: 16,
                border: '2px solid var(--border)',
                borderTopColor: 'var(--primary)',
                borderRadius: '50%',
                animation: 'spin 0.6s linear infinite',
              }}
            />
          )}
        </div>

        {/* Prediction Dropdown */}
        {predictions.length > 0 && (
          <div
            style={{
              position: 'absolute',
              top: '100%',
              left: 0,
              right: 0,
              backgroundColor: 'var(--surface)',
              borderRadius: 'var(--radius-md)',
              boxShadow: 'var(--shadow-xl)',
              border: '1px solid var(--border)',
              zIndex: 100,
              marginTop: 4,
              maxHeight: 220,
              overflowY: 'auto',
            }}
          >
            {predictions.map((p) => (
              <div
                key={p.place_id}
                onClick={() => handleSelectPrediction(p)}
                style={{
                  padding: '0.65rem 0.9rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.6rem',
                  cursor: 'pointer',
                  borderBottom: '1px solid var(--border)',
                  fontSize: '0.85rem',
                }}
                onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = 'var(--bg)')}
                onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'transparent')}
              >
                <MapPin size={16} style={{ color: 'var(--primary)', flexShrink: 0 }} />
                <div>
                  <div style={{ fontWeight: 600, color: 'var(--ink)' }}>
                    {p.structured_formatting?.main_text || p.description}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                    {p.structured_formatting?.secondary_text || ''}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Geolocation Button and Accuracy Feedback */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleUseCurrentLocation}
          loading={locating}
          icon={<Navigation size={14} />}
        >
          Use my current location
        </Button>

        {accuracyNote && (
          <span style={{ fontSize: '0.78rem', color: 'var(--success)', fontWeight: 600 }}>
            {accuracyNote}
          </span>
        )}
      </div>

      {geoError && (
        <div style={{ fontSize: '0.8rem', color: 'var(--danger)', display: 'flex', alignItems: 'center', gap: 4 }}>
          <AlertCircle size={14} />
          {geoError}
        </div>
      )}

      {/* Interactive Map with Draggable Pin */}
      {isLoading ? (
        <MapPlaceholder height="240px" isLoading={true} />
      ) : isLoaded ? (
        <div
          style={{
            height: 240,
            borderRadius: 'var(--radius-lg)',
            overflow: 'hidden',
            border: '1px solid var(--border)',
            position: 'relative',
          }}
        >
          <GoogleMap
            mapContainerStyle={{ width: '100%', height: '100%' }}
            center={center}
            zoom={15}
            onLoad={(map) => { mapRef.current = map; }}
            onClick={handleMapClick}
            options={{
              styles: theme === 'dark' ? darkMapStyle : lightMapStyle,
              disableDefaultUI: true,
              zoomControl: true,
              gestureHandling: 'greedy',
            }}
          >
            <Marker
              position={pinPos}
              draggable={true}
              onDragEnd={handleMarkerDragEnd}
              title="Drag me to pin your exact location"
              animation={window.google?.maps?.Animation?.DROP}
            />
          </GoogleMap>

          <div
            style={{
              position: 'absolute',
              bottom: 8,
              left: 12,
              backgroundColor: 'rgba(0,0,0,0.7)',
              color: '#fff',
              fontSize: '0.72rem',
              padding: '2px 8px',
              borderRadius: 4,
              pointerEvents: 'none',
            }}
          >
            📍 Drag marker or click map to refine location
          </div>
        </div>
      ) : null}

      {/* Selected Address Display */}
      {address && (
        <div
          style={{
            padding: '0.65rem 0.85rem',
            backgroundColor: 'var(--bg)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border)',
            fontSize: '0.82rem',
            color: 'var(--ink)',
            display: 'flex',
            alignItems: 'center',
            gap: 6,
          }}
        >
          <Check size={16} style={{ color: 'var(--success)', flexShrink: 0 }} />
          <span style={{ fontWeight: 600 }}>Selected:</span> {address}
        </div>
      )}
    </div>
  );
}

import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useJsApiLoader, Autocomplete, GoogleMap, Marker } from '@react-google-maps/api';

const LIBRARIES = ['places'];
const MAP_OPTS = { disableDefaultUI: true, zoomControl: true };
const DEFAULT_CENTER = { lat: 13.0418, lng: 80.2341 };

export default function AddressPicker({ onSelect }) {
  const apiKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY;
  const { isLoaded, loadError } = useJsApiLoader({
    googleMapsApiKey: apiKey || '',
    libraries: LIBRARIES,
  });

  const [address, setAddress] = useState('');
  const [center, setCenter] = useState(DEFAULT_CENTER);
  const [pinPos, setPinPos] = useState(DEFAULT_CENTER);
  const [accuracyNote, setAccuracyNote] = useState('');
  const autocompleteRef = useRef(null);
  const sessionTokenRef = useRef(null);

  useEffect(() => {
    if (isLoaded && window.google) {
      sessionTokenRef.current = new window.google.maps.places.AutocompleteSessionToken();
    }
  }, [isLoaded]);

  const onPlaceChanged = useCallback(() => {
    const place = autocompleteRef.current?.getPlace();
    if (!place?.geometry) return;
    const loc = place.geometry.location;
    const pos = { lat: loc.lat(), lng: loc.lng() };
    setCenter(pos);
    setPinPos(pos);
    const addr = place.formatted_address || address;
    setAddress(addr);
    onSelect({ address: addr, lat: pos.lat, lng: pos.lng });
    if (window.google) {
      sessionTokenRef.current = new window.google.maps.places.AutocompleteSessionToken();
    }
  }, [address, onSelect]);

  const handleMapClick = useCallback((e) => {
    const pos = { lat: e.latLng.lat(), lng: e.latLng.lng() };
    setPinPos(pos);
    if (!window.google) return;
    const geocoder = new window.google.maps.Geocoder();
    geocoder.geocode({ location: pos }, (results, status) => {
      if (status === 'OK' && results[0]) {
        const addr = results[0].formatted_address;
        setAddress(addr);
        onSelect({ address: addr, lat: pos.lat, lng: pos.lng });
      }
    });
  }, [onSelect]);

  const useCurrentLocation = useCallback(() => {
    if (!navigator.geolocation) {
      setAccuracyNote('Geolocation not supported.');
      return;
    }
    setAccuracyNote('Getting location…');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const p = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        setCenter(p);
        setPinPos(p);
        setAccuracyNote(`Accuracy: ~${Math.round(pos.coords.accuracy)}m`);
        if (!window.google) return;
        const geocoder = new window.google.maps.Geocoder();
        geocoder.geocode({ location: p }, (results, status) => {
          if (status === 'OK' && results[0]) {
            const addr = results[0].formatted_address;
            setAddress(addr);
            onSelect({ address: addr, lat: p.lat, lng: p.lng });
          }
        });
      },
      (err) => setAccuracyNote('Could not get location: ' + err.message),
      { enableHighAccuracy: true, timeout: 15000 }
    );
  }, [onSelect]);

  if (!apiKey) {
    return (
      <div>
        <div className="alert alert-warning mb-2">
          Google Maps key not configured. Enter address manually below.
        </div>
        <div className="form-group">
          <label className="form-label">Delivery address</label>
          <input
            value={address}
            onChange={e => {
              setAddress(e.target.value);
              onSelect({ address: e.target.value, lat: DEFAULT_CENTER.lat, lng: DEFAULT_CENTER.lng });
            }}
            placeholder="Enter your full delivery address"
          />
        </div>
      </div>
    );
  }

  if (loadError) return <div className="alert alert-error">Failed to load Google Maps.</div>;
  if (!isLoaded) return <div className="alert alert-info">Loading map…</div>;

  return (
    <div>
      <div className="form-group">
        <label className="form-label">Search address</label>
        <Autocomplete
          onLoad={ref => (autocompleteRef.current = ref)}
          onPlaceChanged={onPlaceChanged}
        >
          <input
            value={address}
            onChange={e => setAddress(e.target.value)}
            placeholder="Search for your delivery address"
          />
        </Autocomplete>
      </div>
      <button type="button" className="btn-outline btn-sm mb-2" onClick={useCurrentLocation}>
        📍 Use my current location
      </button>
      {accuracyNote && <div className="text-muted mb-1" style={{ fontSize: '0.8rem' }}>{accuracyNote}</div>}
      <div className="map-container">
        <GoogleMap
          mapContainerStyle={{ width: '100%', height: '250px' }}
          center={center}
          zoom={15}
          options={MAP_OPTS}
          onClick={handleMapClick}
        >
          <Marker
            position={pinPos}
            draggable
            onDragEnd={e => handleMapClick({ latLng: e.latLng })}
          />
        </GoogleMap>
      </div>
      <div className="text-muted mt-1" style={{ fontSize: '0.78rem' }}>Click the map or drag the pin to adjust your location</div>
    </div>
  );
}


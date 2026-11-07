import { useState, useEffect, useRef } from 'react';

function getErrorMessage(err) {
  if (!err) return null;
  switch (err.code) {
    case 1: return 'Location permission denied. Please allow location access in your browser settings.';
    case 2: return 'Position unavailable. Check if GPS/location services are enabled.';
    case 3: return 'Location request timed out. Please try again.';
    default: return err.message || 'Unknown location error.';
  }
}

export default function useLiveLocation() {
  const [state, setState] = useState({ position: null, accuracy: null, error: null });
  const watchRef = useRef(null);

  useEffect(() => {
    if (!navigator.geolocation) {
      let msg = 'Geolocation is not supported by this browser.';
      if (!window.isSecureContext) {
        msg += ' Note: GPS requires HTTPS or localhost.';
      }
      setState(s => ({ ...s, error: msg }));
      return;
    }

    watchRef.current = navigator.geolocation.watchPosition(
      (pos) => {
        setState({
          position: { lat: pos.coords.latitude, lng: pos.coords.longitude },
          accuracy: pos.coords.accuracy,
          error: null,
        });
      },
      (err) => {
        setState(s => ({ ...s, error: getErrorMessage(err) }));
      },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 }
    );

    return () => {
      if (watchRef.current != null) {
        navigator.geolocation.clearWatch(watchRef.current);
      }
    };
  }, []);

  return state;
}


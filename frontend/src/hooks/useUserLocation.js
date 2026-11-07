import { useState, useEffect, useCallback } from 'react';

const CACHE_KEY = 'foodzo_user_location';
const CACHE_TTL_MS = 10 * 60 * 1000; // 10 minutes

export function useUserLocation() {
  const [location, setLocation] = useState(() => {
    try {
      const cached = localStorage.getItem(CACHE_KEY);
      if (cached) {
        const parsed = JSON.parse(cached);
        if (Date.now() - parsed.timestamp < CACHE_TTL_MS) {
          return parsed.coords;
        }
      }
    } catch {}
    // Default Chennai fallback
    return { lat: 13.0827, lng: 80.2707, isDefault: true };
  });

  const [permissionState, setPermissionState] = useState('prompt'); // 'prompt' | 'granted' | 'denied' | 'unsupported'
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!navigator.geolocation) {
      setPermissionState('unsupported');
      return;
    }

    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions.query({ name: 'geolocation' }).then((status) => {
        setPermissionState(status.state);
        status.onchange = () => setPermissionState(status.state);
      }).catch(() => {
        setPermissionState('prompt');
      });
    }
  }, []);

  const requestLocation = useCallback(async () => {
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by your browser.');
      setPermissionState('unsupported');
      return null;
    }

    setLoading(true);
    setError(null);

    return new Promise((resolve) => {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          const coords = {
            lat: position.coords.latitude,
            lng: position.coords.longitude,
            accuracy: position.coords.accuracy,
            isDefault: false,
          };
          setLocation(coords);
          setPermissionState('granted');
          setLoading(false);

          try {
            localStorage.setItem(
              CACHE_KEY,
              JSON.stringify({ coords, timestamp: Date.now() })
            );
          } catch {}

          resolve(coords);
        },
        (err) => {
          setLoading(false);
          let msg = 'Failed to retrieve your location.';
          if (err.code === 1) {
            setPermissionState('denied');
            msg = 'Location access was denied. Please allow location permissions in your browser.';
          } else if (err.code === 2) {
            msg = 'Location position is currently unavailable.';
          } else if (err.code === 3) {
            msg = 'Location request timed out.';
          }
          setError(msg);
          resolve(null);
        },
        { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
      );
    });
  }, []);

  const setManualLocation = useCallback((coords, label) => {
    const loc = { ...coords, label, isDefault: false };
    setLocation(loc);
    try {
      localStorage.setItem(
        CACHE_KEY,
        JSON.stringify({ coords: loc, timestamp: Date.now() })
      );
    } catch {}
  }, []);

  return {
    location,
    permissionState,
    loading,
    error,
    requestLocation,
    setManualLocation,
  };
}

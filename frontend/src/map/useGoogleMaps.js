import { useState, useEffect } from 'react';
import { useJsApiLoader } from '@react-google-maps/api';

// Strict requirement: define libraries array as a constant OUTSIDE any component
export const GOOGLE_MAPS_LIBRARIES = ['places', 'geometry', 'marker'];

export const GOOGLE_MAPS_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY || '';

// Parse error codes to actionable friendly instructions
export function getFriendlyMapErrorMessage(codeOrMessage) {
  if (!codeOrMessage) return null;
  const msg = String(codeOrMessage);

  if (msg.includes('RefererNotAllowedMapError') || msg.includes('ReferrerNotAllowed')) {
    return {
      title: 'HTTP Referrer Restriction Error (RefererNotAllowedMapError)',
      description: 'Your Google Maps API key restricts authorized HTTP referrers. The current browser origin (e.g. http://localhost:5173/*) is not allowed.',
      action: 'In Google Cloud Console > APIs & Services > Credentials, edit the key and add http://localhost:5173/* to "Website restrictions".',
    };
  }

  if (msg.includes('ApiNotActivatedMapError') || msg.includes('ApiNotActivated')) {
    return {
      title: 'Maps API Not Activated (ApiNotActivatedMapError)',
      description: 'The Maps JavaScript API is not enabled on your Google Cloud project.',
      action: 'In Google Cloud Console > APIs & Services > Library, search for "Maps JavaScript API" and click "Enable".',
    };
  }

  if (msg.includes('BillingNotEnabledMapError') || msg.includes('BillingNotEnabled')) {
    return {
      title: 'Billing Not Enabled (BillingNotEnabledMapError)',
      description: 'Google Maps requires an active billing account linked to your Google Cloud project.',
      action: 'In Google Cloud Console > Billing, link a valid billing account to this project.',
    };
  }

  if (msg.includes('InvalidKeyMapError') || msg.includes('InvalidKey')) {
    return {
      title: 'Invalid API Key (InvalidKeyMapError)',
      description: 'The API key provided in frontend/.env is not recognized by Google.',
      action: 'Verify that VITE_GOOGLE_MAPS_API_KEY in frontend/.env matches your key in Google Cloud Console.',
    };
  }

  return {
    title: 'Google Maps Authentication Failed',
    description: 'Google Maps was unable to authenticate this request. Likely cause: wrong key, disabled billing, API not activated, or HTTP referrer restriction mismatch.',
    action: 'Verify your API key settings and enabled APIs in Google Cloud Console.',
  };
}

// Global hook into window.gm_authFailure
let authFailureListeners = new Set();
if (typeof window !== 'undefined') {
  const previousAuthFailure = window.gm_authFailure;
  window.gm_authFailure = () => {
    if (typeof previousAuthFailure === 'function') {
      try { previousAuthFailure(); } catch {}
    }
    const errorDetails = getFriendlyMapErrorMessage('gm_authFailure');
    authFailureListeners.forEach((listener) => {
      try { listener(errorDetails); } catch {}
    });
  };
}

/**
 * Single Map Loader Hook
 * Loads Maps JavaScript API ONCE using @react-google-maps/api (useJsApiLoader).
 */
export function useGoogleMaps() {
  const [authError, setAuthError] = useState(null);

  const { isLoaded, loadError } = useJsApiLoader({
    id: 'foodzo-google-maps-script',
    googleMapsApiKey: GOOGLE_MAPS_API_KEY,
    libraries: GOOGLE_MAPS_LIBRARIES,
  });

  useEffect(() => {
    const handleAuthFail = (details) => {
      setAuthError(details);
    };
    authFailureListeners.add(handleAuthFail);
    return () => {
      authFailureListeners.delete(handleAuthFail);
    };
  }, []);

  const hasKey = Boolean(GOOGLE_MAPS_API_KEY && GOOGLE_MAPS_API_KEY.trim().length > 0);

  let mappedError = null;
  if (!hasKey) {
    mappedError = {
      title: 'Google Maps API Key Missing',
      description: 'VITE_GOOGLE_MAPS_API_KEY is not configured in frontend/.env.',
      action: 'Add your Google Maps API key to frontend/.env (e.g. VITE_GOOGLE_MAPS_API_KEY=your_key) and restart the dev server.',
      isMissingKey: true,
    };
  } else if (authError) {
    mappedError = authError;
  } else if (loadError) {
    mappedError = getFriendlyMapErrorMessage(loadError.message || 'LoadFailure');
  }

  return {
    isLoaded: Boolean(isLoaded && hasKey && !authError && !loadError),
    isLoading: hasKey && !isLoaded && !loadError && !authError,
    loadError: mappedError,
    hasKey,
    apiKey: GOOGLE_MAPS_API_KEY,
    libraries: GOOGLE_MAPS_LIBRARIES,
  };
}
export default useGoogleMaps;

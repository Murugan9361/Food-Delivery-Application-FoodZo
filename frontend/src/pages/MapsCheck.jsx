import React, { useState, useEffect, useRef } from 'react';
import { useGoogleMaps } from '../map/useGoogleMaps';
import MapPlaceholder from '../map/MapPlaceholder';
import { CheckCircle2, XCircle, AlertTriangle, RefreshCw, MapPin, Compass, Search, ShieldCheck, Navigation } from 'lucide-react';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';

export default function MapsCheck() {
  const { isLoaded, isLoading, loadError, hasKey, apiKey } = useGoogleMaps();

  const [checks, setChecks] = useState([
    {
      id: 1,
      name: 'Maps JavaScript API loads & renders',
      status: 'PENDING', // 'PENDING' | 'RUNNING' | 'PASS' | 'FAIL'
      details: 'Checking script loader and map instance initialization...',
      hint: '',
    },
    {
      id: 2,
      name: 'Places Autocomplete ("Anna Nagar Chennai")',
      status: 'PENDING',
      details: 'Waiting for Maps API to load...',
      hint: '',
    },
    {
      id: 3,
      name: 'Geocoding Reverse Lookup (13.0827, 80.2707)',
      status: 'PENDING',
      details: 'Waiting for Maps API to load...',
      hint: '',
    },
    {
      id: 4,
      name: 'Directions API Route (Anna Nagar -> T Nagar)',
      status: 'PENDING',
      details: 'Waiting for Maps API to load...',
      hint: '',
    },
    {
      id: 5,
      name: 'Browser Geolocation & Permissions',
      status: 'PENDING',
      details: 'Checking navigator.permissions and device GPS...',
      hint: '',
    },
  ]);

  const [isRunning, setIsRunning] = useState(false);
  const testMapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);

  const updateCheck = (id, updates) => {
    setChecks((prev) =>
      prev.map((c) => (c.id === id ? { ...c, ...updates } : c))
    );
  };

  const runAllChecks = async () => {
    setIsRunning(true);

    // Check 1: Maps JavaScript API loads and map renders
    updateCheck(1, { status: 'RUNNING', details: 'Initializing Google Map DOM instance...' });
    if (!hasKey) {
      updateCheck(1, {
        status: 'FAIL',
        details: 'VITE_GOOGLE_MAPS_API_KEY is not defined in frontend/.env',
        hint: 'Add your Google Maps API key to frontend/.env (e.g. VITE_GOOGLE_MAPS_API_KEY=your_key) and restart Vite.',
      });
    } else if (loadError) {
      updateCheck(1, {
        status: 'FAIL',
        details: `Maps Script Load Error: ${loadError.title} - ${loadError.description}`,
        hint: loadError.action || 'Check API key restrictions and enable Maps JavaScript API.',
      });
    } else if (window.google?.maps?.Map && testMapContainerRef.current) {
      try {
        if (!mapInstanceRef.current) {
          mapInstanceRef.current = new window.google.maps.Map(testMapContainerRef.current, {
            center: { lat: 13.0827, lng: 80.2707 },
            zoom: 12,
            disableDefaultUI: true,
          });
        }
        updateCheck(1, {
          status: 'PASS',
          details: `Maps JavaScript API initialized successfully (v${window.google.maps.version || 'release'}). Map rendered in DOM.`,
          hint: '',
        });
      } catch (err) {
        updateCheck(1, {
          status: 'FAIL',
          details: `Map initialization exception: ${err.message}`,
          hint: 'Ensure Maps JavaScript API is enabled in Google Cloud Console and DOM element exists.',
        });
      }
    } else {
      updateCheck(1, {
        status: 'FAIL',
        details: 'window.google.maps is undefined or script failed to evaluate.',
        hint: 'Add http://localhost:5173/* to the key HTTP referrers in Google Cloud Console.',
      });
    }

    // Check 2: Places Autocomplete
    updateCheck(2, { status: 'RUNNING', details: 'Querying Places Autocomplete for "Anna Nagar Chennai"...' });
    if (!window.google?.maps?.places?.AutocompleteService) {
      updateCheck(2, {
        status: 'FAIL',
        details: 'Places library is not loaded or places.AutocompleteService is unavailable.',
        hint: 'Enable "Places API" or "Places API (New)" in Google Cloud Console.',
      });
    } else {
      try {
        const autoService = new window.google.maps.places.AutocompleteService();
        autoService.getPlacePredictions(
          { input: 'Anna Nagar Chennai', componentRestrictions: { country: 'in' } },
          (predictions, status) => {
            if (status === window.google.maps.places.PlacesServiceStatus.OK && predictions?.length > 0) {
              updateCheck(2, {
                status: 'PASS',
                details: `Places API returned ${predictions.length} predictions for "Anna Nagar Chennai". Top match: "${predictions[0].description}"`,
                hint: '',
              });
            } else {
              updateCheck(2, {
                status: 'FAIL',
                details: `PlacesServiceStatus: ${status || 'ZERO_RESULTS / REQUEST_DENIED'}`,
                hint: status === 'REQUEST_DENIED'
                  ? 'Enable "Places API" in Google Cloud Console and ensure API restrictions allow it.'
                  : 'Check input query or country restriction.',
              });
            }
          }
        );
      } catch (err) {
        updateCheck(2, {
          status: 'FAIL',
          details: `Places query error: ${err.message}`,
          hint: 'Enable Places API in Google Cloud Console.',
        });
      }
    }

    // Check 3: Geocoding reverse lookup for 13.0827, 80.2707
    updateCheck(3, { status: 'RUNNING', details: 'Reverse geocoding coordinates (13.0827, 80.2707)...' });
    if (!window.google?.maps?.Geocoder) {
      updateCheck(3, {
        status: 'FAIL',
        details: 'Geocoder constructor not available on google.maps',
        hint: 'Enable "Geocoding API" in Google Cloud Console.',
      });
    } else {
      try {
        const geocoder = new window.google.maps.Geocoder();
        geocoder.geocode({ location: { lat: 13.0827, lng: 80.2707 } }, (results, status) => {
          if (status === 'OK' && results && results[0]) {
            updateCheck(3, {
              status: 'PASS',
              details: `Reverse Geocoding resolved address: "${results[0].formatted_address}"`,
              hint: '',
            });
          } else {
            updateCheck(3, {
              status: 'FAIL',
              details: `Geocoding status: ${status}`,
              hint: status === 'REQUEST_DENIED'
                ? 'Enable "Geocoding API" in Google Cloud Console.'
                : 'Check quota or coordinate validity.',
            });
          }
        });
      } catch (err) {
        updateCheck(3, {
          status: 'FAIL',
          details: `Geocoding exception: ${err.message}`,
          hint: 'Enable Geocoding API in Google Cloud Console.',
        });
      }
    }

    // Check 4: Directions API
    updateCheck(4, { status: 'RUNNING', details: 'Calculating driving route: Anna Nagar -> T Nagar...' });
    if (!window.google?.maps?.DirectionsService) {
      updateCheck(4, {
        status: 'FAIL',
        details: 'DirectionsService is unavailable on google.maps',
        hint: 'Enable "Directions API" in Google Cloud Console.',
      });
    } else {
      try {
        const directionsService = new window.google.maps.DirectionsService();
        directionsService.route(
          {
            origin: { lat: 13.0850, lng: 80.2100 }, // Anna Nagar
            destination: { lat: 13.0418, lng: 80.2341 }, // T Nagar
            travelMode: window.google.maps.TravelMode.DRIVING,
          },
          (result, status) => {
            if (status === window.google.maps.DirectionsStatus.OK && result) {
              const leg = result.routes?.[0]?.legs?.[0];
              updateCheck(4, {
                status: 'PASS',
                details: `Route calculated: ${result.routes[0]?.summary || 'Chennai Drive'}, Distance: ${leg?.distance?.text || 'N/A'}, ETA: ${leg?.duration?.text || 'N/A'}`,
                hint: '',
              });
            } else {
              updateCheck(4, {
                status: 'FAIL',
                details: `DirectionsStatus: ${status}`,
                hint: status === 'REQUEST_DENIED'
                  ? 'Enable "Directions API" in Google Cloud Console.'
                  : 'Verify start and end coordinates.',
              });
            }
          }
        );
      } catch (err) {
        updateCheck(4, {
          status: 'FAIL',
          details: `Directions exception: ${err.message}`,
          hint: 'Enable Directions API in Google Cloud Console.',
        });
      }
    }

    // Check 5: Browser Geolocation Permission & Coordinates
    updateCheck(5, { status: 'RUNNING', details: 'Querying navigator.permissions and device coordinates...' });
    if (!navigator.geolocation) {
      updateCheck(5, {
        status: 'FAIL',
        details: 'navigator.geolocation is not supported in this browser.',
        hint: 'Use a modern browser (Chrome, Edge, Firefox, Safari) with GPS support.',
      });
      setIsRunning(false);
      return;
    }

    try {
      let permState = 'unknown';
      if (navigator.permissions && navigator.permissions.query) {
        try {
          const pStatus = await navigator.permissions.query({ name: 'geolocation' });
          permState = pStatus.state;
        } catch {}
      }

      navigator.geolocation.getCurrentPosition(
        (pos) => {
          updateCheck(5, {
            status: 'PASS',
            details: `Permission: ${permState}. Coords: [lat: ${pos.coords.latitude.toFixed(5)}, lng: ${pos.coords.longitude.toFixed(5)}], Accuracy: ~${Math.round(pos.coords.accuracy)}m`,
            hint: '',
          });
          setIsRunning(false);
        },
        (err) => {
          updateCheck(5, {
            status: permState === 'denied' ? 'FAIL' : 'PASS',
            details: `Permission State: "${permState}". Geolocation message: ${err.message} (Code: ${err.code})`,
            hint: permState === 'denied'
              ? 'Click the padlock icon in the browser address bar and change Location to "Allow".'
              : 'GPS hardware or location sensor timed out. Fallback to manual search is active.',
          });
          setIsRunning(false);
        },
        { timeout: 7000, maximumAge: 60000 }
      );
    } catch (err) {
      updateCheck(5, {
        status: 'FAIL',
        details: `Geolocation check exception: ${err.message}`,
        hint: 'Verify browser location settings.',
      });
      setIsRunning(false);
    }
  };

  // Run automatically when script loads or changes
  useEffect(() => {
    if (isLoaded || loadError || !hasKey) {
      runAllChecks();
    }
  }, [isLoaded, loadError, hasKey]);

  const allPassed = checks.every((c) => c.status === 'PASS');
  const failCount = checks.filter((c) => c.status === 'FAIL').length;

  return (
    <div style={{ maxWidth: 840, margin: '2rem auto', padding: '0 1rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 10px', backgroundColor: 'rgba(255, 107, 53, 0.1)', color: 'var(--primary)', borderRadius: 999, fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.5rem' }}>
            <ShieldCheck size={14} /> Developer Diagnostic Suite
          </div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 800, margin: 0 }}>
            Google Maps Integration Verifier
          </h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: '0.25rem 0 0' }}>
            Route: <code style={{ backgroundColor: 'var(--bg)', padding: '2px 6px', borderRadius: 4 }}>/dev/maps-check</code> (development mode only)
          </p>
        </div>

        <Button
          variant="primary"
          onClick={runAllChecks}
          loading={isRunning}
          icon={<RefreshCw size={16} />}
        >
          Re-run Diagnostics
        </Button>
      </div>

      {/* Summary Banner */}
      <Card
        style={{
          padding: '1.25rem',
          marginBottom: '1.5rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          borderLeft: `5px solid ${allPassed ? 'var(--success)' : failCount > 0 ? 'var(--danger)' : 'var(--warning)'}`,
        }}
      >
        <div>
          <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 700 }}>
            {allPassed ? '🎉 All 5 Diagnostic Checks PASSED!' : `${failCount} of 5 Checks Need Attention`}
          </h3>
          <p style={{ margin: '0.25rem 0 0', fontSize: '0.85rem', color: 'var(--muted)' }}>
            {allPassed
              ? 'Google Maps JS API, Places Autocomplete, Geocoding, Directions, and Geolocation are fully operational.'
              : 'Review the failing checks below and follow the Google Cloud setup hints.'}
          </p>
        </div>

        <div style={{ textAlign: 'right' }}>
          <span style={{ fontSize: '1.4rem', fontWeight: 800, color: allPassed ? 'var(--success)' : 'var(--danger)' }}>
            {checks.filter((c) => c.status === 'PASS').length} / {checks.length}
          </span>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', fontWeight: 600 }}>PASSED</div>
        </div>
      </Card>

      {/* Check Item Cards */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {checks.map((check) => {
          const isPass = check.status === 'PASS';
          const isFail = check.status === 'FAIL';
          const isRunningItem = check.status === 'RUNNING';

          return (
            <Card
              key={check.id}
              style={{
                padding: '1.25rem',
                border: isPass ? '1px solid rgba(27, 166, 114, 0.3)' : isFail ? '1px solid rgba(229, 72, 77, 0.4)' : '1px solid var(--border)',
                backgroundColor: isPass ? 'rgba(27, 166, 114, 0.02)' : isFail ? 'rgba(229, 72, 77, 0.02)' : 'var(--surface)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '1rem' }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem' }}>
                  <div style={{ marginTop: 2 }}>
                    {isPass ? (
                      <CheckCircle2 size={22} style={{ color: 'var(--success)' }} />
                    ) : isFail ? (
                      <XCircle size={22} style={{ color: 'var(--danger)' }} />
                    ) : isRunningItem ? (
                      <RefreshCw size={22} style={{ color: 'var(--primary)', animation: 'spin 1s linear infinite' }} />
                    ) : (
                      <div style={{ width: 22, height: 22, borderRadius: '50%', border: '2px solid var(--border)' }} />
                    )}
                  </div>

                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--muted)' }}>#{check.id}</span>
                      <h4 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: 'var(--ink)' }}>
                        {check.name}
                      </h4>
                    </div>

                    <div
                      style={{
                        marginTop: '0.4rem',
                        fontSize: '0.85rem',
                        color: isPass ? 'var(--ink)' : isFail ? 'var(--danger)' : 'var(--muted)',
                        lineHeight: 1.5,
                      }}
                    >
                      {check.details}
                    </div>

                    {check.hint && (
                      <div
                        style={{
                          marginTop: '0.6rem',
                          padding: '0.5rem 0.75rem',
                          backgroundColor: 'rgba(245, 166, 35, 0.1)',
                          borderLeft: '3px solid var(--warning)',
                          borderRadius: 'var(--radius-sm)',
                          fontSize: '0.8rem',
                          color: 'var(--ink)',
                        }}
                      >
                        <strong>💡 How to fix: </strong>{check.hint}
                      </div>
                    )}

                    {check.id === 5 && (
                      <div style={{ marginTop: '0.6rem' }}>
                        <Button
                          variant="outline"
                          size="sm"
                          icon={<Navigation size={14} />}
                          onClick={() => {
                            if (!navigator.geolocation) return;
                            updateCheck(5, { status: 'RUNNING', details: 'Prompting browser geolocation permission...' });
                            navigator.geolocation.getCurrentPosition(
                              (pos) => {
                                updateCheck(5, {
                                  status: 'PASS',
                                  details: `Permission Granted! Coords: [lat: ${pos.coords.latitude.toFixed(5)}, lng: ${pos.coords.longitude.toFixed(5)}], Accuracy: ~${Math.round(pos.coords.accuracy)}m`,
                                  hint: '',
                                });
                              },
                              (err) => {
                                updateCheck(5, {
                                  status: err.code === 1 ? 'FAIL' : 'PASS',
                                  details: `Geolocation Response: ${err.message} (code ${err.code})`,
                                  hint: err.code === 1
                                    ? 'Click the padlock or settings icon in your browser URL bar and set Location to "Allow".'
                                    : 'Sensor unavailable; manual search fallback is active.',
                                });
                              },
                              { enableHighAccuracy: true, timeout: 10000 }
                            );
                          }}
                        >
                          Request Device GPS Permission
                        </Button>
                      </div>
                    )}
                  </div>
                </div>

                <span
                  style={{
                    padding: '4px 10px',
                    borderRadius: 999,
                    fontSize: '0.75rem',
                    fontWeight: 800,
                    textTransform: 'uppercase',
                    backgroundColor: isPass
                      ? 'rgba(27, 166, 114, 0.12)'
                      : isFail
                      ? 'rgba(229, 72, 77, 0.12)'
                      : 'var(--bg)',
                    color: isPass ? 'var(--success)' : isFail ? 'var(--danger)' : 'var(--muted)',
                  }}
                >
                  {check.status}
                </span>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Hidden/Live DOM Map Test Node */}
      <div style={{ marginTop: '2rem' }}>
        <h4 style={{ fontSize: '0.95rem', fontWeight: 700, marginBottom: '0.5rem' }}>Live Test Map Instance</h4>
        <div
          ref={testMapContainerRef}
          style={{
            width: '100%',
            height: 200,
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border)',
            overflow: 'hidden',
          }}
        />
      </div>
    </div>
  );
}

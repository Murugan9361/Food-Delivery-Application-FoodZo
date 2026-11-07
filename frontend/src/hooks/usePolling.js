import { useEffect, useRef, useCallback } from 'react';

export default function usePolling(fetchFn, interval, { enabled = true, pauseWhenHidden = true } = {}) {
  const fetchRef = useRef(fetchFn);
  const inFlightRef = useRef(false);
  const timerRef = useRef(null);

  useEffect(() => { fetchRef.current = fetchFn; }, [fetchFn]);

  const stop = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  useEffect(() => {
    if (!enabled) { stop(); return; }

    const shouldPause = () => pauseWhenHidden && document.hidden;

    const tick = async () => {
      if (shouldPause() || inFlightRef.current) {
        schedule();
        return;
      }
      inFlightRef.current = true;
      try { await fetchRef.current(); } catch { /* ignore */ }
      finally { inFlightRef.current = false; }
      schedule();
    };

    function schedule() {
      stop();
      timerRef.current = setTimeout(tick, interval);
    }

    // Initial fetch immediately
    tick();

    return stop;
  }, [enabled, interval, stop, pauseWhenHidden]);
}


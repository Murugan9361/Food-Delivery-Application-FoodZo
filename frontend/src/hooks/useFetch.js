import { useState, useEffect, useRef, useCallback } from 'react';
import api from '../api';

const cache = new Map();

export default function useFetch(url, options = {}) {
  const { enabled = true, cacheTime = 60000, initialData = null } = options;
  const [data, setData] = useState(() => {
    if (url && cache.has(url)) {
      const entry = cache.get(url);
      if (Date.now() - entry.timestamp < cacheTime) {
        return entry.data;
      }
    }
    return initialData;
  });
  const [loading, setLoading] = useState(!data && enabled);
  const [error, setError] = useState(null);
  const abortControllerRef = useRef(null);

  const fetchData = useCallback(async (isRetry = false) => {
    if (!url || !enabled) return;

    if (!isRetry && cache.has(url)) {
      const entry = cache.get(url);
      if (Date.now() - entry.timestamp < cacheTime) {
        setData(entry.data);
        setLoading(false);
        return;
      }
    }

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();

    setLoading(true);
    setError(null);

    try {
      const res = await api.get(url, { signal: abortControllerRef.current.signal });
      cache.set(url, { data: res.data, timestamp: Date.now() });
      setData(res.data);
    } catch (err) {
      if (err.name !== 'CanceledError' && err.code !== 'ERR_CANCELED') {
        setError(err.response?.data?.detail || err.message || 'Failed to fetch data');
      }
    } finally {
      setLoading(false);
    }
  }, [url, enabled, cacheTime]);

  useEffect(() => {
    fetchData();
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, [fetchData]);

  const refetch = useCallback(() => fetchData(true), [fetchData]);

  return { data, loading, error, refetch, setData };
}


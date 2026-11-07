import React, { useState, useEffect, useRef } from 'react';
import { Search as SearchIcon, X, Clock, ArrowRight, Utensils, Store, Mic, MicOff } from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../api';
import Tabs from '../components/ui/Tabs';
import Rating from '../components/ui/Rating';
import EmptyState from '../components/ui/EmptyState';
import { useCart } from '../context/CartContext';
import toast from 'react-hot-toast';

const RECENT_KEY = 'foodzo_recent_searches';

export default function Search() {
  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState({ restaurants: [], dishes: [] });
  const [recentSearches, setRecentSearches] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(RECENT_KEY)) || ['Biryani', 'Dosa', 'Pizza', 'Idli'];
    } catch {
      return ['Biryani', 'Dosa', 'Pizza', 'Idli'];
    }
  });
  const [activeTab, setActiveTab] = useState('all');
  const [loading, setLoading] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const debounceTimerRef = useRef(null);
  const { addToCart } = useCart();

  const handleVoiceSearch = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      toast.error('Voice search is not supported by your browser.');
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = 'en-IN';
    recognition.continuous = false;
    recognition.interimResults = false;

    recognition.onstart = () => {
      setIsListening(true);
      toast('Listening... Speak now 🎙️', { icon: '🎤', duration: 3000 });
    };

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setQuery(transcript);
      saveRecentSearch(transcript);
      setIsListening(false);
    };

    recognition.onerror = () => {
      setIsListening(false);
      toast.error('Voice search timed out or was cancelled');
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    recognition.start();
  };

  useEffect(() => {
    if (!query.trim() || query.length < 2) {
      setSuggestions({ restaurants: [], dishes: [] });
      setLoading(false);
      return;
    }

    setLoading(true);
    if (debounceTimerRef.current) clearTimeout(debounceTimerRef.current);

    debounceTimerRef.current = setTimeout(async () => {
      try {
        const res = await api.get(`search/suggest/?q=${encodeURIComponent(query.trim())}`);
        setSuggestions(res.data);
      } catch {
        // ignore
      } finally {
        setLoading(false);
      }
    }, 300);

    return () => clearTimeout(debounceTimerRef.current);
  }, [query]);

  const saveRecentSearch = (term) => {
    const trimmed = term.trim();
    if (!trimmed) return;
    const next = [trimmed, ...recentSearches.filter(s => s.toLowerCase() !== trimmed.toLowerCase())].slice(0, 8);
    setRecentSearches(next);
    localStorage.setItem(RECENT_KEY, JSON.stringify(next));
  };

  const handleSelectRecent = (term) => {
    setQuery(term);
    saveRecentSearch(term);
  };

  const handleClearRecent = () => {
    setRecentSearches([]);
    localStorage.removeItem(RECENT_KEY);
  };

  const tabs = [
    { id: 'all', label: 'All', count: suggestions.restaurants.length + suggestions.dishes.length },
    { id: 'restaurants', label: 'Restaurants', count: suggestions.restaurants.length },
    { id: 'dishes', label: 'Dishes', count: suggestions.dishes.length },
  ];

  const showRestaurants = activeTab === 'all' || activeTab === 'restaurants';
  const showDishes = activeTab === 'all' || activeTab === 'dishes';
  const hasResults = suggestions.restaurants.length > 0 || suggestions.dishes.length > 0;

  return (
    <div style={{ maxWidth: 800, margin: '0 auto', paddingBottom: '4rem' }}>
      {/* Search Input Bar */}
      <div
        style={{
          position: 'relative',
          display: 'flex',
          alignItems: 'center',
          background: 'var(--surface)',
          borderRadius: 'var(--radius-pill)',
          border: '2px solid var(--border)',
          padding: '4px 14px',
          boxShadow: 'var(--shadow-sm)',
          marginBottom: '1.5rem',
          transition: 'border-color 0.15s ease',
        }}
      >
        <SearchIcon size={20} color="var(--primary)" style={{ flexShrink: 0, marginRight: 10 }} />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') saveRecentSearch(query);
          }}
          placeholder="Search for restaurants, biryani, dosas, pasta..."
          style={{
            border: 'none',
            outline: 'none',
            fontSize: '1.05rem',
            padding: '10px 0',
            width: '100%',
            background: 'transparent',
            boxShadow: 'none',
          }}
          autoFocus
        />
        {query ? (
          <button
            type="button"
            onClick={() => setQuery('')}
            style={{
              background: 'var(--border)',
              border: 'none',
              borderRadius: '50%',
              width: 24,
              height: 24,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
              color: 'var(--ink)',
            }}
          >
            <X size={14} />
          </button>
        ) : (
          <button
            type="button"
            onClick={handleVoiceSearch}
            style={{
              background: isListening ? 'var(--primary)' : 'transparent',
              border: 'none',
              borderRadius: '50%',
              width: 32,
              height: 32,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
              color: isListening ? '#fff' : 'var(--primary)',
              transition: 'all 0.2s',
            }}
            title="Search by Voice"
          >
            {isListening ? <MicOff size={18} /> : <Mic size={18} />}
          </button>
        )}
      </div>

      {/* Recent Searches (when query is empty) */}
      {!query && recentSearches.length > 0 && (
        <div style={{ marginBottom: '2.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <span style={{ fontSize: '0.88rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Recent Searches
            </span>
            <button
              type="button"
              onClick={handleClearRecent}
              style={{ fontSize: '0.8rem', color: 'var(--danger)', fontWeight: 600, cursor: 'pointer' }}
            >
              Clear all
            </button>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {recentSearches.map((term) => (
              <button
                key={term}
                type="button"
                onClick={() => handleSelectRecent(term)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 6,
                  padding: '8px 14px',
                  borderRadius: 'var(--radius-pill)',
                  background: 'var(--surface)',
                  border: '1px solid var(--border)',
                  color: 'var(--ink)',
                  fontSize: '0.88rem',
                  fontWeight: 500,
                  cursor: 'pointer',
                }}
              >
                <Clock size={14} color="var(--muted)" />
                <span>{term}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Tabs */}
      {query.length >= 2 && hasResults && (
        <div style={{ marginBottom: '1.5rem' }}>
          <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} variant="pill" />
        </div>
      )}

      {/* Results or Loading */}
      {loading ? (
        <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--muted)' }}>
          <div
            style={{
              width: 32,
              height: 32,
              border: '3px solid var(--border)',
              borderTopColor: 'var(--primary)',
              borderRadius: '50%',
              animation: 'spin 0.6s linear infinite',
              margin: '0 auto 1rem',
            }}
          />
          Searching delicious dishes and restaurants...
        </div>
      ) : query.length >= 2 && !hasResults ? (
        <EmptyState
          icon={SearchIcon}
          title={`No results for "${query}"`}
          subtitle="Try checking for spelling errors or searching for cuisines like Biryani, South Indian, Pizza..."
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
          {/* Restaurants Section */}
          {showRestaurants && suggestions.restaurants.length > 0 && (
            <div>
              <h3 style={{ fontSize: '1.15rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                <Store size={18} color="var(--primary)" /> Restaurants
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '1rem' }}>
                {suggestions.restaurants.map((r) => (
                  <Link
                    key={r.id}
                    to={`/restaurant/${r.id}`}
                    onClick={() => saveRecentSearch(query)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '12px',
                      padding: '10px',
                      background: 'var(--surface)',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border)',
                      boxShadow: 'var(--shadow-sm)',
                    }}
                  >
                    <img
                      src={r.image_url || 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=200'}
                      alt={r.name}
                      style={{ width: 68, height: 68, borderRadius: 'var(--radius-sm)', objectFit: 'cover' }}
                    />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--ink)' }}>{r.name}</div>
                      <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>{r.cuisine}</div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 4 }}>
                        <Rating value={r.avg_rating} size="sm" />
                        <span style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>{r.delivery_time_min} mins</span>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          )}

          {/* Dishes Section */}
          {showDishes && suggestions.dishes.length > 0 && (
            <div>
              <h3 style={{ fontSize: '1.15rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                <Utensils size={18} color="var(--primary)" /> Dishes
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '1rem' }}>
                {suggestions.dishes.map((d) => (
                  <div
                    key={d.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '12px',
                      background: 'var(--surface)',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border)',
                      boxShadow: 'var(--shadow-sm)',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0, flex: 1 }}>
                      <span className={d.is_veg ? 'veg-badge' : 'nonveg-badge'} />
                      <div>
                        <div style={{ fontWeight: 700, fontSize: '0.95rem' }}>{d.name}</div>
                        <Link
                          to={`/restaurant/${d.restaurant_id}`}
                          style={{ fontSize: '0.78rem', color: 'var(--muted)', display: 'block' }}
                        >
                          by {d.restaurant_name} →
                        </Link>
                        <strong style={{ fontSize: '0.92rem', color: 'var(--ink)', display: 'inline-block', marginTop: 3 }}>
                          ₹{d.price}
                        </strong>
                      </div>
                    </div>

                    <Link
                      to={`/restaurant/${d.restaurant_id}`}
                      style={{
                        padding: '6px 14px',
                        borderRadius: 'var(--radius-pill)',
                        border: '1.5px solid var(--primary)',
                        color: 'var(--primary)',
                        fontWeight: 700,
                        fontSize: '0.82rem',
                        background: 'transparent',
                        flexShrink: 0,
                      }}
                    >
                      View
                    </Link>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}


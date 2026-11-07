import React, { useState, useEffect } from 'react';
import { Star, MessageSquare, Send } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import api from '../../api';
import toast from 'react-hot-toast';

export default function OwnerReviews() {
  const [reviews, setReviews] = useState([]);
  const [filterRating, setFilterRating] = useState(null);
  const [replyText, setReplyText] = useState({});
  const [submitting, setSubmitting] = useState({});

  const fetchReviews = async () => {
    try {
      const params = {};
      if (filterRating) params.rating = filterRating;
      const res = await api.get('owner/reviews/', { params });
      setReviews(res.data);
    } catch {
      toast.error('Failed to load reviews');
    }
  };

  useEffect(() => {
    fetchReviews();
  }, [filterRating]);

  const handleSendReply = async (reviewId) => {
    const text = replyText[reviewId]?.trim();
    if (!text) return;

    setSubmitting({ ...submitting, [reviewId]: true });
    try {
      const res = await api.post(`owner/reviews/${reviewId}/reply/`, { reply: text });
      setReviews((prev) =>
        prev.map((r) => (r.id === reviewId ? { ...r, owner_reply: res.data.owner_reply, replied_at: res.data.replied_at } : r))
      );
      setReplyText({ ...replyText, [reviewId]: '' });
      toast.success('Reply published to customer!');
    } catch {
      toast.error('Failed to post reply');
    } finally {
      setSubmitting({ ...submitting, [reviewId]: false });
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Customer Reviews</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Monitor guest feedback, dish ratings, and engage directly with replies.
          </p>
        </div>

        {/* Rating Star Filters */}
        <div style={{ display: 'flex', gap: '0.4rem' }}>
          {[null, 5, 4, 3, 2, 1].map((r) => (
            <button
              key={r ?? 'all'}
              type="button"
              onClick={() => setFilterRating(r)}
              style={{
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                backgroundColor: filterRating === r ? 'var(--primary)' : 'var(--surface)',
                color: filterRating === r ? '#fff' : 'var(--ink)',
                fontWeight: 600,
                fontSize: '0.8rem',
                cursor: 'pointer',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              {r ? `★ ${r}` : 'All Stars'}
            </button>
          ))}
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {reviews.length === 0 ? (
          <Card style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)' }}>
            No customer reviews found matching this filter.
          </Card>
        ) : (
          reviews.map((rev) => (
            <Card key={rev.id} style={{ padding: '1.25rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.5rem' }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: '0.98rem' }}>{rev.user_name}</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                    Order #{rev.order_id} · {new Date(rev.created_at).toLocaleDateString()}
                  </div>
                </div>

                <div style={{ display: 'flex', gap: '0.2rem', color: 'var(--star)', fontSize: '1rem' }}>
                  {'★'.repeat(rev.restaurant_rating)}{'☆'.repeat(5 - rev.restaurant_rating)}
                </div>
              </div>

              <p style={{ fontSize: '0.92rem', color: 'var(--ink)', margin: '0.5rem 0 0.75rem', lineHeight: 1.5 }}>
                "{rev.comment || 'No written text review left.'}"
              </p>

              {/* Owner Reply Section */}
              {rev.owner_reply ? (
                <div
                  style={{
                    backgroundColor: 'rgba(255, 107, 53, 0.06)',
                    borderLeft: '3px solid var(--primary)',
                    padding: '0.75rem 1rem',
                    borderRadius: '0 var(--radius-sm) var(--radius-sm) 0',
                    marginTop: '0.75rem',
                  }}
                >
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--primary)', marginBottom: '0.25rem' }}>
                    STORE RESPONSE ({new Date(rev.replied_at).toLocaleDateString()}):
                  </div>
                  <div style={{ fontSize: '0.88rem', color: 'var(--ink)' }}>
                    {rev.owner_reply}
                  </div>
                </div>
              ) : (
                <div style={{ marginTop: '0.75rem', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                  <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <input
                      type="text"
                      placeholder="Write a response to this customer..."
                      value={replyText[rev.id] || ''}
                      onChange={(e) => setReplyText({ ...replyText, [rev.id]: e.target.value })}
                      style={{
                        flex: 1,
                        padding: '0.55rem 0.85rem',
                        borderRadius: 'var(--radius-md)',
                        border: '1px solid var(--border)',
                        backgroundColor: 'var(--bg)',
                        color: 'var(--ink)',
                        fontSize: '0.85rem',
                      }}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') handleSendReply(rev.id);
                      }}
                    />
                    <Button
                      size="sm"
                      variant="primary"
                      icon={<Send size={14} />}
                      onClick={() => handleSendReply(rev.id)}
                      loading={submitting[rev.id]}
                    >
                      Reply
                    </Button>
                  </div>
                </div>
              )}
            </Card>
          ))
        )}
      </div>
    </div>
  );
}

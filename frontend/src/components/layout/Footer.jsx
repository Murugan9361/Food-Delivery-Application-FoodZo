import React from 'react';
import { APP_NAME, APP_TAGLINE } from '../../config';

export default function Footer() {
  return (
    <footer
      style={{
        background: 'var(--surface)',
        borderTop: '1px solid var(--border)',
        padding: '3rem 1.5rem 6rem',
        marginTop: '4rem',
        color: 'var(--muted)',
        fontSize: '0.9rem',
      }}
      className="desktop-footer"
    >
      <div
        style={{
          maxWidth: 'var(--max-content-width)',
          margin: '0 auto',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '2.5rem',
        }}
      >
        <div>
          <h3 style={{ color: 'var(--primary)', fontSize: '1.4rem', marginBottom: '0.5rem' }}>
            {APP_NAME}
          </h3>
          <p style={{ lineHeight: 1.6, maxWidth: 260 }}>{APP_TAGLINE}</p>
          <div style={{ marginTop: '1rem', fontSize: '0.82rem' }}>
            © {new Date().getFullYear()} {APP_NAME} Technologies Pvt. Ltd.
          </div>
        </div>

        <div>
          <h4 style={{ color: 'var(--ink)', fontSize: '1rem', marginBottom: '1rem' }}>Top Cuisines</h4>
          <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <li>South Indian Thalis</li>
            <li>Hyderabadi & Chettinad Biryani</li>
            <li>Artisan Neapolitan Pizzas</li>
            <li>Gourmet Wok Chinese</li>
            <li>Healthy Salad & Grain Bowls</li>
          </ul>
        </div>

        <div>
          <h4 style={{ color: 'var(--ink)', fontSize: '1rem', marginBottom: '1rem' }}>Chennai Delivery Zones</h4>
          <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <li>T. Nagar & Panagal Park</li>
            <li>Nungambakkam & Cathedral Rd</li>
            <li>Besant Nagar & Adyar</li>
            <li>Velachery & OMR Expressway</li>
            <li>Anna Nagar & Chetpet</li>
          </ul>
        </div>

        <div>
          <h4 style={{ color: 'var(--ink)', fontSize: '1rem', marginBottom: '1rem' }}>Partner with Us</h4>
          <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <li>Ride with {APP_NAME}</li>
            <li>Restaurant Partner Portal</li>
            <li>Terms of Service</li>
            <li>Privacy Policy</li>
          </ul>
        </div>
      </div>
    </footer>
  );
}


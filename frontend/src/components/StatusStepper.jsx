import React from 'react';

const STEPS = ['PLACED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'DELIVERED'];
const LABELS = ['Placed', 'Preparing', 'Ready', 'On the Way', 'Delivered'];

export default function StatusStepper({ status }) {
  if (status === 'CANCELLED') {
    return <div className="alert alert-error mt-1">❌ Order Cancelled</div>;
  }
  const currentIdx = STEPS.indexOf(status);
  return (
    <div className="stepper">
      {STEPS.map((step, idx) => (
        <React.Fragment key={step}>
          {idx > 0 && <div className={`step-line ${idx <= currentIdx ? 'done' : ''}`} />}
          <div className="step">
            <div className={`step-dot ${idx < currentIdx ? 'done' : idx === currentIdx ? 'active' : ''}`}>
              {idx < currentIdx ? '✓' : idx + 1}
            </div>
            <div className="step-label">{LABELS[idx]}</div>
          </div>
        </React.Fragment>
      ))}
    </div>
  );
}


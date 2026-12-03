import React from 'react';
import { ArrowLeft } from 'lucide-react';
import PageHeader from '../../components/ui/PageHeader';

// Shared frame for the public policy pages, which open both signed in and
// signed out (Paystack's reviewers and parents won't have accounts).
const LegalPage = ({ title, subtitle, onBack, children }) => {
  const handleBack = onBack ?? (() => window.history.back());
  return (
    <div className="page prose">
      <button type="button" className="back-link" onClick={handleBack}>
        <ArrowLeft size={20} aria-hidden="true" /> <span className="small">Back</span>
      </button>
      <PageHeader title={title} subtitle={subtitle} />
      {children}
    </div>
  );
};

export const Section = ({ title, children }) => (
  <section className="prose__section">
    <h2 className="section-title">{title}</h2>
    {children}
  </section>
);

export const P = ({ children }) => <p>{children}</p>;

export default LegalPage;

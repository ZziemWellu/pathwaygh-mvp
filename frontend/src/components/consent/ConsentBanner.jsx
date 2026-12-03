import React, { useState } from 'react';
import api from '../../services/api';
import { setUser as persistUser } from '../../constants/auth';
import { useLanguage } from '../../contexts/LanguageContext';
import Button from '../../components/ui/Button';

const ConsentBanner = ({ user, onVerified }) => {
  const { t } = useLanguage();
  const [showForm, setShowForm] = useState(false);
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const guardianContact = user ? [user.guardian_phone_masked, user.guardian_email].filter(Boolean).join(' / ') : '';
  if (!user || !guardianContact || user.consent_verified) {
    return null;
  }

  const handleVerify = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setMessage('');
    try {
      const response = await api.post('/api/auth/verify-consent', { code: code.trim() });
      const updatedUser = response.data.user;
      persistUser(updatedUser);
      onVerified(updatedUser);
    } catch (err) {
      setError(err.response?.data?.detail || t('registrationFailedRetry'));
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    setResending(true);
    setError('');
    setMessage('');
    try {
      await api.post('/api/auth/resend-consent');
      setMessage(t('consentBannerCodeSent'));
    } catch (err) {
      setError(err.response?.data?.detail || t('registrationFailedRetry'));
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="note consent-banner" role="region" aria-label="Parent or guardian consent">
      <div className="consent-banner__row">
        <span>{t('consentBannerMessage').replace('{email}', guardianContact)}</span>
        {!showForm && (
          <Button size="sm" onClick={() => setShowForm(true)}>
            {t('consentBannerEnterCode')}
          </Button>
        )}
      </div>

      {showForm && (
        <form onSubmit={handleVerify} className="consent-banner__form">
          <input
            type="text"
            inputMode="numeric"
            maxLength={6}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder={t('consentBannerCodePlaceholder')}
            aria-label={t('consentBannerCodePlaceholder')}
            className="form-input consent-banner__code"
          />
          <Button size="sm" type="submit" disabled={loading || code.trim().length !== 6}>
            {t('consentBannerVerify')}
          </Button>
          <button
            type="button"
            onClick={handleResend}
            disabled={resending}
            className="btn btn-ghost btn-sm"
          >
            {t('consentBannerResend')}
          </button>
        </form>
      )}

      {error && <p role="alert" className="error-text">{error}</p>}
      {message && !error && <p role="status" className="text-action">{message}</p>}
    </div>
  );
};

export default ConsentBanner;

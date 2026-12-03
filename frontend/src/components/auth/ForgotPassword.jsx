import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import { CircleCheckIcon } from 'lucide-react';
import Button from '../../components/ui/Button';

const ForgotPassword = ({ onBackToLogin }) => {
  const { t } = useLanguage();
  const [step, setStep] = useState('request'); // 'request' | 'reset' | 'done'
  const [email, setEmail] = useState('');
  const [token, setToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  const handleRequestCode = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      await api.post('/api/auth/forgot-password', { identifier: email.trim() });
      setInfo(t('forgotPasswordCodeSent'));
      setStep('reset');
    } catch (err) {
      setError(!err.response ? t('serverWakingUp') : t('forgotPasswordFailedRetry'));
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async (e) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      setError(t('passwordsDoNotMatch'));
      return;
    }
    if (newPassword.length < 8) {
      setError(t('passwordTooShort'));
      return;
    }
    setLoading(true);
    setError('');
    try {
      await api.post('/api/auth/reset-password', { identifier: email.trim(), token, new_password: newPassword });
      setStep('done');
    } catch (err) {
      if (!err.response) {
        setError(t('serverWakingUp'));
      } else {
        setError(extractErrorMessage(err, t('resetPasswordFailed')));
      }
    } finally {
      setLoading(false);
    }
  };

  if (step === 'done') {
    return (
      <div style={{ maxWidth: '400px', margin: '0 auto', textAlign: 'center' }}>
        <h2 style={{ color: 'var(--action)' }}><CircleCheckIcon className="icon-inline" size="1em" aria-hidden="true" /> {t('resetPasswordSuccessTitle')}</h2>
        <p>{t('resetPasswordSuccessBody')}</p>
        <Button onClick={onBackToLogin} style={{ marginTop: '16px' }}>
          {t('goToLoginNow')}
        </Button>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: '400px', margin: '0 auto' }}>
      <h2 style={{ color: 'var(--action)', textAlign: 'center' }}>{t('forgotPasswordTitle')}</h2>
      {error && <p style={{ color: 'var(--not-passed)', textAlign: 'center' }}>{error}</p>}
      {info && step === 'reset' && <p style={{ color: 'var(--action)', textAlign: 'center', fontSize: '0.9375rem' }}>{info}</p>}

      {step === 'request' ? (
        <form onSubmit={handleRequestCode}>
          <div style={{ marginBottom: '16px' }}>
            <label htmlFor="forgot-email" style={{ display: 'block', marginBottom: '4px', fontWeight: 'bold' }}>{t('emailOrUsername')}</label>
            <input
              id="forgot-email"
              type="text"
              autoCapitalize="none"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              style={{ width: '100%', padding: '10px', border: '1px solid var(--line)', borderRadius: '8px' }}
              placeholder={t('emailOrUsername')}
            />
          </div>
          <Button type="submit" disabled={loading} style={{ width: '100%' }}>
            {loading ? t('forgotPasswordSending') : t('forgotPasswordSendCode')}
          </Button>
        </form>
      ) : (
        <form onSubmit={handleReset}>
          <div style={{ marginBottom: '16px' }}>
            <label htmlFor="reset-token" style={{ display: 'block', marginBottom: '4px', fontWeight: 'bold' }}>{t('resetPasswordCodeLabel')}</label>
            <input
              id="reset-token"
              type="text"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              required
              style={{ width: '100%', padding: '10px', border: '1px solid var(--line)', borderRadius: '8px' }}
              placeholder={t('resetPasswordCodePlaceholder')}
            />
          </div>
          <div style={{ marginBottom: '16px' }}>
            <label htmlFor="reset-new-password" style={{ display: 'block', marginBottom: '4px', fontWeight: 'bold' }}>{t('resetPasswordNewLabel')}</label>
            <input
              id="reset-new-password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
              minLength="8"
              style={{ width: '100%', padding: '10px', border: '1px solid var(--line)', borderRadius: '8px' }}
              placeholder={t('passwordPlaceholder')}
            />
          </div>
          <div style={{ marginBottom: '16px' }}>
            <label htmlFor="reset-confirm-password" style={{ display: 'block', marginBottom: '4px', fontWeight: 'bold' }}>{t('confirmPassword')}</label>
            <input
              id="reset-confirm-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
              style={{ width: '100%', padding: '10px', border: '1px solid var(--line)', borderRadius: '8px' }}
              placeholder={t('confirmPasswordPlaceholder')}
            />
          </div>
          <Button type="submit" disabled={loading} style={{ width: '100%' }}>
            {loading ? t('resetPasswordSaving') : t('resetPasswordSubmit')}
          </Button>
        </form>
      )}

      <p style={{ textAlign: 'center', marginTop: '16px' }}>
        <button onClick={onBackToLogin} style={{ background: 'none', border: 'none', color: 'var(--action)', cursor: 'pointer', textDecoration: 'underline' }}>
          {t('backToLogin')}
        </button>
      </p>
    </div>
  );
};

export default ForgotPassword;

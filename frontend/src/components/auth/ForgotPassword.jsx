import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import { CircleCheck } from 'lucide-react';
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
      <div className="auth">
        <h1 className="auth__title"><CircleCheck size={22} className="icon-inline text-action" aria-hidden="true" /> {t('resetPasswordSuccessTitle')}</h1>
        <p>{t('resetPasswordSuccessBody')}</p>
        <Button onClick={onBackToLogin} block>
          {t('goToLoginNow')}
        </Button>
      </div>
    );
  }

  return (
    <div className="auth">
      <h1 className="auth__title">{t('forgotPasswordTitle')}</h1>
      {error && <p role="alert" className="error-text">{error}</p>}
      {info && step === 'reset' && <p role="status" className="note">{info}</p>}

      {step === 'request' ? (
        <form onSubmit={handleRequestCode}>
          <div className="field">
            <label htmlFor="forgot-email" className="field__label">{t('emailOrUsername')}</label>
            <input
              id="forgot-email"
              type="text"
              autoCapitalize="none"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="form-input"
              placeholder={t('emailOrUsername')}
            />
          </div>
          <Button type="submit" disabled={loading} block>
            {loading ? t('forgotPasswordSending') : t('forgotPasswordSendCode')}
          </Button>
        </form>
      ) : (
        <form onSubmit={handleReset}>
          <div className="field">
            <label htmlFor="reset-token" className="field__label">{t('resetPasswordCodeLabel')}</label>
            <input
              id="reset-token"
              type="text"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              required
              className="form-input"
              placeholder={t('resetPasswordCodePlaceholder')}
            />
          </div>
          <div className="field">
            <label htmlFor="reset-new-password" className="field__label">{t('resetPasswordNewLabel')}</label>
            <input
              id="reset-new-password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
              minLength="8"
              className="form-input"
              placeholder={t('passwordPlaceholder')}
            />
          </div>
          <div className="field">
            <label htmlFor="reset-confirm-password" className="field__label">{t('confirmPassword')}</label>
            <input
              id="reset-confirm-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
              className="form-input"
              placeholder={t('confirmPasswordPlaceholder')}
            />
          </div>
          <Button type="submit" disabled={loading} block>
            {loading ? t('resetPasswordSaving') : t('resetPasswordSubmit')}
          </Button>
        </form>
      )}

      <p className="auth__foot">
        <button onClick={onBackToLogin} className="link-button">
          {t('backToLogin')}
        </button>
      </p>
    </div>
  );
};

export default ForgotPassword;

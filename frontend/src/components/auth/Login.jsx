import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import Button from '../../components/ui/Button';

const Login = ({ onSuccess }) => {
  const { t } = useLanguage();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const response = await api.post('/api/auth/login', { identifier: email.trim(), password });
      if (response.data?.success) {
        onSuccess(response.data.user, response.data.token);
      } else {
        setError(response.data?.message || t('loginFailed'));
      }
    } catch (err) {
      if (!err.response) {
        setError(t('serverWakingUp'));
      } else {
        setError(extractErrorMessage(err, t('loginFailedRetry')));
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth">
      <h1 className="auth__title">{t('welcomeBack')}</h1>
      {error && <p role="alert" className="error-text">{error}</p>}
      <form onSubmit={handleSubmit}>
        <div className="field">
          <label htmlFor="login-email" className="field__label">{t('emailOrUsername')}</label>
          <input
            id="login-email"
            type="text"
            autoComplete="username"
            autoCapitalize="none"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className="form-input"
            placeholder={t('emailOrUsername')}
          />
        </div>
        <div className="field">
          <label htmlFor="login-password" className="field__label">{t('password')}</label>
          <input
            id="login-password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            className="form-input"
            placeholder="••••••••"
          />
        </div>
        <Button type="submit" disabled={loading} block>
          {loading ? t('loggingIn') : t('login')}
        </Button>
      </form>
    </div>
  );
};

export default Login;

import React from 'react';
import { useLanguage } from '../contexts/LanguageContext';
import { LANGUAGE_NAMES } from '../translations';

const LanguageSwitcher = ({ style }) => {
  const { language, setLanguage, t } = useLanguage();

  return (
    <select
      aria-label={t('language')}
      value={language}
      onChange={(e) => setLanguage(e.target.value)}
      className="form-select"
      style={{ width: 'auto', minHeight: '44px', ...style }}
    >
      {Object.entries(LANGUAGE_NAMES).map(([code, name]) => (
        <option key={code} value={code}>{name}</option>
      ))}
    </select>
  );
};

export default LanguageSwitcher;

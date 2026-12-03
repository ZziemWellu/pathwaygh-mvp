import React from 'react';
import { ChevronRight } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

const COUNTRIES = [
  { code: 'GH', name: 'Ghana' },
  { code: 'NG', name: 'Nigeria' },
  { code: 'SL', name: 'Sierra Leone' },
  { code: 'LR', name: 'Liberia' },
  { code: 'GM', name: 'The Gambia' },
];

const CountrySelector = ({ onSelect }) => {
  const { t } = useLanguage();
  return (
    <div>
      <h2>{t('whereLearningFrom')}</h2>
      <p className="muted" style={{ margin: '4px 0 16px' }}>{t('countrySelectorDescription')}</p>
      <ul className="rows">
        {COUNTRIES.map(({ code, name }) => (
          <li key={code}>
            <button type="button" className="row__link" onClick={() => onSelect(code)}>
              <span className="row__main row__title">{name}</span>
              <ChevronRight size={20} aria-hidden="true" className="subtle" />
            </button>
          </li>
        ))}
      </ul>
      <p className="subtle small" style={{ marginTop: '16px' }}>{t('moreCountriesComingSoon')}</p>
    </div>
  );
};

export default CountrySelector;

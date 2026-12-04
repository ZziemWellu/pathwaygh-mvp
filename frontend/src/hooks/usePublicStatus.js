import { useEffect, useState } from 'react';
import api from '../services/api';

export const COUNTRY_NAMES = { GH: 'Ghana', NG: 'Nigeria', SL: 'Sierra Leone', LR: 'Liberia', GM: 'The Gambia' };

// What is live today (GET /api/public/status): the tutor for pupils, WhatsApp
// summaries, and each country's courses and practice questions. null until
// known, or if the server can't be reached - nothing is claimed either way.
export const usePublicStatus = () => {
  const [status, setStatus] = useState(null);
  useEffect(() => {
    let live = true;
    api
      .get('/api/public/status')
      .then((r) => {
        if (live && Array.isArray(r.data?.countries)) setStatus(r.data);
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, []);
  return status;
};

export const countryStatus = (status, code) => status?.countries?.find((c) => c.code === code) || null;

// "Available", "Practice questions" or "Coming soon" for a country's flag.
export const countryAvailability = (entry) => {
  if (!entry) return null;
  if (entry.courses > 0) return 'Available';
  if (entry.practice_questions > 0) return 'Practice questions';
  return 'Coming soon';
};

// Lessons have one language for now; the app itself switches between three.
export const lessonsOnlyInEnglish = (status) =>
  Boolean(status) && !(status.lesson_languages || []).some((code) => code !== 'en');

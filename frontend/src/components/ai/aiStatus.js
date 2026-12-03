import { useEffect, useState } from 'react';
import api from '../../services/api';
import { STORAGE_KEYS } from '../../constants/auth';

// Whether the AI features are switched on for this account. While the
// provider is one pupils may not use (Gemini), the server says the tutor is
// "tutor_off" for pupils, and the app hides the tutor and hint buttons
// altogether; the server refuses the requests too. Asked once per sign-in.
const cache = new Map();

const cached = (key, url) => {
  const token = localStorage.getItem(STORAGE_KEYS.TOKEN) || '';
  const id = `${key}:${token}`;
  if (!cache.has(id)) {
    cache.set(id, Promise.resolve().then(() => api.get(url)).then((r) => r.data).catch(() => null));
  }
  return cache.get(id);
};

export const resetAiStatus = () => cache.clear();

// null while unknown, then true/false. If the server can't be asked, the
// button shows and the server decides when it is used.
const useSwitch = (key, url, isOff) => {
  const [off, setOff] = useState(null);
  useEffect(() => {
    let cancelled = false;
    cached(key, url).then((status) => {
      if (!cancelled) setOff(Boolean(status && isOff(status)));
    });
    return () => {
      cancelled = true;
    };
  }, [key, url, isOff]);
  return off;
};

const tutorOff = (status) => status.reason === 'tutor_off';
const bonusOff = (status) => status.available === false;

export const useTutorOff = () => useSwitch('tutor', '/api/tutor/status', tutorOff);
export const useAiQuestionsOff = () => useSwitch('ai-questions', '/api/ai-questions/status', bonusOff);

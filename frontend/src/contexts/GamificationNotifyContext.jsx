import { X } from 'lucide-react';
import React, { createContext, useCallback, useContext, useState, useRef } from 'react';
import { AchievementIcon } from '../components/ui/icons';

const GamificationNotifyContext = createContext();

// A single, app-wide place to surface "you just earned XP / unlocked an
// achievement" moments. Every write endpoint that awards gamification
// (quiz submit, lesson complete, word learned, flashcard reviewed)
// already returns a `gamification` object in its response - this is what
// was missing to actually show it to the student instead of the data
// silently going unused. Call notify(response.data.gamification)
// wherever one of those calls succeeds.
export const GamificationNotifyProvider = ({ children }) => {
  const [toast, setToast] = useState(null);
  const timeoutRef = useRef(null);

  const notify = useCallback((gamification) => {
    if (!gamification) return;
    const newAchievements = gamification.new_achievements || [];
    if (gamification.xp_awarded > 0 || newAchievements.length > 0) {
      setToast({ xp: gamification.xp_awarded, achievements: newAchievements });
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      timeoutRef.current = setTimeout(() => setToast(null), newAchievements.length > 0 ? 5000 : 2500);
    }
  }, []);

  return (
    <GamificationNotifyContext.Provider value={{ notify }}>
      {children}
      {toast && <GamificationToast toast={toast} onDismiss={() => setToast(null)} />}
    </GamificationNotifyContext.Provider>
  );
};

const GamificationToast = ({ toast, onDismiss }) => (
  <div role="status" className="toast">
    <div className="toast__body">
      {toast.achievements.map((a) => (
        <p key={a.id}>
          <AchievementIcon id={a.id} size={20} className="icon-inline text-action" />{' '}
          <strong>Achievement unlocked: {a.name}</strong>
          <span className="muted small toast__detail">{a.description}</span>
        </p>
      ))}
      {toast.xp > 0 && <p className="text-action strong">+{toast.xp} XP</p>}
    </div>
    <button type="button" className="btn btn-ghost btn-sm" onClick={onDismiss} aria-label="Close">
      <X size={18} aria-hidden="true" />
    </button>
  </div>
);

export const useGamificationNotify = () => {
  const context = useContext(GamificationNotifyContext);
  if (!context) {
    throw new Error('useGamificationNotify must be used within a GamificationNotifyProvider');
  }
  return context;
};

export default GamificationNotifyContext;

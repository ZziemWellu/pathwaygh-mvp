import React, { useEffect, useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import { AchievementIcon } from '../../components/ui/icons';
import Button from '../../components/ui/Button';

const GamificationPage = () => {
  const [profile, setProfile] = useState(null);
  const [achievements, setAchievements] = useState([]);
  const [leaderboard, setLeaderboard] = useState(null);
  const [displayName, setDisplayName] = useState('');
  const [optInError, setOptInError] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAll();
  }, []);

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [profileRes, achievementsRes, leaderboardRes] = await Promise.all([
        api.get('/api/gamification/profile'),
        api.get('/api/gamification/achievements'),
        api.get('/api/gamification/leaderboard'),
      ]);
      setProfile(profileRes.data);
      setAchievements(achievementsRes.data.achievements || []);
      setLeaderboard(leaderboardRes.data);
      setDisplayName(profileRes.data.leaderboard_display_name || '');
    } catch (err) {
      console.error('Gamification page error:', err);
    } finally {
      setLoading(false);
    }
  };

  const joinLeaderboard = async () => {
    setOptInError(null);
    try {
      await api.patch('/api/gamification/leaderboard-opt-in', { opt_in: true, display_name: displayName });
      fetchAll();
    } catch (err) {
      setOptInError(extractErrorMessage(err, 'Could not join the leaderboard.'));
    }
  };

  const leaveLeaderboard = async () => {
    await api.patch('/api/gamification/leaderboard-opt-in', { opt_in: false });
    fetchAll();
  };

  if (loading) {
    return <div className="loading" role="status">Loading your progress…</div>;
  }
  if (!profile) {
    return <div className="page"><p role="alert" className="error-text">Could not load your progress.</p></div>;
  }

  const days = (n) => `${n} day${n === 1 ? '' : 's'}`;

  return (
    <div className="page progress-page">
      <h1>Your progress</h1>

      <table className="table progress-page__stats">
        <caption className="visually-hidden">Your numbers</caption>
        <tbody>
          <tr><th scope="row">Total XP</th><td className="num">{profile.xp_points}</td></tr>
          <tr><th scope="row">Current streak</th><td className="num">{days(profile.current_streak_days)}</td></tr>
          <tr><th scope="row">Longest streak</th><td className="num">{days(profile.longest_streak_days)}</td></tr>
          <tr><th scope="row">Achievements</th><td className="num">{profile.achievements_earned} of {profile.achievements_total}</td></tr>
        </tbody>
      </table>

      <section aria-labelledby="achievements-title">
        <h2 id="achievements-title" className="section-title">Achievements</h2>
        <ul className="rows">
          {achievements.map((a) => (
            <li key={a.id} className={`achievement${a.earned ? '' : ' is-locked'}`}>
              <AchievementIcon id={a.id} size={24} strokeWidth={1.75} aria-hidden="true" />
              <span className="row__main">
                <span className="row__title">{a.name}</span>
                <span className="row__meta">{a.description}</span>
              </span>
              <span className={a.earned ? 'text-action small strong' : 'locked-text small'}>{a.earned ? '✓ Earned' : 'Not yet'}</span>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="leaderboard-title">
        <h2 id="leaderboard-title" className="section-title">School leaderboard</h2>
        {leaderboard?.reason ? (
          <p className="muted">{leaderboard.reason}</p>
        ) : !profile.leaderboard_opt_in ? (
          <div>
            <p className="muted">
              Join with a nickname to see how you compare with other pupils at your school. Your real name is never shown, and only pupils at your own school can see it.
            </p>
            <div className="inline-form">
              <div className="field">
                <label className="field__label" htmlFor="leaderboard-name">Nickname</label>
                <input
                  id="leaderboard-name"
                  type="text"
                  className="form-input"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="Choose a nickname"
                  maxLength={50}
                />
              </div>
              <Button onClick={joinLeaderboard} disabled={!displayName.trim()}>Join</Button>
            </div>
            {optInError && <p role="alert" className="error-text">{optInError}</p>}
          </div>
        ) : (
          <div>
            <div className="leaderboard__head">
              <span className="muted">Playing as <strong>{profile.leaderboard_display_name}</strong></span>
              <Button variant="ghost" size="sm" onClick={leaveLeaderboard}>Leave</Button>
            </div>
            {leaderboard.leaderboard.length === 0 ? (
              <p className="muted">No one else at your school has joined yet.</p>
            ) : (
              <table className="table">
                <thead>
                  <tr><th scope="col" className="num">Place</th><th scope="col">Nickname</th><th scope="col" className="num">XP</th></tr>
                </thead>
                <tbody>
                  {leaderboard.leaderboard.map((row) => (
                    <tr key={row.rank} className={row.is_you ? 'is-current-row strong' : ''}>
                      <td className="num">{row.rank}</td>
                      <td>{row.display_name}{row.is_you ? ' (you)' : ''}</td>
                      <td className="num">{row.xp_points}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
      </section>
    </div>
  );
};

export default GamificationPage;

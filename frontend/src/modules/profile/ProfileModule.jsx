import React, { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { getUser, setUser } from '../../constants/auth';
import { seniorExamName } from '../../utils/examNames';
import LanguageSwitcher from '../../components/LanguageSwitcher';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { formatDate } from '../../utils/date';
import { Camera, Copy, LogOut, Pencil, X } from 'lucide-react';
import { initialsOf } from '../../components/common/AppHeader';
import Button from '../../components/ui/Button';

// A student's level only moves up, so earlier classes aren't offered.
const GRADES_BY_LEVEL = {
  primary: ['Primary 1', 'Primary 2', 'Primary 3', 'Primary 4', 'Primary 5', 'Primary 6'],
  jhs: ['JHS 1', 'JHS 2', 'JHS 3'],
  shs: ['SHS 1', 'SHS 2', 'SHS 3'],
};
const gradesFrom = (level) => {
  const levels = Object.keys(GRADES_BY_LEVEL);
  const from = Math.max(levels.indexOf(level), 0);
  return [...levels.slice(from).flatMap((l) => GRADES_BY_LEVEL[l]), 'University'];
};

const Fact = ({ label, children }) => (
  <div className="facts__row">
    <dt>{label}</dt>
    <dd>{children}</dd>
  </div>
);

const ProfileModule = ({ onLogout }) => {
  const { dyslexiaFont, setDyslexiaFont, textScale, setTextScale, textScales } = useAccessibility();
  const [user, setUserState] = useState(getUser());
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [formData, setFormData] = useState({});
  const [tempAvatar, setTempAvatar] = useState(null);
  const fileInputRef = useRef(null);
  const [notification, setNotification] = useState(null);
  const [stats, setStats] = useState({
    coursesCompleted: 0,
    totalLessons: 0,
    quizzesTaken: 0,
    quizAverage: 0,
    studyStreak: 0,
    xp: 0,
    badges: []
  });
  const [schoolInfo, setSchoolInfo] = useState(null);
  const [schoolFormMode, setSchoolFormMode] = useState(null); // null | 'create' | 'join'
  const [schoolFormValue, setSchoolFormValue] = useState('');
  const [schoolSaving, setSchoolSaving] = useState(false);
  const [guardianEmailValue, setGuardianEmailValue] = useState('');
  const [guardianEmailSaving, setGuardianEmailSaving] = useState(false);
  const [guardianPhoneValue, setGuardianPhoneValue] = useState('');
  const [guardianWhatsappOptIn, setGuardianWhatsappOptIn] = useState(false);
  const [guardianPhoneSaving, setGuardianPhoneSaving] = useState(false);

  useEffect(() => {
    fetchProfileData();
  }, []);

  const showNotification = (message, type = 'success') => {
    setNotification({ message, type });
    setTimeout(() => setNotification(null), 5000);
  };

  const fetchProfileData = async () => {
    setLoading(true);
    try {
      const profileRes = await api.get('/api/profile/me').catch(() => ({ data: null }));
      const profileData = profileRes.data || {};
      setProfile(profileData);
      setFormData(profileData);
      setGuardianEmailValue(profileData.guardian_email || '');
      setGuardianPhoneValue(profileData.guardian_phone || '');
      setGuardianWhatsappOptIn(!!profileData.guardian_whatsapp_opt_in);

      const statsRes = await api.get('/api/dashboard/statistics').catch(() => ({ data: {} }));
      setStats(prev => ({ ...prev, ...statsRes.data }));

      const schoolRes = await api.get('/api/school/me').catch(() => ({ data: { school: null, is_school_admin: false } }));
      setSchoolInfo(schoolRes.data);
    } catch (err) {
      console.error('Profile error:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleAvatarClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileSelect = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const validTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];
    if (!validTypes.includes(file.type)) {
      showNotification('Please upload a JPG, PNG, WebP, or GIF image.', 'error');
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      showNotification('Image must be less than 5MB.', 'error');
      return;
    }

    const reader = new FileReader();
    reader.onload = (event) => {
      setTempAvatar(event.target.result);
    };
    reader.readAsDataURL(file);

    await uploadAvatar(file);
  };

  const uploadAvatar = async (file) => {
    setUploading(true);
    setUploadProgress(0);

    const formData = new FormData();
    formData.append('avatar', file);

    try {
      const response = await api.post('/api/profile/avatar', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          const percentCompleted = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          setUploadProgress(percentCompleted);
        },
      });

      const avatarUrl = response.data.avatar_url;
      setProfile(prev => ({ ...prev, avatar_url: avatarUrl }));
      setTempAvatar(null);
      const updatedUser = { ...user, avatar_url: avatarUrl };
      setUser(updatedUser);
      setUserState(updatedUser);
      showNotification('Your photo is updated.');
    } catch (err) {
      console.error('Upload error:', err);
      showNotification('Could not upload the photo. Please try again.', 'error');
      setTempAvatar(null);
    } finally {
      setUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleRemoveAvatar = async () => {
    if (!confirm('Remove your profile photo?')) return;
    try {
      await api.delete('/api/profile/avatar');
      setProfile(prev => ({ ...prev, avatar_url: null }));
      const updatedUser = { ...user, avatar_url: null };
      setUser(updatedUser);
      setUserState(updatedUser);
      showNotification('Profile photo removed.');
    } catch (err) {
      console.error('Remove avatar error:', err);
      showNotification('Could not remove the photo.', 'error');
    }
  };

  const handleEdit = () => {
    setFormData(profile || {});
    setEditing(true);
  };

  const handleCancel = () => {
    setEditing(false);
    setFormData(profile || {});
    setTempAvatar(null);
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const response = await api.put('/api/profile/me', formData);
      setProfile(response.data.profile);
      const updatedUser = { ...user, ...formData, level: response.data.profile.level };
      setUser(updatedUser);
      setUserState(updatedUser);
      setEditing(false);
      showNotification('Your profile is saved.');
    } catch (err) {
      console.error('Save error:', err);
      showNotification(err.response?.data?.detail || 'Could not save your profile.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleArrayChange = (e, field) => {
    const values = e.target.value.split(',').map(s => s.trim()).filter(Boolean);
    setFormData({ ...formData, [field]: values });
  };

  const getAvatarUrl = () => {
    if (tempAvatar) return tempAvatar;
    if (profile?.avatar_url) return profile.avatar_url;
    return null;
  };

  // App.jsx's user state (and everything gated on user.is_school_admin, like
  // the nav item and the /school-admin route) is read from the cached
  // localStorage user object, not re-fetched on its own - creating/joining a
  // school changes that on the server, so the cache must be refreshed here
  // before the reload, or the new fields would never appear until the next
  // full login.
  const refreshCachedUser = async () => {
    const me = await api.get('/api/auth/me');
    setUser(me.data.user);
  };

  const handleSaveGuardianEmail = async () => {
    setGuardianEmailSaving(true);
    try {
      const response = await api.put('/api/profile/me', { guardian_email: guardianEmailValue.trim() || null });
      setProfile(response.data.profile);
      showNotification('Parent or guardian email saved.');
    } catch (err) {
      showNotification(err.response?.data?.detail || 'Could not save the email.', 'error');
    } finally {
      setGuardianEmailSaving(false);
    }
  };

  const handleSaveGuardianWhatsapp = async () => {
    setGuardianPhoneSaving(true);
    try {
      const response = await api.put('/api/profile/me', {
        guardian_phone: guardianPhoneValue.trim() || null,
        guardian_whatsapp_opt_in: guardianWhatsappOptIn,
      });
      setProfile(response.data.profile);
      showNotification('Guardian WhatsApp number saved.');
    } catch (err) {
      showNotification(err.response?.data?.detail || 'Could not save the WhatsApp number.', 'error');
    } finally {
      setGuardianPhoneSaving(false);
    }
  };

  const handleCreateSchool = async () => {
    if (!schoolFormValue.trim()) return;
    setSchoolSaving(true);
    try {
      await api.post('/api/school/create', { name: schoolFormValue.trim() });
      await refreshCachedUser();
      showNotification('Your school is set up. Reloading…', 'success');
      setTimeout(() => window.location.reload(), 1000);
    } catch (err) {
      showNotification(err.response?.data?.detail || 'Could not set up the school.', 'error');
      setSchoolSaving(false);
    }
  };

  const handleJoinSchool = async () => {
    if (!schoolFormValue.trim()) return;
    setSchoolSaving(true);
    try {
      await api.post('/api/school/join', { join_code: schoolFormValue.trim() });
      await refreshCachedUser();
      showNotification('You joined the school. Reloading…', 'success');
      setTimeout(() => window.location.reload(), 1000);
    } catch (err) {
      showNotification(err.response?.data?.detail || 'Could not join the school.', 'error');
      setSchoolSaving(false);
    }
  };

  const copySchoolCode = () => {
    if (!schoolInfo?.school?.join_code) return;
    navigator.clipboard?.writeText(schoolInfo.school.join_code);
    showNotification('Join code copied.');
  };

  if (loading) {
    return <div className="loading" role="status">Loading your profile…</div>;
  }

  const name = profile?.full_name || user?.full_name || 'Pupil';
  const account = profile?.email || user?.email || profile?.username || user?.username;
  const avatar = getAvatarUrl();
  const field = (id, label, input) => (
    <div className="field">
      <label className="field__label" htmlFor={id}>{label}</label>
      {input}
    </div>
  );

  return (
    <div className="page profile">
      {notification && (
        <div className={`note profile__notice${notification.type === 'error' ? ' profile__notice--error' : ''}`} role={notification.type === 'error' ? 'alert' : 'status'}>
          <span>{notification.message}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setNotification(null)} aria-label="Close message">
            <X size={18} aria-hidden="true" />
          </button>
        </div>
      )}

      <div className="profile__head">
        <button
          type="button"
          className="profile__avatar"
          onClick={handleAvatarClick}
          disabled={editing || uploading}
          aria-label={avatar ? 'Change your photo' : 'Add a photo'}
        >
          {avatar ? <img src={avatar} alt="" /> : <span aria-hidden="true">{initialsOf(name)}</span>}
        </button>
        <div className="profile__who">
          <h1>{name}</h1>
          <p className="muted small">
            {[account, profile?.grade, `member since ${formatDate(profile?.created_at, { fallback: 'recently' })}`].filter(Boolean).join(' · ')}
          </p>
          {uploading && <p className="muted small" role="status">Uploading {uploadProgress}%</p>}
          {!editing && (
            <div className="button-row">
              <Button variant="secondary" size="sm" icon={Pencil} onClick={handleEdit}>Edit profile</Button>
              <Button variant="ghost" size="sm" icon={Camera} onClick={handleAvatarClick} disabled={uploading}>
                {avatar ? 'Change photo' : 'Add photo'}
              </Button>
              {profile?.avatar_url && <Button variant="ghost" size="sm" onClick={handleRemoveAvatar}>Remove photo</Button>}
            </div>
          )}
        </div>
        <input ref={fileInputRef} type="file" accept="image/jpeg,image/png,image/webp,image/gif" onChange={handleFileSelect} hidden disabled={uploading} />
      </div>

      {editing ? (
        <form className="profile__form" onSubmit={(e) => { e.preventDefault(); handleSave(); }}>
          {field('p-name', 'Full name', <input id="p-name" className="form-input" name="full_name" value={formData.full_name || ''} onChange={handleChange} />)}
          {field('p-email', 'Email', <input id="p-email" className="form-input" name="email" value={formData.email || ''} onChange={handleChange} disabled />)}
          {field('p-school', 'School', <input id="p-school" className="form-input" name="school" value={formData.school || ''} onChange={handleChange} placeholder="Your school name" />)}
          {field('p-grade', 'Class', (
            <select id="p-grade" className="form-select" name="grade" value={formData.grade || ''} onChange={handleChange}>
              <option value="">Choose your class</option>
              {gradesFrom(profile?.level).map((grade) => <option key={grade} value={grade}>{grade}</option>)}
            </select>
          ))}
          {field('p-bio', 'About you', <textarea id="p-bio" className="form-textarea" name="bio" value={formData.bio || ''} onChange={handleChange} rows="3" />)}
          {field('p-phone', 'Phone number', <input id="p-phone" className="form-input" type="tel" name="phone" value={formData.phone || ''} onChange={handleChange} placeholder="+233 XX XXX XXXX" />)}
          {field('p-location', 'Town', <input id="p-location" className="form-input" name="location" value={formData.location || ''} onChange={handleChange} placeholder="Accra, Kumasi, …" />)}
          {field('p-interests', 'Interests (separate with commas)', <input id="p-interests" className="form-input" name="interests" value={formData.interests?.join(', ') || ''} onChange={(e) => handleArrayChange(e, 'interests')} placeholder="Engineering, Medicine, …" />)}
          {field('p-goals', 'Goals (separate with commas)', <input id="p-goals" className="form-input" name="goals" value={formData.goals?.join(', ') || ''} onChange={(e) => handleArrayChange(e, 'goals')} placeholder={`Pass ${seniorExamName(user?.country)}, …`} />)}
          <div className="button-row">
            <Button type="submit" className="stack-on-phone" disabled={saving}>{saving ? 'Saving…' : 'Save changes'}</Button>
            <Button variant="secondary" className="stack-on-phone" onClick={handleCancel}>Cancel</Button>
          </div>
        </form>
      ) : (
        <section aria-labelledby="profile-about">
          <h2 id="profile-about" className="section-title">About you</h2>
          <dl className="facts">
            <Fact label="Class">{profile?.grade || 'Not set'}</Fact>
            <Fact label="School">{schoolInfo?.school?.name || profile?.school || 'Not set'}</Fact>
            <Fact label="Courses finished">{stats.coursesCompleted || 0}</Fact>
            <Fact label="Lessons done">{stats.totalLessons || 0}</Fact>
            <Fact label="Quizzes">{stats.quizzesTaken || 0}{stats.quizzesTaken ? ` · average ${stats.quizAverage || 0}%` : ''}</Fact>
            <Fact label="Study streak">{stats.studyStreak || 0} days · {stats.xp || 0} XP</Fact>
            {profile?.phone && <Fact label="Phone">{profile.phone}</Fact>}
            {profile?.location && <Fact label="Town">{profile.location}</Fact>}
            {profile?.subjects?.length > 0 && <Fact label="Subjects">{profile.subjects.join(', ')}</Fact>}
            {profile?.interests?.length > 0 && <Fact label="Interests">{profile.interests.join(', ')}</Fact>}
            {profile?.goals?.length > 0 && <Fact label="Goals">{profile.goals.join(', ')}</Fact>}
            {profile?.bio && <Fact label="About">{profile.bio}</Fact>}
          </dl>
        </section>
      )}

      <section aria-labelledby="profile-school">
        <h2 id="profile-school" className="section-title">School</h2>
        {schoolInfo?.school ? (
          <>
            <dl className="facts">
              <Fact label="School">{schoolInfo.school.name}</Fact>
              <Fact label="Join code">
                <span className="join-code strong">{schoolInfo.school.join_code}</span>{' '}
                <Button variant="ghost" size="sm" icon={Copy} onClick={copySchoolCode} aria-label={`Copy join code ${schoolInfo.school.join_code}`}>Copy</Button>
              </Fact>
            </dl>
            {schoolInfo.is_school_admin && (
              <Link to="/school-admin" className="btn btn-primary stack-on-phone">Open school dashboard</Link>
            )}
          </>
        ) : (
          <>
            <p className="muted">You&apos;re not linked to a school yet.</p>
            <div className="button-row">
              <Button variant="secondary" aria-pressed={schoolFormMode === 'join'} onClick={() => { setSchoolFormMode('join'); setSchoolFormValue(''); }}>Join a school</Button>
              <Button variant="secondary" aria-pressed={schoolFormMode === 'create'} onClick={() => { setSchoolFormMode('create'); setSchoolFormValue(''); }}>Set up a school</Button>
            </div>
            {schoolFormMode && (
              <form
                className="inline-form profile__school-form"
                onSubmit={(e) => { e.preventDefault(); (schoolFormMode === 'join' ? handleJoinSchool : handleCreateSchool)(); }}
              >
                {field('p-school-value', schoolFormMode === 'join' ? 'Join code' : 'School name', (
                  <input id="p-school-value" className="form-input" value={schoolFormValue} onChange={(e) => setSchoolFormValue(e.target.value)} />
                ))}
                <Button type="submit" disabled={schoolSaving || !schoolFormValue.trim()}>
                  {schoolFormMode === 'join' ? (schoolSaving ? 'Joining…' : 'Join') : (schoolSaving ? 'Setting up…' : 'Set up')}
                </Button>
              </form>
            )}
          </>
        )}
      </section>

      <section aria-labelledby="profile-guardian">
        <h2 id="profile-guardian" className="section-title">Parent or guardian</h2>
        <form className="inline-form" onSubmit={(e) => { e.preventDefault(); handleSaveGuardianEmail(); }}>
          {field('p-guardian-email', 'Email', (
            <input id="p-guardian-email" className="form-input" type="email" value={guardianEmailValue} onChange={(e) => setGuardianEmailValue(e.target.value)} placeholder="parent@email.com" />
          ))}
          <Button type="submit" variant="secondary" disabled={guardianEmailSaving}>{guardianEmailSaving ? 'Saving…' : 'Save email'}</Button>
        </form>
        <p className="muted small">
          Consent given: {profile?.consent_given_at ? formatDate(profile.consent_given_at) : 'not recorded (your account is older than consent tracking)'}
          {profile?.consent_version && ` · version ${profile.consent_version}`} · <Link to="/privacy">Privacy policy</Link>
        </p>

        <form className="profile__whatsapp" onSubmit={(e) => { e.preventDefault(); handleSaveGuardianWhatsapp(); }}>
          {field('p-guardian-phone', 'WhatsApp number for study updates', (
            <input id="p-guardian-phone" className="form-input" type="tel" value={guardianPhoneValue} onChange={(e) => setGuardianPhoneValue(e.target.value)} placeholder="+233241234567" />
          ))}
          <label className="check">
            <input type="checkbox" checked={guardianWhatsappOptIn} onChange={(e) => setGuardianWhatsappOptIn(e.target.checked)} />
            <span>My guardian has agreed to receive a periodic WhatsApp study update at this number.</span>
          </label>
          <Button type="submit" variant="secondary" className="stack-on-phone" disabled={guardianPhoneSaving}>{guardianPhoneSaving ? 'Saving…' : 'Save WhatsApp number'}</Button>
        </form>
      </section>

      <section aria-labelledby="profile-reading">
        <h2 id="profile-reading" className="section-title">Reading and language</h2>
        <label className="check">
          <input type="checkbox" checked={dyslexiaFont} onChange={(e) => setDyslexiaFont(e.target.checked)} />
          <span>Use a dyslexia-friendly font</span>
        </label>
        <p className="field__label profile__label">Text size</p>
        <div className="segmented" role="group" aria-label="Text size">
          {textScales.map((scale) => (
            <button key={scale} type="button" className="segmented__item" aria-pressed={textScale === scale} onClick={() => setTextScale(scale)}>
              {scale.charAt(0).toUpperCase() + scale.slice(1)}
            </button>
          ))}
        </div>
        <p className="field__label profile__label">Language</p>
        <LanguageSwitcher />
      </section>

      {onLogout && (
        <section aria-label="Sign out" className="profile__signout">
          <Button variant="secondary" className="stack-on-phone" icon={LogOut} onClick={onLogout}>Sign out</Button>
        </section>
      )}
    </div>
  );
};

export default ProfileModule;

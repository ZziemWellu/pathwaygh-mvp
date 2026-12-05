import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import api from '../../services/api';
import AdminExerciseEditor from './AdminExerciseEditor';
import Button from '../../components/ui/Button';

// The syllabus map (data/syllabus/<country>.json) as dropdown groups: one group per
// strand, which is the lesson's unit, e.g. "JHS 3 · Mathematics · Number".
const topicGroups = (syllabus) =>
  (syllabus?.levels || []).flatMap((level) =>
    level.subjects.flatMap((subject) =>
      subject.strands.map((strand) => ({
        label: `${level.name} · ${subject.name} · ${strand.name}`,
        topics: strand.topics.map((topic) => ({ id: topic.id, name: topic.name })),
      }))
    )
  );

const AdminLessonEditor = () => {
  const { lessonId } = useParams();
  const [lesson, setLesson] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [groups, setGroups] = useState([]);

  // The map for the lesson's course country (data/syllabus/<country>.json).
  const country = lesson?.course_country || 'GH';
  useEffect(() => {
    api.get('/api/content/syllabus', { params: { country } }).then((r) => setGroups(topicGroups(r.data))).catch(() => setGroups([]));
  }, [country]);

  useEffect(() => {
    fetchLesson();
  }, [lessonId]);

  const fetchLesson = async () => {
    setLoading(true);
    try {
      const response = await api.get(`/api/admin/lessons/${lessonId}`);
      setLesson(response.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.put(`/api/admin/lessons/${lessonId}`, {
        course_id: lesson.course_id,
        slug: lesson.slug,
        title: lesson.title,
        description: lesson.description,
        lesson_type: lesson.lesson_type,
        order_index: lesson.order_index,
        is_free_preview: lesson.is_free_preview,
        duration_minutes: lesson.duration_minutes,
        video_url: lesson.video_url,
        video_provider: lesson.video_provider,
        content: lesson.content,
        syllabus_topic: lesson.syllabus_topic || null,
      });
      alert('Saved.');
    } catch (err) {
      alert('Failed to save lesson.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div style={{ textAlign: 'center', padding: '40px' }}>Loading...</div>;
  if (!lesson) return <div style={{ textAlign: 'center', padding: '40px' }}>Lesson not found.</div>;

  return (
    <div style={{ maxWidth: '1000px', margin: '0 auto', padding: '20px' }}>
      <Link to={`/admin/courses/${lesson.course_id}`} style={{ color: 'var(--primary)', fontSize: '0.9375rem' }}>← Back to course</Link>

      <div className="card" style={{ padding: '18px', margin: '16px 0', display: 'flex', flexDirection: 'column', gap: '10px' }}>
        <label style={labelStyle}>Title</label>
        <input value={lesson.title} onChange={(e) => setLesson({ ...lesson, title: e.target.value })} style={inputStyle} />

        <label style={labelStyle}>Description</label>
        <textarea value={lesson.description || ''} onChange={(e) => setLesson({ ...lesson, description: e.target.value })} style={{ ...inputStyle, minHeight: '50px' }} />

        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          <div>
            <label style={labelStyle}>Type</label><br />
            <select value={lesson.lesson_type} onChange={(e) => setLesson({ ...lesson, lesson_type: e.target.value })} style={inputStyle}>
              <option value="video">Video</option>
              <option value="text">Text</option>
              <option value="quiz">Quiz</option>
            </select>
          </div>
          <div>
            <label style={labelStyle}>Duration (minutes)</label><br />
            <input type="number" value={lesson.duration_minutes || ''} onChange={(e) => setLesson({ ...lesson, duration_minutes: e.target.value ? Number(e.target.value) : null })} style={inputStyle} />
          </div>
          <div style={{ display: 'flex', alignItems: 'flex-end', paddingBottom: '10px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.9375rem' }}>
              <input type="checkbox" checked={lesson.is_free_preview} onChange={(e) => setLesson({ ...lesson, is_free_preview: e.target.checked })} />
              Free preview
            </label>
          </div>
        </div>

        <label htmlFor="lesson-syllabus-topic" style={labelStyle}>Syllabus topic</label>
        <select
          id="lesson-syllabus-topic"
          value={lesson.syllabus_topic || ''}
          onChange={(e) => setLesson({ ...lesson, syllabus_topic: e.target.value || null })}
          style={inputStyle}
        >
          <option value="">None</option>
          {lesson.syllabus_topic && !groups.some((g) => g.topics.some((t) => t.id === lesson.syllabus_topic)) && (
            <option value={lesson.syllabus_topic}>{lesson.syllabus_topic}</option>
          )}
          {groups.map((group) => (
            <optgroup key={group.label} label={group.label}>
              {group.topics.map((topic) => (
                <option key={topic.id} value={topic.id}>{topic.name}</option>
              ))}
            </optgroup>
          ))}
        </select>
        <p style={{ margin: 0, fontSize: '0.875rem', color: 'var(--text-muted)' }}>Its strand is the lesson&apos;s unit. A school can open a unit for a class.</p>

        {lesson.lesson_type === 'video' && (
          <>
            <label style={labelStyle}>Video URL (YouTube or Vimeo)</label>
            <input
              value={lesson.video_url || ''}
              onChange={(e) => setLesson({ ...lesson, video_url: e.target.value })}
              placeholder="https://youtu.be/..."
              style={inputStyle}
            />
          </>
        )}

        {lesson.lesson_type === 'text' && (
          <>
            <label style={labelStyle}>Content (Markdown)</label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
              <textarea
                value={lesson.content || ''}
                onChange={(e) => setLesson({ ...lesson, content: e.target.value })}
                style={{ ...inputStyle, minHeight: '300px', fontFamily: 'monospace', fontSize: '0.9375rem' }}
                placeholder="## Heading\n\nWrite lesson content in Markdown..."
              />
              <div style={{ border: '1px solid var(--border)', borderRadius: '8px', padding: '12px', overflowY: 'auto', maxHeight: '300px', background: 'var(--surface-muted)' }}>
                <ReactMarkdown>{lesson.content || '*Preview will appear here*'}</ReactMarkdown>
              </div>
            </div>
          </>
        )}

        <Button onClick={handleSave} disabled={saving}>
          {saving ? 'Saving...' : 'Save Lesson'}
        </Button>
      </div>

      <div className="card" style={{ padding: '18px' }}>
        <AdminExerciseEditor lessonId={lessonId} exercises={lesson.exercises} onChange={fetchLesson} />
      </div>
    </div>
  );
};

const inputStyle = { padding: '10px 12px', border: '1px solid var(--border)', borderRadius: '8px', fontSize: '0.9375rem', fontFamily: 'inherit', width: '100%' };
const labelStyle = { fontSize: '0.875rem', fontWeight: 'bold', color: 'var(--text-muted)' };

export default AdminLessonEditor;

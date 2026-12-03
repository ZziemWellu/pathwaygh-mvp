import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ClipboardCheckIcon } from 'lucide-react';
import api from '../../services/api';
import Button from '../../components/ui/Button';
import { lessonStatusLabel, statusBadgeStyle } from './lessonStatus';

// Shown under a lesson: the lesson's assignment, which has to be passed
// (70%) before the next lesson opens. The server says where the pupil stands.
const AssignmentCard = ({ courseId, lessonId, watched }) => {
  const navigate = useNavigate();
  const [info, setInfo] = useState(null);

  useEffect(() => {
    let cancelled = false;
    api
      .get(`/api/learn/lessons/${lessonId}/assignment`)
      .then((response) => !cancelled && setInfo(response.data))
      .catch(() => !cancelled && setInfo(null));
    return () => {
      cancelled = true;
    };
  }, [lessonId, watched]);

  if (!info) return null;

  if (info.no_assignment) {
    return (
      <div className="card" style={cardStyle} data-testid="assignment-card">
        <p style={{ margin: 0, color: 'var(--text-muted)' }}>No assignment yet.</p>
      </div>
    );
  }

  const goToAssignment = () => navigate(`/learn/${courseId}/lessons/${lessonId}/assignment`);
  const resumable = Boolean(info.in_progress);
  const needsWatching = info.blocked?.code === 'not_watched';
  // Done before assignments started: it stays open, but isn't counted as
  // passed. The assignment is optional and counts the lesson.
  const optional = Boolean(info.opened_before_assignments);
  const label = lessonStatusLabel({ ...info, status: info.passed ? 'passed' : info.status });
  const againLabel = optional ? 'Take the assignment' : 'Do the assignment again';
  const next = info.next_lesson;

  return (
    <div className="card" style={cardStyle} data-testid="assignment-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
        <h3 style={{ margin: 0, fontSize: '1.0625rem' }}>
          <ClipboardCheckIcon className="icon-inline" size="1em" aria-hidden="true" /> Assignment
        </h3>
        {label && <span style={statusBadgeStyle(info.passed ? 'passed' : info.status, info)}>{label}</span>}
      </div>
      <p style={{ margin: '8px 0 12px', color: 'var(--text-muted)' }} data-testid={optional ? 'optional-assignment' : undefined}>
        {optional
          ? 'Take the assignment to count this lesson.'
          : info.passed
            ? `You passed this lesson${info.best_score !== null && info.best_score !== undefined ? ` · best score ${info.best_score}%` : ''}. You can do it again for practice.`
            : `${info.questions_per_attempt} questions. Get ${info.pass_mark}% or more to open the next lesson.`}
      </p>
      {!info.passed && info.attempts > 0 && (
        <p style={{ margin: '0 0 12px', fontSize: '0.9375rem', fontWeight: 600, color: 'var(--warning-strong)' }}>
          Not passed yet · best score {info.best_score ?? 0}% · you need {info.pass_mark}%
        </p>
      )}
      {info.test_out && !info.passed && !resumable && (
        <p style={{ margin: '0 0 12px', fontSize: '0.9375rem' }}>You can take the assignment before you watch. If you pass, the lesson counts as done.</p>
      )}
      {needsWatching && !info.passed && (
        <p style={{ margin: '0 0 12px', fontSize: '0.9375rem' }}>{info.blocked.message}</p>
      )}
      {info.stuck && !info.passed && (
        <p style={{ margin: '0 0 12px', fontSize: '0.9375rem' }}>Your teacher can see this is hard for you and can help.</p>
      )}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
        {info.test_out && !info.passed && !resumable && (
          <Button variant="secondary" onClick={goToAssignment}>Test out: take the assignment now</Button>
        )}
        {!info.test_out && (
          <Button onClick={goToAssignment} disabled={needsWatching && !resumable && !info.passed} data-testid="start-assignment">
            {resumable ? 'Continue assignment' : info.passed ? againLabel : `Start assignment · ${info.questions_per_attempt} questions`}
          </Button>
        )}
        {info.test_out && resumable && <Button onClick={goToAssignment}>Continue assignment</Button>}
        {info.passed && next?.open && (
          <Link to={`/learn/${courseId}/lessons/${next.id}`} className="btn btn-secondary" data-testid="next-lesson-link">
            Next lesson: {next.title}
          </Link>
        )}
      </div>
    </div>
  );
};

const cardStyle = { marginTop: '24px', padding: '20px' };

export default AssignmentCard;

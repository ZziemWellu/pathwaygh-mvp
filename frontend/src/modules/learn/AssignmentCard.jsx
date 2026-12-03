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
  const label = lessonStatusLabel(info);
  const resumable = Boolean(info.in_progress);
  const needsWatching = info.blocked?.code === 'not_watched';

  return (
    <div className="card" style={cardStyle} data-testid="assignment-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
        <h3 style={{ margin: 0, fontSize: '1.0625rem' }}>
          <ClipboardCheckIcon className="icon-inline" size="1em" aria-hidden="true" /> Assignment
        </h3>
        {label && <span style={statusBadgeStyle(info.status)}>{label}</span>}
      </div>
      <p style={{ margin: '8px 0 12px', color: 'var(--text-muted)' }}>
        {info.passed
          ? 'You passed this assignment. You can do it again for practice.'
          : `${info.questions_per_attempt} questions. Get ${info.pass_mark}% or more to open the next lesson.`}
      </p>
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
            {resumable ? 'Continue assignment' : info.passed ? 'Do the assignment again' : 'Start assignment'}
          </Button>
        )}
        {info.test_out && resumable && <Button onClick={goToAssignment}>Continue assignment</Button>}
        {info.passed && info.next_lesson?.open && (
          <Link to={`/learn/${courseId}/lessons/${info.next_lesson.id}`} className="btn btn-secondary">
            Next lesson: {info.next_lesson.title}
          </Link>
        )}
      </div>
    </div>
  );
};

const cardStyle = { marginTop: '24px', padding: '20px' };

export default AssignmentCard;

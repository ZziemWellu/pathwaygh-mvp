import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import api, { extractData } from '../../services/api';
import { getUser } from '../../constants/auth';
import { practiceLabel } from '../../utils/examNames';
import { useGamificationNotify } from '../../contexts/GamificationNotifyContext';
import { RotateCcw, Timer, X } from 'lucide-react';
import AIBonusQuestion from './AIBonusQuestion';
import './Practice.css';
import { formatDate } from '../../utils/date';
import ReportProblem from '../../components/common/ReportProblem';
import AskTutorButton from '../../components/ai/AskTutorButton';
import Button from '../../components/ui/Button';

const PracticeModule = () => {
  const { notify } = useGamificationNotify();
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [quiz, setQuiz] = useState(null);
  const [quizAnswers, setQuizAnswers] = useState({});
  const [quizResults, setQuizResults] = useState(null);
  const [currentQuestion, setCurrentQuestion] = useState(0);
  const [quizHistory, setQuizHistory] = useState([]);
  // One view at a time (tabs): 'subjects' | 'history' | 'stats'.
  const [view, setView] = useState('subjects');
  const [searchParams, setSearchParams] = useSearchParams();
  const [quizLabel, setQuizLabel] = useState('Quiz');
  const [statistics, setStatistics] = useState(null);
  const [timeSpent, setTimeSpent] = useState(0);
  const [timerInterval, setTimerInterval] = useState(null);
  
  const user = getUser();

  useEffect(() => {
    fetchSubjects();
    fetchQuizHistory();
    fetchStatistics();
    // Home's "Quick quiz" links here with ?quick=1: start the mixed quiz
    // straight away, and drop the flag so a refresh doesn't restart it.
    if (searchParams.get('quick') === '1') {
      setSearchParams({}, { replace: true });
      startQuiz();
    }
    return () => {
      if (timerInterval) clearInterval(timerInterval);
    };
  }, []);

  const fetchSubjects = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.get('/api/practice/subjects');
      const data = response.data;
      let subjectData = [];
      if (Array.isArray(data)) subjectData = data;
      else if (data.subjects && Array.isArray(data.subjects)) subjectData = data.subjects;
      else if (data.data && Array.isArray(data.data)) subjectData = data.data;
      setSubjects(subjectData);
    } catch (err) {
      console.error('Practice error:', err);
      setError(err.message || 'Failed to load subjects');
    } finally {
      setLoading(false);
    }
  };

  const fetchQuizHistory = async () => {
    try {
      const response = await api.get('/api/practice/history').catch(() => ({ data: { history: [] } }));
      setQuizHistory(response.data?.history || []);
    } catch (err) {
      console.error('Quiz history error:', err);
    }
  };

  const fetchStatistics = async () => {
    try {
      const response = await api.get('/api/practice/statistics').catch(() => ({ data: {} }));
      setStatistics(response.data);
    } catch (err) {
      console.error('Statistics error:', err);
    }
  };

  // No subjectId = a mixed quick quiz across all of the student's subjects.
  const startQuiz = async (subjectId) => {
    setQuizLabel(subjectId ? subjects.find((s) => s.id === subjectId)?.name || 'Quiz' : 'Quick quiz');
    setQuiz(null);
    setQuizResults(null);
    setQuizAnswers({});
    setCurrentQuestion(0);
    setTimeSpent(0);
    
    if (timerInterval) clearInterval(timerInterval);
    
    try {
      const response = await api.post('/api/practice/quiz/start', {
        subject_id: subjectId,
        user_id: user?.id || 'test_user',
        question_count: 5
      });
      setQuiz(response.data);
      
      const interval = setInterval(() => {
        setTimeSpent(prev => prev + 1);
      }, 1000);
      setTimerInterval(interval);
    } catch (err) {
      console.error('Quiz start error:', err);
      setError(err.message || 'Failed to start quiz');
    }
  };

  const submitQuiz = async () => {
    if (timerInterval) {
      clearInterval(timerInterval);
      setTimerInterval(null);
    }
    
    try {
      const response = await api.post('/api/practice/quiz/submit', {
        quiz_id: quiz?.id,
        answers: quizAnswers,
        user_id: user?.id || 'test_user',
        time_spent: timeSpent
      });
      setQuizResults(response.data);
      notify(response.data.gamification);
      await fetchQuizHistory();
      await fetchStatistics();
    } catch (err) {
      console.error('Quiz submit error:', err);
      setError(err.message || 'Failed to submit quiz');
    }
  };

  const handleAnswer = (questionIndex, answer) => {
    setQuizAnswers(prev => ({ ...prev, [questionIndex]: answer }));
  };

  const resetQuiz = () => {
    if (timerInterval) {
      clearInterval(timerInterval);
      setTimerInterval(null);
    }
    setQuiz(null);
    setQuizResults(null);
    setQuizAnswers({});
    setCurrentQuestion(0);
    setTimeSpent(0);
  };

  // Plain words for the result; the score itself says the rest.
  const getScoreMessage = (score) => {
    if (score >= 80) return 'You know this well.';
    if (score >= 60) return 'Most of these were right. Practise again to make it stick.';
    if (score >= 40) return 'Some of these were right. Go over the ones you missed and try again.';
    return 'This topic needs more practice. Try again, or ask the tutor for a hint.';
  };

  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  if (loading) {
    return (
      <div className="page">
        <h1>Practice</h1>
        <div className="loading" role="status">Loading subjects…</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="page">
        <h1>Practice</h1>
        <p role="alert" className="error-text">{error}</p>
        <Button variant="secondary" onClick={fetchSubjects}>Try again</Button>
      </div>
    );
  }

  if (quiz) {
    const questions = quiz.questions || [];
    const totalQuestions = questions.length;
    const currentQ = questions[currentQuestion];
    const answeredCount = Object.keys(quizAnswers).length;

    if (quizResults) {
      const score = quizResults.score || 0;
      const good = score >= 70;

      return (
        <div className="page result">
          <h1>{quizLabel}: your result</h1>
          <div className={`score-circle ${good ? 'is-passed' : 'is-not-passed'}`} aria-hidden="true">
            <span className="score-circle__value">{score}%</span>
          </div>
          <p className="result__verdict">{getScoreMessage(score)}</p>
          <ul className="rows practice-result">
            <li className="row practice-result__row"><span className="text-action strong">✓ Right</span><span>{quizResults.correct || 0} of {totalQuestions}</span></li>
            <li className="row practice-result__row"><span className="text-not-passed strong">✗ Wrong</span><span>{quizResults.incorrect || 0} of {totalQuestions}</span></li>
            <li className="row practice-result__row"><span className="muted">Time</span><span>{formatTime(quizResults.time_spent || 0)}</span></li>
          </ul>
          <div className="button-row">
            <Button className="stack-on-phone" icon={RotateCcw} onClick={resetQuiz}>Practise again</Button>
            <Button className="stack-on-phone" variant="secondary" onClick={() => { resetQuiz(); setView('stats'); }}>See your stats</Button>
          </div>
        </div>
      );
    }

    return (
      <div className="page practice-quiz">
        <div className="assignment-head">
          <div>
            <h1 className="assignment-head__title">{quizLabel}</h1>
            <p className="muted small">{answeredCount} of {totalQuestions} answered · <Timer size={14} className="icon-inline" aria-hidden="true" /> {formatTime(timeSpent)}</p>
          </div>
          <Button variant="ghost" size="sm" icon={X} onClick={resetQuiz}>Stop</Button>
        </div>

        <div className="q-progress">
          <span className="muted small">Question {currentQuestion + 1} of {totalQuestions}</span>
          <div className="q-progress__bar" aria-hidden="true">
            {questions.map((q, i) => <span key={i} className={i <= currentQuestion ? 'is-done' : ''} />)}
          </div>
        </div>

        {currentQ && (
          <>
            <fieldset className="question">
              <legend className="question__text">{currentQ.question}</legend>
              {currentQ.review_status === 'pending_review' && (
                <p className="note">A teacher hasn&apos;t checked this new question yet. If something looks wrong, ask your teacher.</p>
              )}
              <div className="options">
                {currentQ.options?.map((option, i) => {
                  const chosen = quizAnswers[currentQuestion] === option;
                  return (
                    <label key={i} className={`option${chosen ? ' is-selected' : ''}`}>
                      <input
                        type="radio"
                        name={`practice-q-${currentQuestion}`}
                        checked={chosen}
                        onChange={() => handleAnswer(currentQuestion, option)}
                      />
                      <span>{option}</span>
                    </label>
                  );
                })}
              </div>
            </fieldset>
            {currentQ.difficulty && <p className="subtle small practice-quiz__difficulty">Difficulty: {String(currentQ.difficulty).toLowerCase()}</p>}

            <div className="sticky-footer">
              {currentQuestion === totalQuestions - 1 ? (
                <Button block onClick={submitQuiz}>Hand in</Button>
              ) : (
                <Button block onClick={() => setCurrentQuestion((prev) => Math.min(totalQuestions - 1, prev + 1))}>Next question</Button>
              )}
              {currentQuestion > 0 && (
                <Button block variant="ghost" onClick={() => setCurrentQuestion((prev) => Math.max(0, prev - 1))}>Previous question</Button>
              )}
              {currentQ.id && (
                /* key: a new question starts a new tutor conversation. */
                <AskTutorButton key={currentQ.id} block context={{ subjectId: currentQ.subject_id, questionId: currentQ.id }} />
              )}
            </div>
            {currentQ.id && <ReportProblem key={currentQ.id} itemType="question" itemId={currentQ.id} />}
          </>
        )}
      </div>
    );
  }

  return (
    <div className="page">
      <h1>Practice</h1>
      <p className="muted">{practiceLabel(getUser()?.level, getUser()?.country)} · {subjects.length} subjects</p>

      <div role="tablist" aria-label="Practice views" className="segmented practice-tabs">
        {[['subjects', 'Subjects'], ['history', 'History'], ['stats', 'Stats']].map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            id={`practice-tab-${id}`}
            aria-selected={view === id}
            aria-controls="practice-panel"
            className="segmented__item"
            onClick={() => setView(id)}
          >
            {label}
          </button>
        ))}
      </div>

      <div id="practice-panel" role="tabpanel" aria-labelledby={`practice-tab-${view}`}>
        {view === 'subjects' && (
          <>
            <section className="frame home-block" aria-labelledby="quick-quiz-title">
              <h2 id="quick-quiz-title" className="home-block__title">Quick quiz</h2>
              <p className="muted">5 mixed questions from all your subjects · about 5 min</p>
              <Button block onClick={() => startQuiz()}>Start quick quiz</Button>
            </section>

            <h2 className="section-title">Your subjects</h2>
            {subjects.length === 0 ? (
              <p className="note">No practice subjects yet.</p>
            ) : (
              <ul className="rows">
                {subjects.map((subject) => {
                  const topics = (subject.topics || []).map((topic) => (typeof topic === 'string' ? topic : topic.name)).filter(Boolean);
                  const mastery = subject.mastery;
                  return (
                    <li key={subject.id} className="practice-subject">
                      <span className="row__main">
                        <span className="row__title">{subject.name}</span>
                        <span className="row__meta">{[...topics.slice(0, 3), `${subject.question_count || 0} questions`].join(' · ')}</span>
                        <span className="row__meta">{mastery == null ? 'Not started' : `${mastery}% mastery`}</span>
                        <span
                          className="bar practice-subject__bar"
                          role="progressbar"
                          aria-label={`${subject.name} mastery`}
                          aria-valuenow={mastery ?? 0}
                          aria-valuemin={0}
                          aria-valuemax={100}
                        >
                          <span className="bar__fill" style={{ width: `${mastery ?? 0}%` }} />
                        </span>
                      </span>
                      <Button size="sm" variant="secondary" onClick={() => startQuiz(subject.id)} aria-label={`Start ${subject.name} quiz`}>
                        {mastery == null ? 'Start' : 'Practise'}
                      </Button>
                    </li>
                  );
                })}
              </ul>
            )}

            <AIBonusQuestion />
          </>
        )}

        {view === 'stats' && (
          statistics?.total_quizzes > 0 ? (
            <>
              <table className="table practice-stats">
                <caption className="visually-hidden">Your practice so far</caption>
                <tbody>
                  <tr><th scope="row">Quizzes</th><td className="num">{statistics.total_quizzes || 0}</td></tr>
                  <tr><th scope="row">Average score</th><td className="num">{statistics.average_score || 0}%</td></tr>
                  <tr><th scope="row">Best score</th><td className="num">{statistics.best_score || 0}%</td></tr>
                  <tr><th scope="row">Questions right</th><td className="num">{statistics.accuracy || 0}%</td></tr>
                </tbody>
              </table>

              {statistics.topic_mastery && statistics.topic_mastery.length > 0 && (
                <section aria-labelledby="topic-mastery">
                  <h2 id="topic-mastery" className="section-title">Your topics</h2>
                  <ul className="rows">
                    {statistics.topic_mastery.map((topic) => {
                      const pct = Math.round(topic.mastery_probability * 100);
                      return (
                        <li key={`${topic.subject_id}-${topic.topic_id}`} className="practice-topic">
                          <span className="practice-topic__line">
                            <span>{topic.topic_name}</span>
                            <span className={pct < 50 ? 'text-not-passed' : 'muted'}>{pct}%</span>
                          </span>
                          <span className="bar" aria-hidden="true">
                            <span className={`bar__fill${pct < 50 ? ' bar__fill--low' : ''}`} style={{ width: `${pct}%` }} />
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                  <p className="muted small">Practice quizzes give you more questions from your weaker topics.</p>
                </section>
              )}
            </>
          ) : (
            <p className="note">No statistics yet. Finish a quiz to see them.</p>
          )
        )}

        {view === 'history' && (
          quizHistory.length === 0 ? (
            <p className="note">No quiz attempts yet. Start with the quick quiz.</p>
          ) : (
            <ul className="rows">
              {quizHistory.slice().reverse().map((attempt, i) => (
                <li key={i} className="practice-history">
                  <span className="row__main">
                    <span className="row__title">{attempt.subject || 'Quick quiz'}</span>
                    <span className="row__meta">{formatDate(attempt.date, { fallback: 'Recently' })} · {attempt.correct || 0} of {attempt.total || 0} right</span>
                  </span>
                  <span className={`strong ${(attempt.score || 0) >= 70 ? 'text-action' : 'text-not-passed'}`}>{attempt.score || 0}%</span>
                </li>
              ))}
            </ul>
          )
        )}
      </div>
    </div>
  );
};

export default PracticeModule;

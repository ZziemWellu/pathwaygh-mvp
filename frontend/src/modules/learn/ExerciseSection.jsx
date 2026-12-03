import React, { useState } from 'react';
import api from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import Button from '../../components/ui/Button';

const ExerciseSection = ({ lessonId, exercises, bestScore }) => {
  const { t } = useLanguage();
  const [answers, setAnswers] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const selectAnswer = (exerciseId, optionIndex) => {
    if (result) return; // lock after grading, use "Try Again" to reset
    setAnswers((prev) => ({ ...prev, [exerciseId]: optionIndex }));
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const response = await api.post(`/api/learn/lessons/${lessonId}/exercises/submit`, { answers });
      setResult(response.data);
    } catch (err) {
      console.error('Exercise submit error:', err);
      setError(t('learnSubmitFailed'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = () => {
    setResult(null);
    setAnswers({});
  };

  const resultsById = result ? Object.fromEntries(result.results.map((r) => [r.exercise_id, r])) : {};
  const allAnswered = exercises.every((ex) => answers[ex.id] !== undefined);

  return (
    <section className="exercises" aria-labelledby="exercises-title">
      <div className="exercises__head">
        <h2 id="exercises-title" className="section-title">{t('learnPracticeExercises')}</h2>
        {bestScore !== null && bestScore !== undefined && !result && (
          <span className="text-action small strong">{t('learnBestScore').replace('{pct}', bestScore)}</span>
        )}
      </div>

      {result && (
        <p className={`note strong ${result.score >= 70 ? 'text-action' : 'text-not-passed'}`} role="status">
          {result.score}% · {t('learnCorrectCount').replace('{correct}', result.correct_count).replace('{total}', result.total_questions)}
        </p>
      )}

      {exercises.map((exercise, qi) => {
        const graded = resultsById[exercise.id];
        return (
          <fieldset key={exercise.id} className="question exercises__question">
            <legend className="exercises__text">{qi + 1}. {exercise.question}</legend>
            <div className="options">
              {exercise.options.map((option, oi) => {
                const isSelected = answers[exercise.id] === oi;
                const right = graded && oi === graded.correct_index;
                const wrong = graded && oi === graded.selected && !graded.is_correct;
                const state = right ? ' is-correct' : wrong ? ' is-wrong' : !graded && isSelected ? ' is-selected' : '';
                return (
                  <button
                    key={oi}
                    type="button"
                    className={`option${state}`}
                    aria-pressed={!graded ? isSelected : undefined}
                    data-testid={`exercise-${exercise.id}-option-${oi}`}
                    onClick={() => selectAnswer(exercise.id, oi)}
                    disabled={!!result}
                  >
                    <span className="option__label">{option}</span>
                    {right && <span className="text-action small strong">✓ Correct</span>}
                    {wrong && <span className="text-not-passed small strong">✗ Wrong</span>}
                  </button>
                );
              })}
            </div>
            {graded?.explanation && <p className="box exercises__explanation">{graded.explanation}</p>}
          </fieldset>
        );
      })}

      {error && <p role="alert" className="error-text">{error}</p>}

      {result ? (
        <Button variant="secondary" onClick={handleRetry}>
          {t('learnTryAgain')}
        </Button>
      ) : (
        <Button data-testid="submit-exercises" onClick={handleSubmit} disabled={!allAnswered || submitting}>
          {submitting ? t('learnGrading') : t('learnSubmitAnswers')}
        </Button>
      )}
    </section>
  );
};

export default ExerciseSection;

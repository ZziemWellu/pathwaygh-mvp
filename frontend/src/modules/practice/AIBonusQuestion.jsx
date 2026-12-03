import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import Button from '../../components/ui/Button';
import { useAiQuestionsOff } from '../../components/ai/aiStatus';

// On-demand, AI-generated bonus Mathematics practice - separate from the
// tracked/adaptive quiz flow above (see backend/modules/ai_questions/
// generator.py for why: an AI-generated question isn't fed into mastery
// tracking, since its difficulty hasn't been human-calibrated the way
// the curated question bank has been). The full answer comes back in one
// response (nothing to "submit" server-side), so choosing an option just
// reveals whether it matches - selection is a self-check, not a graded
// attempt.
const AIBonusQuestion = () => {
  const off = useAiQuestionsOff();
  const [difficulty, setDifficulty] = useState('medium');
  const [topic, setTopic] = useState('');
  const [question, setQuestion] = useState(null);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const generate = async () => {
    setLoading(true);
    setError(null);
    setQuestion(null);
    setSelected(null);
    try {
      const response = await api.post('/api/ai-questions/generate', {
        topic: topic.trim() || undefined,
        difficulty,
      });
      setQuestion(response.data.question);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not make a question right now. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  if (off !== false) return null;
  return (
    <section className="box ai-bonus" aria-labelledby="ai-bonus-title">
      <h2 id="ai-bonus-title" className="section-title">Extra Mathematics questions</h2>
      <p className="muted small">
        Made on demand by the AI and checked by a calculator before you see it. These don&apos;t count toward your stats.
      </p>

      <div className="ai-bonus__controls">
        <div className="field">
          <label className="field__label" htmlFor="ai-bonus-topic">Topic (optional)</label>
          <input
            id="ai-bonus-topic"
            type="text"
            className="form-input"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Topic (optional), e.g. algebra"
          />
        </div>
        <div className="field">
          <label className="field__label" htmlFor="ai-bonus-difficulty">How hard</label>
          <select id="ai-bonus-difficulty" className="form-select" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </div>
        <Button variant="secondary" onClick={generate} disabled={loading}>
          {loading ? 'Making a question…' : question ? 'New question' : 'Generate'}
        </Button>
      </div>

      {error && <p role="alert" className="error-text">{error}</p>}

      {question && (
        <div className="ai-bonus__question">
          <p className="question__text">{question.question}</p>
          <div className="options">
            {question.options.map((option, i) => {
              const isSelected = selected === option;
              const isCorrect = option === question.correct;
              const mark = selected && (isCorrect ? ' ✓' : isSelected ? ' ✗' : '');
              return (
                <button
                  key={i}
                  type="button"
                  className={`option${isSelected ? ' is-selected' : ''}${selected && isCorrect ? ' is-correct' : ''}`}
                  onClick={() => setSelected(option)}
                  disabled={Boolean(selected)}
                >
                  {String.fromCharCode(65 + i)}. {option}{mark}
                </button>
              );
            })}
          </div>
          {selected && (
            <div className="ai-bonus__answer" role="status">
              <p className={`strong ${selected === question.correct ? 'text-action' : 'text-not-passed'}`}>
                {selected === question.correct ? '✓ Correct.' : `✗ Wrong. The answer is ${question.correct}.`}
              </p>
              <p className="muted">{question.explanation}</p>
            </div>
          )}
        </div>
      )}
    </section>
  );
};

export default AIBonusQuestion;

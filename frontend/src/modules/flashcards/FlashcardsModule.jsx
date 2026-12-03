import React, { useEffect, useState } from 'react';
import { Check, Trash2 } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import { useGamificationNotify } from '../../contexts/GamificationNotifyContext';
import Button from '../../components/ui/Button';

const FlashcardsModule = () => {
  const { notify } = useGamificationNotify();
  const [dueCards, setDueCards] = useState([]);
  const [allCards, setAllCards] = useState([]);
  const [reviewIndex, setReviewIndex] = useState(0);
  const [showBack, setShowBack] = useState(false);
  const [loading, setLoading] = useState(true);
  const [front, setFront] = useState('');
  const [back, setBack] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState(null);
  const [showManage, setShowManage] = useState(false);

  useEffect(() => {
    fetchAll();
  }, []);

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [dueRes, allRes] = await Promise.all([api.get('/api/flashcards/due'), api.get('/api/flashcards')]);
      setDueCards(dueRes.data.cards || []);
      setAllCards(allRes.data.cards || []);
      setReviewIndex(0);
      setShowBack(false);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not load flashcards.'));
    } finally {
      setLoading(false);
    }
  };

  const createCard = async (e) => {
    e.preventDefault();
    if (!front.trim() || !back.trim()) return;
    setCreating(true);
    setError(null);
    try {
      await api.post('/api/flashcards', { front, back });
      setFront('');
      setBack('');
      fetchAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not create the flashcard.'));
    } finally {
      setCreating(false);
    }
  };

  const deleteCard = async (id) => {
    await api.delete(`/api/flashcards/${id}`);
    fetchAll();
  };

  const rate = async (rating) => {
    const card = dueCards[reviewIndex];
    try {
      const response = await api.post(`/api/flashcards/${card.id}/review`, { rating });
      notify(response.data.gamification);
    } catch {
      // A transient failure here just means this card stays due - safe
      // to move on and let the student try it again next session.
    }
    setShowBack(false);
    setReviewIndex((prev) => prev + 1);
  };

  if (loading) {
    return <div className="loading" role="status">Loading flashcards…</div>;
  }

  const currentCard = dueCards[reviewIndex];

  return (
    <div className="page flashcards">
      <div className="page-header">
        <h1>Flashcards</h1>
        <Button variant="secondary" size="sm" aria-pressed={showManage} onClick={() => setShowManage(!showManage)}>
          {showManage ? 'Back to review' : `Manage (${allCards.length})`}
        </Button>
      </div>

      {showManage ? (
        <>
          <form className="box flashcards__form" onSubmit={createCard}>
            <h2 className="section-title">New flashcard</h2>
            <div className="field">
              <label className="field__label" htmlFor="card-front">Front</label>
              <textarea id="card-front" className="form-textarea" value={front} onChange={(e) => setFront(e.target.value)} placeholder="Front (question or prompt)" rows={2} />
            </div>
            <div className="field">
              <label className="field__label" htmlFor="card-back">Back</label>
              <textarea id="card-back" className="form-textarea" value={back} onChange={(e) => setBack(e.target.value)} placeholder="Back (answer)" rows={2} />
            </div>
            <Button type="submit" className="stack-on-phone" disabled={creating || !front.trim() || !back.trim()}>
              {creating ? 'Adding…' : 'Add card'}
            </Button>
            {error && <p role="alert" className="error-text">{error}</p>}
          </form>

          {allCards.length === 0 ? (
            <p className="note">No flashcards yet. Add your first one above.</p>
          ) : (
            <ul className="rows">
              {allCards.map((c) => (
                <li key={c.id} className="flashcards__row">
                  <span className="row__main">
                    <span className="row__title">{c.front}</span>
                    <span className="row__meta">{c.back}</span>
                  </span>
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => deleteCard(c.id)} aria-label={`Delete flashcard: ${c.front}`}>
                    <Trash2 size={18} aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      ) : dueCards.length === 0 ? (
        <div className="note">
          <p>No cards due for review right now.</p>
          <Button variant="secondary" size="sm" onClick={() => setShowManage(true)}>Add a flashcard</Button>
        </div>
      ) : !currentCard ? (
        <div className="note" role="status">
          <p className="strong"><Check size={18} className="icon-inline text-action" aria-hidden="true" /> All done for now.</p>
          <p className="muted">You reviewed every card due today.</p>
        </div>
      ) : (
        <>
          <p className="muted small">{reviewIndex + 1} of {dueCards.length} due today</p>
          <button
            type="button"
            className="frame flashcard"
            aria-label={showBack ? `Answer: ${currentCard.back}. Tap to see the question.` : `Question: ${currentCard.front}. Tap to see the answer.`}
            onClick={() => setShowBack(!showBack)}
          >
            <span aria-hidden="true">{showBack ? currentCard.back : currentCard.front}</span>
          </button>
          {!showBack ? (
            <p className="muted small">Tap the card to see the answer.</p>
          ) : (
            <div className="flashcard__ratings" role="group" aria-label="How well did you know it?">
              {[['again', 'Again'], ['hard', 'Hard'], ['good', 'Good'], ['easy', 'Easy']].map(([value, label]) => (
                <Button key={value} variant={value === 'good' ? 'primary' : 'secondary'} onClick={() => rate(value)}>{label}</Button>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default FlashcardsModule;

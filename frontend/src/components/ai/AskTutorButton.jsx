import React, { useState } from 'react';
import { LightbulbIcon } from 'lucide-react';
import Button from '../ui/Button';
import TutorPanel from './TutorPanel';
import { useTutorOff } from './aiStatus';

// "Stuck? Ask for a hint" - the only way into the AI tutor. It lives inside a
// lesson or a practice question and passes that context along, so the tutor
// knows what the pupil is working on. A new conversation starts each time the
// panel opens. Hidden while the tutor isn't switched on for this account.
const AskTutorButton = ({ context }) => {
  const [open, setOpen] = useState(false);
  const off = useTutorOff();
  if (off !== false) return null;
  return (
    <>
      <Button variant="secondary" size="sm" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open}>
        <LightbulbIcon className="icon-inline" size="1em" aria-hidden="true" /> Stuck? Ask for a hint
      </Button>
      {open && <TutorPanel context={context} onClose={() => setOpen(false)} />}
    </>
  );
};

export default AskTutorButton;

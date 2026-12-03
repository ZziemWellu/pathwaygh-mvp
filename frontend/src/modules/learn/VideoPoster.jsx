import React, { Suspense, lazy, useState } from 'react';
import { Play } from 'lucide-react';
import './Learn.css';

// react-player 2.x is CommonJS. In the production build the default import is
// the module object ({ default: ReactPlayer }), not the component, so unwrap
// it (a blank page on every video lesson otherwise, see #98).
const ReactPlayer = lazy(() => import('react-player').then((module) => ({ default: module.default?.default ?? module.default ?? module })));

// The video starts as a plain poster with a play button. The player and the
// YouTube iframe load only when the pupil taps play, so opening a lesson
// costs almost no data.
const VideoPoster = ({ url, title, onEnded }) => {
  const [playing, setPlaying] = useState(false);
  return (
    <div className="video">
      {playing ? (
        <Suspense fallback={<div className="video__poster" role="status"><span className="video__loading">Loading the video…</span></div>}>
          <ReactPlayer url={url} controls playing width="100%" height="100%" className="video__player" onEnded={onEnded} />
        </Suspense>
      ) : (
        <button type="button" className="video__poster" onClick={() => setPlaying(true)} data-testid="play-video">
          <span className="video__play" aria-hidden="true"><Play size={30} fill="currentColor" /></span>
          <span className="visually-hidden">Play the video: {title}</span>
        </button>
      )}
    </div>
  );
};

export default VideoPoster;

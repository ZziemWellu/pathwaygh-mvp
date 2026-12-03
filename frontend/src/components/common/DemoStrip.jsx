import React from 'react';

// A thin strip at the top of every page for a demo school's users, so nobody
// takes its sample pupils and content for a real school's.
const DemoStrip = ({ user }) => {
  if (!user?.in_demo_school) return null;
  return (
    <div className="demo-strip" role="note" data-testid="demo-strip">
      Demo school: sample pupils and content, for showing how Learning Hotspot works.
    </div>
  );
};

export default DemoStrip;

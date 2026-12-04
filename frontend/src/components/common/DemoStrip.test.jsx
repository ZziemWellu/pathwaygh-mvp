import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import DemoStrip from './DemoStrip';

describe('DemoStrip', () => {
  it('shows for a demo school user', () => {
    render(<DemoStrip user={{ in_demo_school: true }} />);
    expect(screen.getByRole('note')).toHaveTextContent(
      'Demo school: sample pupils and content, for showing how Learning Hotspot works.'
    );
  });

  it('shows for nobody else', () => {
    const { container } = render(<DemoStrip user={{ in_demo_school: false }} />);
    expect(container).toBeEmptyDOMElement();
    render(<DemoStrip user={null} />);
    expect(screen.queryByRole('note')).not.toBeInTheDocument();
  });
});

import React from 'react';

// Standard page opening: title, optional subtitle, and an actions slot on
// the right. No icon tile: the title says what the page is.
const PageHeader = ({ title, subtitle, actions, as: Heading = 'h1' }) => (
  <header className="page-header">
    <div className="page-header__lead">
      <Heading className="page-header__title">{title}</Heading>
      {subtitle && <p className="page-header__subtitle">{subtitle}</p>}
    </div>
    {actions && <div className="page-header__actions">{actions}</div>}
  </header>
);

export default PageHeader;

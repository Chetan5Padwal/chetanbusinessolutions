import { useState } from 'react';
import { Menu, X } from 'lucide-react';
import { siteConfig } from '../config/siteConfig';

export default function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = siteConfig.navigation.filter(
    (item) => !(item.href === '#payments' && !siteConfig.payments.enabled),
  );

  const handleClose = () => setMobileOpen(false);

  return (
    <header className="navbar">
      <div className="container navbar__inner">
        <a href="#top" className="brand" onClick={handleClose}>
          <span className="brand__mark" aria-hidden="true">
            {siteConfig.company.shortMark}
          </span>
          <span>{siteConfig.company.name}</span>
        </a>

        <nav className="navbar__links" aria-label="Primary navigation">
          {navItems.map((item) => (
            <a key={item.href} href={item.href} className="navbar__link">
              {item.label}
            </a>
          ))}
        </nav>

        <div className="navbar__actions">
          <a href="#contact" className="btn btn--primary btn--sm">
            Contact Us
          </a>
        </div>

        <button
          type="button"
          className="navbar__toggle"
          aria-expanded={mobileOpen}
          aria-controls="mobile-nav-menu"
          aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
          onClick={() => setMobileOpen((prev) => !prev)}
        >
          {mobileOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
        </button>
      </div>

      {mobileOpen && (
        <div id="mobile-nav-menu" className="navbar__mobile">
          <nav className="navbar__mobile-list" aria-label="Mobile navigation">
            {navItems.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="navbar__mobile-link"
                onClick={handleClose}
              >
                {item.label}
              </a>
            ))}
          </nav>
          <a
            href="#contact"
            className="btn btn--primary navbar__mobile-cta"
            onClick={handleClose}
          >
            Contact Us
          </a>
        </div>
      )}
    </header>
  );
}

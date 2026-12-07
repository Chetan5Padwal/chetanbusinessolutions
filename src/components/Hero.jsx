import { ArrowRight, CheckCircle2, MessageCircle } from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import {
  buildWhatsAppUrl,
  notifyWhatsAppEnquiryStarted,
} from '../services/contactService';

const HERO_PILLARS = [
  'Custom Business Websites',
  'Domain-Ready Web Portals',
  'Simple Workflow Automation',
];

export default function Hero() {
  const { hero, contact } = siteConfig;
  const whatsappUrl = buildWhatsAppUrl(
    contact.whatsappNumber,
    contact.whatsappDefaultMessage,
  );

  return (
    <section id="top" className="hero" aria-labelledby="hero-heading">
      <div className="hero__backdrop" aria-hidden="true" />
      <div className="container hero__container">
        <div className="hero__content">
          <div className="hero__badge">
            <span className="hero__badge-dot" aria-hidden="true" />
            {hero.eyebrow}
          </div>
          <h1 id="hero-heading" className="hero__title">
            {hero.headline}
          </h1>
          <p className="hero__subtitle">{hero.supportingText}</p>

          <div className="hero__actions">
            <a href={hero.primaryCta.href} className="btn btn--hero-primary">
              {hero.primaryCta.label}
              <ArrowRight size={17} aria-hidden="true" />
            </a>

            {whatsappUrl ? (
              <a
                href={whatsappUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn--hero-whatsapp"
                onClick={notifyWhatsAppEnquiryStarted}
              >
                <MessageCircle size={17} aria-hidden="true" />
                {hero.secondaryCta.label}
              </a>
            ) : (
              <a href="#solutions" className="btn btn--hero-glass">
                View Solutions
              </a>
            )}
          </div>

          <ul className="hero__pillars" aria-label="Core capabilities">
            {HERO_PILLARS.map((pillar) => (
              <li key={pillar} className="hero__pillar">
                <CheckCircle2 size={15} aria-hidden="true" />
                <span>{pillar}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

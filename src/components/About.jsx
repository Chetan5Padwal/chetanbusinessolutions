import { Code2, MessageSquareText, Rocket } from 'lucide-react';
import { siteConfig } from '../config/siteConfig';

const PROCESS_STEPS = [
  {
    number: '01',
    title: 'Share Your Requirement',
    description:
      'Tell us about your shop, business domain, or daily workflow via the enquiry form or WhatsApp.',
    icon: MessageSquareText,
  },
  {
    number: '02',
    title: 'Tailored Design & Build',
    description:
      'We build a fast, mobile-friendly website or custom web portal designed specifically for your operations.',
    icon: Code2,
  },
  {
    number: '03',
    title: 'Launch & Direct Support',
    description:
      'Smooth go-live on your custom domain with reliable hosting and direct ongoing support whenever you need updates.',
    icon: Rocket,
  },
];

export default function About() {
  const { about } = siteConfig;

  return (
    <section
      id="about"
      className="section section--surface"
      aria-labelledby="about-heading"
    >
      <div className="container">
        <div className="section-header">
          <p className="section-eyebrow">{about.eyebrow}</p>
          <h2 id="about-heading" className="section-title">
            {about.heading}
          </h2>
        </div>

        <div className="about-grid">
          <div className="about-copy">
            {about.paragraphs.map((paragraph, index) => (
              <p key={index}>{paragraph}</p>
            ))}
          </div>

          <aside className="about-card" aria-label="Company summary">
            <dl className="about-list">
              {about.details.map((detail) => (
                <div key={detail.label} className="about-list__item">
                  <dt className="about-list__label">{detail.label}</dt>
                  <dd className="about-list__value">{detail.value}</dd>
                </div>
              ))}
            </dl>
          </aside>
        </div>

        <div className="process-block" aria-label="How we work">
          <p className="section-eyebrow" style={{ marginBottom: 16 }}>
            How We Work
          </p>
          <div className="process-grid">
            {PROCESS_STEPS.map((step) => {
              const Icon = step.icon;
              return (
                <div key={step.number} className="process-card">
                  <div className="process-card__top">
                    <span className="process-card__icon" aria-hidden="true">
                      <Icon size={19} strokeWidth={1.9} />
                    </span>
                    <span className="process-card__step">{step.number}</span>
                  </div>
                  <h3 className="process-card__title">{step.title}</h3>
                  <p className="process-card__desc">{step.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}

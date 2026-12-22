import {
  ArrowUpRight,
  BedDouble,
  Bot,
  Building2,
  CalendarCheck,
  CreditCard,
  FolderOpen,
  GraduationCap,
  Layers,
  Package,
  Pill,
  QrCode,
  Users,
  UtensilsCrossed,
} from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import { selectSolutionForEnquiry } from '../services/contactService';

const ICON_MAP = {
  Pill,
  GraduationCap,
  UtensilsCrossed,
  Users,
  Building2,
  BedDouble,
  Package,
  CalendarCheck,
  FolderOpen,
  Bot,
  QrCode,
  CreditCard,
};

export default function Solutions() {
  const { solutions } = siteConfig;

  const handleSelectSolution = (solutionName) => {
    selectSolutionForEnquiry(solutionName);
    const contactSection = document.getElementById('contact');
    if (contactSection) {
      contactSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  return (
    <section id="solutions" className="section" aria-labelledby="solutions-heading">
      <div className="container">
        <div className="section-header">
          <p className="section-eyebrow">{solutions.eyebrow}</p>
          <h2 id="solutions-heading" className="section-title">
            {solutions.heading}
          </h2>
          <p className="section-intro">
            Click any solution below to pre-fill your enquiry and get started right away.
          </p>
        </div>

        <ul
          className="solutions-grid"
          style={{ listStyle: 'none', padding: 0, margin: 0 }}
        >
          {solutions.items.map((item) => {
            const IconComponent = ICON_MAP[item.icon] || Layers;
            return (
              <li key={item.id}>
                <button
                  type="button"
                  className="solution-card solution-card--interactive"
                  onClick={() => handleSelectSolution(item.name)}
                >
                  <span className="solution-card__icon" aria-hidden="true">
                    <IconComponent size={20} strokeWidth={1.9} />
                  </span>
                  <span className="solution-card__name">{item.name}</span>
                  <span className="solution-card__cta" aria-hidden="true">
                    <span>Enquire</span>
                    <ArrowUpRight size={15} />
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}

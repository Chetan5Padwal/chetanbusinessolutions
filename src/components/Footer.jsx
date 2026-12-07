import { siteConfig } from '../config/siteConfig';

export default function Footer() {
  const { company, navigation, payments, footer, contact } = siteConfig;

  const navItems = navigation.filter(
    (item) => !(item.href === '#payments' && !payments.enabled),
  );
  const activeSocialLinks = (footer.socialLinks || []).filter((social) => Boolean(social.href));

  return (
    <footer className="footer">
      <div className="container">
        <div className="footer__top">
          <div>
            <a href="#top" className="brand footer__brand">
              <span className="brand__mark" aria-hidden="true">
                {company.shortMark}
              </span>
              <span>{company.name}</span>
            </a>
            <p className="footer__tagline">{company.tagline}</p>
          </div>

          <div>
            <h3 className="footer__heading">Navigation</h3>
            <ul className="footer__list">
              {navItems.map((item) => (
                <li key={item.href}>
                  <a href={item.href} className="footer__link">
                    {item.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          <div>
            {activeSocialLinks.length > 0 ? (
              <>
                <h3 className="footer__heading">Connect</h3>
                <ul className="footer__list">
                  {activeSocialLinks.map((social) => (
                    <li key={social.label}>
                      <a
                        href={social.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="footer__link"
                      >
                        {social.label}
                      </a>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <>
                <h3 className="footer__heading">Direct Contact</h3>
                <ul className="footer__list">
                  {contact.phone && !contact.phone.startsWith('[') && (
                    <li>
                      <a
                        href={`tel:${contact.phone.replace(/[^\d+]/g, '')}`}
                        className="footer__link"
                      >
                        {contact.phone}
                      </a>
                    </li>
                  )}
                  {contact.email && !contact.email.startsWith('[') && (
                    <li>
                      <a href={`mailto:${contact.email}`} className="footer__link">
                        {contact.email}
                      </a>
                    </li>
                  )}
                  <li>
                    <a href="#contact" className="footer__link">
                      Send an Enquiry
                    </a>
                  </li>
                </ul>
              </>
            )}
          </div>
        </div>

        <div className="footer__bottom">
          <p>
            © {company.copyrightYear} {company.name}. All rights reserved.
          </p>
          <p>{company.domain}</p>
        </div>
      </div>
    </footer>
  );
}

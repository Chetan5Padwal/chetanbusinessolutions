import { useEffect } from 'react';
import { siteConfig } from './config/siteConfig';
import Navbar from './components/Navbar';
import Hero from './components/Hero';
import Solutions from './components/Solutions';
import About from './components/About';
import Contact from './components/Contact';
import Footer from './components/Footer';
import FloatingWhatsApp from './components/FloatingWhatsApp';
import ChatAssistant from './components/ChatAssistant';

function applyThemeTokens(theme) {
  const root = document.documentElement;
  const mapping = {
    '--color-primary': theme.primary,
    '--color-primary-hover': theme.primaryHover,
    '--color-primary-soft': theme.primarySoft,
    '--color-accent': theme.accent,
    '--color-accent-hover': theme.accentHover,
    '--color-accent-soft': theme.accentSoft,
    '--color-canvas': theme.canvas,
    '--color-surface': theme.surface,
    '--color-text-primary': theme.textPrimary,
    '--color-text-secondary': theme.textSecondary,
    '--color-text-muted': theme.textMuted,
    '--color-border': theme.border,
  };

  Object.entries(mapping).forEach(([cssVar, value]) => {
    if (value) {
      root.style.setProperty(cssVar, value);
    }
  });
}

export default function App() {
  useEffect(() => {
    applyThemeTokens(siteConfig.theme);
    document.title = `${siteConfig.company.name} — Websites & Digital Business Solutions`;
  }, []);

  return (
    <>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>

      <Navbar />

      <main id="main-content">
        <Hero />
        <Solutions />
        <About />
        <Contact />
      </main>

      <Footer />
      <ChatAssistant />
      <FloatingWhatsApp />
    </>
  );
}

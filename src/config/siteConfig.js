/**
 * Central Website Configuration
 * -------------------------------------------------------------------------
 * Edit this file to update your company name, contact details, WhatsApp
 * number, UPI / bank details, theme colours, solutions list, and copy
 * without modifying individual components.
 */

export const siteConfig = {
  company: {
    name: 'Chetan Business Solutions',
    shortMark: 'CBS', // 1-3 letters shown in the geometric logo badge
    tagline: 'Modern websites and practical digital solutions for growing businesses.',
    domain: 'chetanbusinessolutions.in',
    location: 'Talegaon Dabhade, Maharashtra',
    copyrightYear: new Date().getFullYear(),
  },

  /**
   * Theme palette — automatically applied to CSS custom properties at runtime.
   */
  theme: {
    primary: '#1D4ED8',
    primaryHover: '#1E40AF',
    primarySoft: '#EFF6FF',
    accent: '#15803D',
    accentHover: '#166534',
    accentSoft: '#F0FDF4',
    canvas: '#F6F9FF',
    surface: 'rgba(255, 255, 255, 0.82)',
    textPrimary: '#0F172A',
    textSecondary: '#334155',
    textMuted: '#64748B',
    border: 'rgba(148, 163, 184, 0.28)',
  },

  navigation: [
    { label: 'Solutions', href: '#solutions' },
    { label: 'About', href: '#about' },
    { label: 'Contact', href: '#contact' },
  ],

  hero: {
    eyebrow: 'Websites & Digital Business Solutions',
    headline: 'Helping local shops and businesses grow with clean, practical digital solutions.',
    supportingText:
      'We build modern websites, custom web portals, and simple workflow tools tailored for small and medium-sized businesses across diverse domains.',
    primaryCta: {
      label: 'Contact Us',
      href: '#contact',
    },
    secondaryCta: {
      label: 'Enquire on WhatsApp',
    },
  },

  /**
   * Solutions Section
   * Display strictly the solution names with a subtle matching icon.
   */
  solutions: {
    eyebrow: 'Digital Solutions',
    heading: 'Solutions We Offer',
    items: [
      {
        id: 'medical-store',
        name: 'Medical Store Digital Ordering Website',
        icon: 'Pill',
      },
      {
        id: 'coaching-class',
        name: 'Coaching Class Management Portal',
        icon: 'GraduationCap',
      },
      {
        id: 'restaurant-qr',
        name: 'Restaurant QR Menu and Ordering System',
        icon: 'UtensilsCrossed',
      },
      {
        id: 'small-business-crm',
        name: 'Small Business CRM and Lead Management',
        icon: 'Users',
      },
      {
        id: 'real-estate-crm',
        name: 'Real Estate Enquiry and Site-Visit CRM',
        icon: 'Building2',
      },
      {
        id: 'hotel-resort',
        name: 'Hotel and Resort Booking Enquiry Website',
        icon: 'BedDouble',
      },
      {
        id: 'distributor-retailer',
        name: 'Distributor and Retailer Ordering Portal',
        icon: 'Package',
      },
      {
        id: 'service-appointment',
        name: 'Service Appointment and Job Tracking System',
        icon: 'CalendarCheck',
      },
      {
        id: 'customer-document',
        name: 'Customer Document Self-Service Portal',
        icon: 'FolderOpen',
      },
      {
        id: 'ai-faq',
        name: 'AI FAQ and Knowledge-Base Assistant',
        icon: 'Bot',
      },
      {
        id: 'merchant-onboarding',
        name: 'Merchant Onboarding — Configuring QR Code and Soundbox',
        icon: 'QrCode',
      },
      {
        id: 'gateway-integration',
        name: 'Payment Gateway Integration',
        icon: 'CreditCard',
      },
    ],
  },

  about: {
    eyebrow: 'About Us',
    heading: 'Practical technology built for everyday business operations.',
    paragraphs: [
      'Chetan Business Solutions builds custom websites for local shops and domain-specific businesses, alongside straightforward business software and workflow automation designed for small and medium-sized teams.',
    ],
    details: [
      { label: 'Core Focus', value: 'Business Websites, Portals & Workflow Automation' },
      { label: 'Built For', value: 'Shops, Service Providers & Small-to-Medium Businesses' },
      { label: 'Location', value: 'Talegaon Dabhade, Maharashtra' },
    ],
  },

  /**
   * Payments & Manual UTR Confirmation Section
   * Set `enabled: false` to hide the entire Payments section and nav link.
   */
  payments: {
    enabled: false,
    eyebrow: 'Client Payments',
    heading: 'Pay Easily & Confirm via WhatsApp',
    intro:
      'Existing clients can pay via UPI or bank transfer and immediately share the UTR / transaction reference on WhatsApp for manual verification.',
    upi: {
      payeeName: 'Chetan Sahadev Padwal',
      upiId: 'paytm.s4miozz@pty',
      /**
       * To display your real UPI QR code:
       * 1. Place your QR image in `public/upi-qr.png`
       * 2. Set `qrImagePath: '/upi-qr.png'` below
       */
      qrImagePath: '/upi-qr.jpeg',
    },
    bankTransfer: {
      enabled: true,
      accountHolder: '[Account Holder Name]',
      bankName: '[Bank Name]',
      accountNumber: '[000000000000]',
      ifscCode: '[BANK0000000]',
    },
    verificationNotice:
      'All UPI and bank transfers are verified manually against our bank statement using your UTR / reference number. Please do not share UPI PINs or card details here.',
  },

  contact: {
    eyebrow: 'Get in Touch',
    heading: 'Start an Enquiry',
    intro:
      'Share your website or business solution requirement using the form below, or reach out directly on WhatsApp.',
    phone: '+91 74209 53494',
    email: 'chetanpadwal9725@gmail.com',
    whatsappDisplay: '+91 74209 53494',
    /**
     * Digits only with country code (no +, spaces, or dashes).
     * Example for India: '919876543210'
     * Leave empty while using placeholder data; the UI will show a safe
     * preview and copyable message instead of linking to a fake number.
     */
    whatsappNumber: '917420953494',
    whatsappDefaultMessage:
      'Hello! I visited your website and would like to enquire about a website or digital solution for my business.',
    /**
     * FastAPI backend base URL.
     * - Leave empty ('') in development to use the Vite proxy (`/api` -> http://127.0.0.1:8000)
     *   or when frontend and FastAPI are served under the same domain.
     * - Set VITE_API_BASE_URL (e.g. 'https://api.yourdomain.com') for separate hosting.
     */
    apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '',
    enquiriesEndpoint: '/api/enquiries',
    utrEndpoint: '/api/payments/utr',
    chatEndpoint: '/api/chat',
    /**
     * Optional override if you want enquiries sent to a third-party URL instead of FastAPI.
     */
    apiEndpoint: import.meta.env.VITE_CONTACT_API_URL || '',
  },

  /**
   * AI FAQ Assistant Widget (powered by FastAPI /api/chat + optional Gemini API)
   * Set `enabled: false` to hide the chat assistant button.
   */
  chatbot: {
    enabled: true,
    buttonLabel: 'Ask AI',
    title: 'CBS Smart Assistant',
    subtitle: 'Instant answers on solutions, pricing & demos',
    greeting:
      'Hello! Welcome to **Chetan Business Solutions**. Ask me about websites, medical/shop ordering portals, coaching portals, Google Sheets CRM, AI chatbots, pricing, or drop your mobile number for a quick callback!',
    quickPrompts: [
      'What solutions do you offer?',
      'Medical / Shop website?',
      'Pricing & timeline?',
      'AI Chatbot for my site?',
    ],
  },

  footer: {
    note: 'Replace all bracketed placeholders in src/config/siteConfig.js with your real company details before publishing.',
    socialLinks: [
      { label: 'LinkedIn', href: '' },
      { label: 'Instagram', href: '' },
      { label: 'GitHub', href: '' },
      { label: 'X / Twitter', href: '' },
    ],
  },
};

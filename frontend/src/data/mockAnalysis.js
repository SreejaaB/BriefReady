// MOCK DATA — written by hand for Stage 2 so the interface can be built and tested.
// It is NOT produced by AI. It only matches SAMPLE_REQUEST.
// The shape of this object is the contract the Flask backend will return later,
// so replacing this file with a real API call should not require UI changes.
//
// Every evidence quote must appear word-for-word in the request; the UI checks
// this at runtime and marks quotes that cannot be found as "not found".

export const MOCK_ANALYSIS = {
  source: 'mock', // 'mock' now; 'ai' once the backend analysis exists
  generatedAt: null,
  projectTitle: 'Sweet Crumbs bakery website',

  requirements: [
    // ---- Confirmed: stated explicitly by the client ----
    {
      id: 'c1',
      status: 'confirmed',
      category: 'goal',
      title: 'Website for a bakery',
      detail: 'A website for the client’s bakery, Sweet Crumbs, in Chennai.',
      evidence: ['I run a small bakery called Sweet Crumbs in Chennai', 'website for my bakery'],
    },
    {
      id: 'c2',
      status: 'confirmed',
      category: 'features',
      title: 'Online ordering',
      detail: 'Customers can place orders through the website.',
      evidence: ['with online ordering'],
    },
    {
      id: 'c3',
      status: 'confirmed',
      category: 'features',
      title: 'Menu with prices',
      detail: 'Customers can browse the menu and see prices.',
      evidence: ['browse our menu with prices'],
    },
    {
      id: 'c4',
      status: 'confirmed',
      category: 'features',
      title: 'Orders are collected in store',
      detail: 'Orders are for pickup from the shop. Delivery was not mentioned.',
      evidence: ['place orders for pickup from our shop'],
    },
    {
      id: 'c5',
      status: 'confirmed',
      category: 'pages',
      title: 'Contact page',
      detail: 'A contact page showing address, phone number and opening hours.',
      evidence: ['contact page with our address, phone number and opening hours'],
    },
    {
      id: 'c6',
      status: 'confirmed',
      category: 'design',
      title: 'Mobile-friendly design',
      detail: 'The site must work well on mobile phones.',
      evidence: ['must look good on mobile phones'],
    },

    // ---- Unclear: mentioned, but too vague to build from ----
    {
      id: 'u1',
      status: 'unclear',
      category: 'design',
      title: 'Visual style',
      detail: '“Modern” and “simple” describe a feeling, not a design.',
      reason: 'Different developers will interpret “modern” differently. Reference sites, colours or a logo are needed.',
      evidence: ['modern website', 'Keep it simple'],
    },
    {
      id: 'u2',
      status: 'unclear',
      category: 'timeline',
      title: 'Deadline',
      detail: 'No date is given. The anniversary sale date is not stated.',
      reason: '“ASAP” cannot be planned against. The real deadline decides scope.',
      evidence: ['Complete it ASAP', 'before our anniversary sale'],
    },
    {
      id: 'u3',
      status: 'unclear',
      category: 'budget',
      title: 'Budget',
      detail: 'The budget is described as limited but no amount or range is given.',
      reason: 'Without a figure, scope and payment features cannot be priced.',
      evidence: ['Our budget is limited'],
    },
    {
      id: 'u4',
      status: 'unclear',
      category: 'features',
      title: 'Custom cake orders',
      detail: 'A page for custom cake orders is requested, but how they work is not described.',
      reason: 'It is not clear whether this is an enquiry form or a full ordering flow with options and pricing.',
      evidence: ['custom cake orders'],
    },

    // ---- Missing: needed for this kind of project but not mentioned ----
    {
      id: 'm1',
      status: 'missing',
      category: 'content',
      title: 'Content and photos',
      detail: 'Who provides product photos, descriptions and menu text.',
      reason: 'Content is usually the biggest cause of delays in small websites.',
      evidence: [],
    },
    {
      id: 'm2',
      status: 'missing',
      category: 'technical',
      title: 'Domain and hosting',
      detail: 'Whether the client already owns a domain and who pays for hosting.',
      reason: 'Affects launch steps and ongoing cost.',
      evidence: [],
    },
    {
      id: 'm3',
      status: 'missing',
      category: 'features',
      title: 'Order notifications',
      detail: 'How the bakery is told about a new order (email, SMS, WhatsApp, dashboard).',
      reason: 'Online ordering does not work in practice without a way to receive orders.',
      evidence: [],
    },
    {
      id: 'm4',
      status: 'missing',
      category: 'acceptance',
      title: 'Completion criteria',
      detail: 'How the client will decide that the website is finished and approved.',
      reason: 'Without agreed criteria, “done” is open to disagreement.',
      evidence: [],
    },
    {
      id: 'm5',
      status: 'missing',
      category: 'maintenance',
      title: 'Updates after launch',
      detail: 'Who updates menu items and prices after the site goes live.',
      reason: 'Decides whether a content management system is needed.',
      evidence: [],
    },
  ],

  conflicts: [
    {
      id: 'x1',
      category: 'pages',
      title: 'Number of pages',
      explanation:
        'The client asks for “around 3 pages” but then lists at least five separate pages plus a contact page.',
      evidence: ['around 3 pages', 'separate pages for cakes, breads, cookies, custom cake orders and a blog'],
      question: 'Which pages are essential for launch, and can the others come later?',
    },
    {
      id: 'x2',
      category: 'payment',
      title: 'Payment method',
      explanation:
        '“Cash on pickup only” and “pay online by card” cannot both be true. Online card payment also adds cost and setup.',
      evidence: ['cash on pickup only', 'pay online by card'],
      question: 'Should customers pay by card online, in cash at pickup, or have both options?',
    },
  ],

  // Categories the completeness check looks for. status is one of:
  // covered | partial | missing | conflict
  completeness: [
    { id: 'goal', label: 'Project goal', status: 'covered', note: 'Bakery website with online ordering.' },
    { id: 'features', label: 'Core features', status: 'partial', note: 'Ordering and menu stated; custom orders and notifications unclear.' },
    { id: 'pages', label: 'Pages and structure', status: 'conflict', note: '“Around 3 pages” contradicts the list of pages.' },
    { id: 'design', label: 'Design and style', status: 'partial', note: 'Mobile-friendly is clear; “modern” is not.' },
    { id: 'content', label: 'Content responsibility', status: 'missing', note: 'Not mentioned.' },
    { id: 'timeline', label: 'Timeline', status: 'partial', note: '“ASAP” with no date.' },
    { id: 'budget', label: 'Budget', status: 'partial', note: '“Limited” with no figure.' },
    { id: 'payment', label: 'Payment', status: 'conflict', note: 'Cash only vs online card payment.' },
    { id: 'technical', label: 'Domain and hosting', status: 'missing', note: 'Not mentioned.' },
    { id: 'acceptance', label: 'Completion criteria', status: 'missing', note: 'Not mentioned.' },
  ],

  questions: [
    {
      id: 'q1',
      priority: 'high',
      question: 'What is the exact date of your anniversary sale, and is that the launch deadline?',
      impact: 'The deadline decides how many pages and features are realistic.',
      relatedIds: ['u2'],
    },
    {
      id: 'q2',
      priority: 'high',
      question: 'Should customers pay by card online, in cash at pickup, or have both options?',
      impact: 'Online payment needs a payment gateway, extra cost and testing.',
      relatedIds: ['x2'],
    },
    {
      id: 'q3',
      priority: 'high',
      question: 'Which pages are essential for launch, and can the others come later?',
      impact: 'Settles the conflict between “3 pages” and the list of pages, and the price.',
      relatedIds: ['x1'],
    },
    {
      id: 'q4',
      priority: 'medium',
      question: 'What budget range do you have in mind for this website?',
      impact: 'Lets us propose a scope that fits instead of guessing.',
      relatedIds: ['u3'],
    },
    {
      id: 'q5',
      priority: 'medium',
      question: 'How would you like to be told about new orders: email, SMS, WhatsApp or a dashboard?',
      impact: 'Online ordering cannot work without a way to receive orders.',
      relatedIds: ['m3'],
    },
    {
      id: 'q6',
      priority: 'medium',
      question: 'Who will provide the product photos, descriptions and menu text?',
      impact: 'Missing content is a common reason for delayed launches.',
      relatedIds: ['m1'],
    },
    {
      id: 'q7',
      priority: 'low',
      question: 'Can you share two or three websites whose look you like?',
      impact: 'Turns “modern” into something the designer can follow.',
      relatedIds: ['u1'],
    },
    {
      id: 'q8',
      priority: 'low',
      question: 'Do you already own a domain name, and who will pay for hosting?',
      impact: 'Affects launch steps and running costs, but not the build itself.',
      relatedIds: ['m2'],
    },
    {
      id: 'q9',
      priority: 'low',
      question: 'How will you approve the website as finished?',
      impact: 'Agreed completion criteria avoid disputes at hand-over.',
      relatedIds: ['m4'],
    },
  ],

  // Built from confirmed requirements only; anything else says "To be confirmed".
  brief: [
    { id: 'overview', label: 'Project overview', value: 'Website for Sweet Crumbs, a small bakery in Chennai, with online ordering for in-store pickup.' },
    { id: 'features', label: 'Confirmed features', value: '• Menu with prices\n• Online ordering for pickup from the shop\n• Contact page with address, phone number and opening hours\n• Mobile-friendly layout' },
    { id: 'pages', label: 'Pages', value: 'To be confirmed (conflicting information)' },
    { id: 'design', label: 'Design', value: 'Mobile-friendly. Visual style: to be confirmed' },
    { id: 'payment', label: 'Payment', value: 'To be confirmed (conflicting information)' },
    { id: 'content', label: 'Content responsibility', value: 'To be confirmed' },
    { id: 'timeline', label: 'Timeline', value: 'To be confirmed' },
    { id: 'budget', label: 'Budget', value: 'To be confirmed' },
    { id: 'acceptance', label: 'Completion criteria', value: 'To be confirmed' },
  ],

  // Tasks from confirmed requirements only.
  checklist: [
    { id: 'd1', text: 'Build menu page showing items and prices', requirementIds: ['c3'] },
    { id: 'd2', text: 'Implement online ordering for in-store pickup', requirementIds: ['c2', 'c4'] },
    { id: 'd3', text: 'Build contact page with address, phone number and opening hours', requirementIds: ['c5'] },
    { id: 'd4', text: 'Make every page responsive on mobile phones', requirementIds: ['c6'] },
    { id: 'd5', text: 'Test ordering flow end to end on mobile and desktop', requirementIds: ['c2', 'c6'] },
  ],
}

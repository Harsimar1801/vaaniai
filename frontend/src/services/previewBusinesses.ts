import type { Business } from '../types/business'

// Fictional fixtures shown only in the explicitly marked call preview.
export const previewBusinesses: Business[] = [
  {
    id: 'moonrise', name: 'Moonrise Tea Room', category: 'Café',
    address: '8 Lantern Lane, Example Quarter', distance: '1.2 km', rating: 4.6,
    reviewCount: 24, price: '₹180 for tea and a snack', hours: '10 AM–7 PM',
    phone: '+1 202-555-0142', sources: [{ label: 'Fictional preview fixture' }],
    retrievedAt: '2026-11-28T08:00:00Z',
  },
  { id: 'paper', name: 'Paper Planet Books', category: 'Bookshop',
    sources: [{ label: 'Fictional preview fixture' }] },
]

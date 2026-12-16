const IMAGE_BASE = 'https://images.unsplash.com/'

export const CROP_IMAGES = {
  Tomato: `${IMAGE_BASE}photo-1592924357228-91a4daadcfea?auto=format&fit=crop&w=900&q=75`,
  Paddy: `${IMAGE_BASE}photo-1586201375761-83865001e31c?auto=format&fit=crop&w=900&q=75`,
  Coconut: `${IMAGE_BASE}photo-1553279768-865429fa0078?auto=format&fit=crop&w=900&q=75`,
  Onion: `${IMAGE_BASE}photo-1508747703725-5378a6e9a6f8?auto=format&fit=crop&w=900&q=75`,
  Potato: `${IMAGE_BASE}photo-1518977676601-b53f82aba655?auto=format&fit=crop&w=900&q=75`,
  Banana: `${IMAGE_BASE}photo-1603833665858-e61d17a86224?auto=format&fit=crop&w=900&q=75`,
  General: `${IMAGE_BASE}photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=900&q=75`,
}

export const AGRI_HERO = `${IMAGE_BASE}photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1600&q=78`
export const FARMER_RURAL = `${IMAGE_BASE}photo-1590682680695-43b964a3ae17?auto=format&fit=crop&w=1800&q=78`
export const AGRI_MARKET = `${IMAGE_BASE}photo-1488459716781-31db52582fe9?auto=format&fit=crop&w=1800&q=78`

const CROP_TERMS = {
  Tomato: ['tomato', 'tomatoes', 'ಟೊಮೆಟೊ', 'ಟೊಮ್ಯಾಟೊ'],
  Onion: ['onion', 'onions', 'ಈರುಳ್ಳಿ', 'ಉಳ್ಳಾಗಡ್ಡಿ'],
  Potato: ['potato', 'potatoes', 'ಆಲೂಗಡ್ಡೆ'],
  Arecanut: ['arecanut', 'areca nut', 'betel nut', 'supari', 'ಅಡಿಕೆ'],
  Paddy: ['paddy', 'rice', 'ಭತ್ತ'],
  Ragi: ['ragi', 'finger millet', 'ರಾಗಿ'],
  Maize: ['maize', 'corn', 'ಮೆಕ್ಕೆಜೋಳ', 'ಮೆಕ್ಕೆ ಜೋಳ'],
  Jowar: ['jowar', 'sorghum', 'ಜೋಳ'],
  Cotton: ['cotton', 'ಹತ್ತಿ'],
  Coconut: ['coconut', 'copra', 'ತೆಂಗಿನಕಾಯಿ', 'ತೆಂಗು'],
  'Dry Chillies': ['dry chillies', 'dry chilli', 'chillies', 'chilli', 'red chilli', 'ಒಣ ಮೆಣಸಿನಕಾಯಿ', 'ಮೆಣಸಿನಕಾಯಿ'],
  Groundnut: ['groundnut', 'peanut', 'ಶೇಂಗಾ', 'ನೆಲಗಡಲೆ'],
  Tur: ['tur', 'toor', 'arhar', 'pigeon pea', 'ತೊಗರಿ'],
  'Bengal Gram': ['bengal gram', 'chickpea', 'chana', 'ಕಡಲೆ'],
  Sunflower: ['sunflower', 'ಸೂರ್ಯಕಾಂತಿ'],
  Banana: ['banana', 'bananas', 'ಬಾಳೆಹಣ್ಣು', 'ಬಾಳೆ'],
  Ginger: ['ginger', 'ಶುಂಠಿ'],
  Cabbage: ['cabbage', 'ಎಲೆಕೋಸು'],
  Brinjal: ['brinjal', 'eggplant', 'aubergine', 'ಬದನೆಕಾಯಿ', 'ಬದನೆ'],
}
const SORTED_CROP_TERMS = Object.entries(CROP_TERMS)
  .flatMap(([crop, aliases]) => aliases.map((alias) => ({ crop, alias: alias.toLocaleLowerCase() })))
  .sort((a, b) => b.alias.length - a.alias.length)

const CROP_EMOJI = {
  Tomato: '🍅', Onion: '🧅', Potato: '🥔', Arecanut: '🌰', Paddy: '🌾',
  Ragi: '🌾', Maize: '🌽', Jowar: '🌾', Cotton: '☁️', Coconut: '🥥',
  'Dry Chillies': '🌶️', Groundnut: '🥜', Tur: '🫘', 'Bengal Gram': '🫘',
  Sunflower: '🌻', Banana: '🍌', Ginger: '🫚', Cabbage: '🥬', Brinjal: '🍆',
}

function cropIllustration(crop) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 420"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="#ecfdf5"/><stop offset="1" stop-color="#bbf7d0"/></linearGradient></defs><rect width="900" height="420" rx="28" fill="url(#g)"/><circle cx="450" cy="175" r="115" fill="#fff" opacity=".8"/><text x="450" y="215" text-anchor="middle" font-size="128">${CROP_EMOJI[crop]}</text><text x="450" y="355" text-anchor="middle" font-family="sans-serif" font-size="44" font-weight="700" fill="#14532d">${crop}</text></svg>`
  return `data:image/svg+xml,${encodeURIComponent(svg)}`
}

const CROP_ILLUSTRATIONS = Object.fromEntries(
  Object.keys(CROP_TERMS).map((crop) => [crop, cropIllustration(crop)]),
)

export function findCropFromText(text) {
  const value = String(text || '').toLocaleLowerCase()
  for (const { crop, alias } of SORTED_CROP_TERMS) {
    if (/^[a-z0-9 ]+$/.test(alias)) {
      const escaped = alias.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
      if (new RegExp(`(^|[^a-z0-9])${escaped}($|[^a-z0-9])`).test(value)) return crop
    } else if (value.includes(alias)) {
      return crop
    }
  }
  return null
}

export function getCropImage(crop) {
  if (!crop) return CROP_IMAGES.General
  const key = CROP_TERMS[crop] ? crop : findCropFromText(crop)
  return CROP_IMAGES[key] || CROP_ILLUSTRATIONS[key] || CROP_IMAGES.General
}

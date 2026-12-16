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

const ALIASES = {
  tomato: 'Tomato', ಟೊಮೆಟೊ: 'Tomato',
  paddy: 'Paddy', rice: 'Paddy', ಭತ್ತ: 'Paddy',
  coconut: 'Coconut', ತೆಂಗಿನಕಾಯಿ: 'Coconut',
  onion: 'Onion', ಈರುಳ್ಳಿ: 'Onion',
  potato: 'Potato', ಆಲೂಗಡ್ಡೆ: 'Potato',
  banana: 'Banana', ಬಾಳೆಹಣ್ಣು: 'Banana',
}

export function getCropImage(crop) {
  if (!crop) return CROP_IMAGES.General
  const key = ALIASES[String(crop).trim().toLowerCase()] || ALIASES[String(crop).trim()]
  return CROP_IMAGES[key] || CROP_IMAGES.General
}

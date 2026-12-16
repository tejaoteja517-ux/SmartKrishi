import { useEffect, useState } from 'react'
import { CROP_IMAGES, getCropImage } from '../lib/cropImages.js'

export default function CropImage({ crop, alt, className = '' }) {
  const [src, setSrc] = useState(getCropImage(crop))
  useEffect(() => {
    setSrc(getCropImage(crop))
  }, [crop])

  return (
    <img
      src={src}
      alt={alt || `${crop || 'Agriculture'} crop`}
      className={`object-cover ${className}`}
      loading="lazy"
      decoding="async"
      onError={() => {
        if (src !== CROP_IMAGES.General) setSrc(CROP_IMAGES.General)
      }}
    />
  )
}

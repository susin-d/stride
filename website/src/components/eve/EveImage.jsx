import { useEffect, useState } from 'react'
import { Download, ImageOff } from 'lucide-react'
import { saveBlob } from '../../lib/fileDownloads'
import { loadWorkspaceImage } from '../../lib/workspaceFilesApi'

/** An image that Eve saved in the workspace files. */
export function EveImage({ path }) {
  const [image, setImage] = useState(null)
  const [error, setError] = useState('')
  const filename = path.split('/').pop()

  useEffect(() => {
    let isCancelled = false
    let url = null
    loadWorkspaceImage(path)
      .then((blob) => {
        if (isCancelled) return
        url = URL.createObjectURL(blob)
        setImage({ blob, url })
      })
      .catch((loadError) => {
        if (!isCancelled) setError(loadError.message)
      })
    return () => {
      isCancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [path])

  if (error) {
    return <p className="eve-image-missing"><ImageOff size={14} aria-hidden="true" /> {error}</p>
  }
  return (
    <figure className="eve-image" aria-busy={!image}>
      {image && <img src={image.url} alt={filename} />}
      <figcaption>
        <span title={path}>{filename}</span>
        <button type="button" className="icon-button" disabled={!image} onClick={() => saveBlob(image.blob, filename)} aria-label={`Download ${filename}`}>
          <Download size={14} />
        </button>
      </figcaption>
    </figure>
  )
}

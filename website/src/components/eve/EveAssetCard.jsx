import { useEffect, useState } from 'react'
import { Download, FileDown, Film, Music } from 'lucide-react'
import { saveBlob } from '../../lib/fileDownloads'
import { downloadWorkspaceFile, loadWorkspaceAsset } from '../../lib/workspaceFilesApi'

const VIDEO_EXT = /\.(mp4|webm)$/i
const AUDIO_EXT = /\.(mp3|wav|ogg|m4a)$/i

/** A generated video, audio clip, or downloadable file asset that Eve saved in workspace files. */
export function EveAssetCard({ path, workspaceId = 'default' }) {
  const isVideo = VIDEO_EXT.test(path)
  const isAudio = AUDIO_EXT.test(path)
  const isMedia = isVideo || isAudio
  const [media, setMedia] = useState(null)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')
  const filename = path.split('/').pop() || path

  useEffect(() => {
    if (!isMedia) return undefined
    let isCancelled = false
    let url = null
    loadWorkspaceAsset(path, workspaceId)
      .then((blob) => {
        if (isCancelled) return
        url = URL.createObjectURL(blob)
        setMedia({ blob, url })
      })
      .catch((loadError) => {
        if (!isCancelled) setError(loadError.message)
      })
    return () => {
      isCancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [isMedia, path, workspaceId])

  const handleDownload = async () => {
    if (media?.blob) {
      saveBlob(media.blob, filename)
      return
    }
    setDownloading(true)
    setError('')
    try {
      await downloadWorkspaceFile(path, workspaceId)
    } catch (downloadError) {
      setError(downloadError.message || 'Could not download file.')
    } finally {
      setDownloading(false)
    }
  }

  if (isMedia) {
    const MediaIcon = isVideo ? Film : Music
    return (
      <figure className="eve-image eve-media-asset" aria-busy={!media && !error}>
        {isVideo && media && <video src={media.url} controls preload="metadata" />}
        {isAudio && media && <audio src={media.url} controls preload="metadata" />}
        {error && <p className="eve-image-missing"><MediaIcon size={14} aria-hidden="true" /> {error}</p>}
        <figcaption>
          <span title={path}>{filename}</span>
          <button
            type="button"
            className="icon-button"
            disabled={downloading || (!media && !error)}
            onClick={handleDownload}
            aria-label={`Download ${filename}`}
            title={`Download ${filename}`}
          >
            <Download size={14} />
          </button>
        </figcaption>
      </figure>
    )
  }

  return (
    <div className="eve-result-card">
      <FileDown size={20} aria-hidden="true" />
      <span className="eve-result-card-text">
        <strong title={path}>{filename}</strong>
        <small>{error || 'Generated file'}</small>
      </span>
      <button type="button" className="secondary-button" disabled={downloading} onClick={handleDownload}>
        <Download size={14} aria-hidden="true" /> {downloading ? 'Downloading…' : 'Download'}
      </button>
    </div>
  )
}

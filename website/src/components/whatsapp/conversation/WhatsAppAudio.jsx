/** Audio player — single responsibility: play one voice message. */
import { useRef, useState } from 'react'
import { Pause, Play } from 'lucide-react'
import { useWhatsAppMedia } from './useWhatsAppMedia'
import { formatDuration } from './utils'

const WAVE_HEIGHTS = [12, 18, 8, 22, 14, 20, 10, 16, 24, 12, 18, 14, 20, 8]

/** The player that is making sound; starting another one stops it. */
let activePlayer = null

export function WhatsAppAudio({ message }) {
  const { url, load, isMissing } = useWhatsAppMedia(message)
  const playerRef = useRef(null)
  const [isRequested, setIsRequested] = useState(false)
  const [isPlaying, setIsPlaying] = useState(false)
  const [position, setPosition] = useState(0)
  const [duration, setDuration] = useState(message.media.duration_seconds)

  const handleToggle = () => {
    const player = playerRef.current
    if (!player) {
      setIsRequested(true)
      load()
    } else if (player.paused) {
      player.play().catch((error) => console.error('Could not play the voice message:', error))
    } else {
      player.pause()
    }
  }

  const handlePlay = (event) => {
    if (activePlayer !== event.currentTarget) activePlayer?.pause()
    activePlayer = event.currentTarget
    setIsPlaying(true)
  }

  const playedBars = duration ? (position / duration) * WAVE_HEIGHTS.length : 0
  return (
    <div className="whatsapp-audio-player">
      <button
        type="button"
        className="whatsapp-audio-btn"
        onClick={handleToggle}
        disabled={isMissing}
        aria-label={isPlaying ? 'Pause voice message' : 'Play voice message'}
      >
        {isPlaying ? <Pause size={14} /> : <Play size={14} />}
      </button>
      <div className="whatsapp-audio-wave" aria-hidden="true">
        {WAVE_HEIGHTS.map((height, index) => (
          <div
            key={index}
            className={`whatsapp-wave-bar ${index < playedBars ? 'is-played' : ''}`}
            style={{ '--bar-height': `${height}px` }}
          />
        ))}
      </div>
      <span className="whatsapp-audio-time">
        {isMissing ? 'Not available' : formatDuration(position > 0 ? position : duration)}
      </span>
      {url && (
        <audio
          ref={playerRef}
          src={url}
          autoPlay={isRequested}
          onPlay={handlePlay}
          onPause={() => setIsPlaying(false)}
          onEnded={() => setPosition(0)}
          onTimeUpdate={(event) => setPosition(event.currentTarget.currentTime)}
          onLoadedMetadata={(event) => {
            const length = event.currentTarget.duration
            if (Number.isFinite(length)) setDuration(length)
          }}
        />
      )}
    </div>
  )
}

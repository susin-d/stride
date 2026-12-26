import { useState } from 'react'
import { Film, Tv } from 'lucide-react'

export function WatchlistPoster({ url, kind }) {
  const [failed, setFailed] = useState(false)
  const Icon = kind === 'movie' ? Film : Tv

  return (
    <span className="watchlist-poster" aria-hidden="true">
      {url && !failed ? (
        <img src={url} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />
      ) : <Icon size={30} />}
    </span>
  )
}

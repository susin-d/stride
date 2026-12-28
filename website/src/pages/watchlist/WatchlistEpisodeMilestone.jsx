import { useEffect, useState } from 'react'
import { Check, Minus, Plus, Trophy } from 'lucide-react'

export function WatchlistEpisodeMilestone({
  savedItem,
  totalEpisodes,
  seasons = [],
  busy = false,
  onUpdateEpisodes,
}) {
  const watchedCount = savedItem?.episodes_watched ?? 0
  const effectiveTotal = totalEpisodes ?? savedItem?.total_episodes ?? null
  const [draft, setDraft] = useState(String(watchedCount))

  useEffect(() => {
    setDraft(String(watchedCount))
  }, [watchedCount])

  const percent = effectiveTotal && effectiveTotal > 0
    ? Math.min(100, Math.round((watchedCount / effectiveTotal) * 100))
    : 0

  const milestones = []
  let cumulative = 0
  for (const season of seasons) {
    if (season.season_number > 0 && season.episode_count > 0) {
      cumulative += season.episode_count
      milestones.push({
        seasonNumber: season.season_number,
        label: `S${season.season_number}`,
        target: cumulative,
        reached: watchedCount >= cumulative,
      })
    }
  }

  const commitCount = (next) => {
    const clamped = Math.max(0, effectiveTotal ? Math.min(effectiveTotal, next) : next)
    if (clamped === watchedCount && savedItem) return
    onUpdateEpisodes(clamped, effectiveTotal)
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    const parsed = Number.parseInt(draft, 10)
    if (Number.isNaN(parsed)) {
      setDraft(String(watchedCount))
      return
    }
    commitCount(parsed)
  }

  return (
    <section className="watchlist-milestone-card" aria-label="Episode progress milestone">
      <div className="watchlist-milestone-header">
        <div className="watchlist-milestone-title">
          <Trophy size={16} aria-hidden="true" />
          <h3>Episode milestone</h3>
        </div>
        <span className="watchlist-milestone-summary">
          <strong>{watchedCount}</strong>
          {effectiveTotal ? ` / ${effectiveTotal} episodes (${percent}%)` : ' episodes watched'}
        </span>
      </div>

      {effectiveTotal && effectiveTotal > 0 && (
        <div
          className="watchlist-milestone-track"
          role="progressbar"
          aria-valuenow={watchedCount}
          aria-valuemin={0}
          aria-valuemax={effectiveTotal}
          aria-label="Episodes watched progress"
        >
          <div className="watchlist-milestone-fill" style={{ '--progress': `${percent}%` }} />
        </div>
      )}

      <div className="watchlist-milestone-controls">
        <form className="watchlist-milestone-stepper" onSubmit={handleSubmit}>
          <button
            type="button"
            className="secondary-button"
            aria-label="Decrease episodes watched"
            disabled={busy || watchedCount <= 0}
            onClick={() => commitCount(watchedCount - 1)}
          >
            <Minus size={14} aria-hidden="true" />
          </button>
          <input
            type="number"
            min={0}
            max={effectiveTotal ?? 100000}
            value={draft}
            disabled={busy}
            aria-label="Episodes watched"
            onChange={(event) => setDraft(event.target.value)}
            onBlur={handleSubmit}
          />
          <button
            type="button"
            className="primary-button"
            aria-label="Increase episodes watched"
            disabled={busy || (effectiveTotal != null && watchedCount >= effectiveTotal)}
            onClick={() => commitCount(watchedCount + 1)}
          >
            <Plus size={14} aria-hidden="true" /> 1 ep
          </button>
        </form>

        {milestones.length > 0 && (
          <div className="watchlist-milestone-chips" role="group" aria-label="Season milestones">
            {milestones.map((ms) => (
              <button
                key={ms.seasonNumber}
                type="button"
                className={`watchlist-milestone-chip ${ms.reached ? 'is-reached' : ''}`}
                disabled={busy}
                onClick={() => commitCount(ms.target)}
                title={`Mark through ${ms.label} (${ms.target} episodes)`}
              >
                {ms.reached && <Check size={12} aria-hidden="true" />}
                {ms.label} · {ms.target} ep
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}

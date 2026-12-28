import { GENRE_OPTIONS, RATING_OPTIONS, SORT_OPTIONS, STATUS_OPTIONS, YEAR_PRESETS } from './watchlistFilters'

export function WatchlistFilterPanel({
  genre,
  onGenreChange,
  yearPreset,
  onYearPresetChange,
  minRating,
  onMinRatingChange,
  sort,
  onSortChange,
  watchStatus,
  onWatchStatusChange,
  showStatusFilter,
}) {
  return (
    <div className="watchlist-filter-panel" role="region" aria-label="Search filters">
      <label className="watchlist-filter-field">
        <span>Genre</span>
        <select value={genre} onChange={(event) => onGenreChange(event.target.value)}>
          {GENRE_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
      </label>

      <label className="watchlist-filter-field">
        <span>Release year</span>
        <select value={yearPreset} onChange={(event) => onYearPresetChange(event.target.value)}>
          {YEAR_PRESETS.map((opt) => (
            <option key={opt.id} value={opt.id}>{opt.label}</option>
          ))}
        </select>
      </label>

      <label className="watchlist-filter-field">
        <span>Min rating</span>
        <select value={minRating} onChange={(event) => onMinRatingChange(event.target.value)}>
          {RATING_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
      </label>

      <label className="watchlist-filter-field">
        <span>Sort by</span>
        <select value={sort} onChange={(event) => onSortChange(event.target.value)}>
          {SORT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
      </label>

      {showStatusFilter && (
        <label className="watchlist-filter-field">
          <span>Watch status</span>
          <select value={watchStatus} onChange={(event) => onWatchStatusChange(event.target.value)}>
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
        </label>
      )}
    </div>
  )
}

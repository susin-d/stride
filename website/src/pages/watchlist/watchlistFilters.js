export const GENRE_OPTIONS = [
  { value: '', label: 'All genres' },
  { value: 'action', label: 'Action' },
  { value: 'adventure', label: 'Adventure' },
  { value: 'animation', label: 'Animation' },
  { value: 'comedy', label: 'Comedy' },
  { value: 'crime', label: 'Crime' },
  { value: 'documentary', label: 'Documentary' },
  { value: 'drama', label: 'Drama' },
  { value: 'family', label: 'Family' },
  { value: 'fantasy', label: 'Fantasy' },
  { value: 'history', label: 'History' },
  { value: 'horror', label: 'Horror' },
  { value: 'music', label: 'Music' },
  { value: 'mystery', label: 'Mystery' },
  { value: 'romance', label: 'Romance' },
  { value: 'sci-fi', label: 'Sci-Fi' },
  { value: 'thriller', label: 'Thriller' },
  { value: 'war', label: 'War' },
  { value: 'western', label: 'Western' },
]

export const YEAR_PRESETS = [
  { id: '', label: 'Any year', from: null, to: null },
  { id: '2026', label: '2026', from: 2026, to: 2026 },
  { id: '2025', label: '2025', from: 2025, to: 2025 },
  { id: '2024', label: '2024', from: 2024, to: 2024 },
  { id: '2023', label: '2023', from: 2023, to: 2023 },
  { id: '2022', label: '2022', from: 2022, to: 2022 },
  { id: '2020s', label: '2020s', from: 2020, to: 2029 },
  { id: '2010s', label: '2010s', from: 2010, to: 2019 },
  { id: '2000s', label: '2000s', from: 2000, to: 2009 },
  { id: '1990s', label: '1990s', from: 1990, to: 1999 },
  { id: 'classic', label: 'Before 1990', from: 1900, to: 1989 },
]

export const RATING_OPTIONS = [
  { value: '', label: 'Any rating' },
  { value: '6', label: '6+ stars' },
  { value: '7', label: '7+ stars' },
  { value: '8', label: '8+ stars' },
  { value: '9', label: '9+ stars' },
]

export const SORT_OPTIONS = [
  { value: 'relevance', label: 'Relevance' },
  { value: 'popularity', label: 'Most popular' },
  { value: 'rating', label: 'Top rated' },
  { value: 'newest', label: 'Newest' },
]

export const STATUS_OPTIONS = [
  { value: 'all', label: 'All statuses' },
  { value: 'to-watch', label: 'To watch' },
  { value: 'watched', label: 'Watched' },
]

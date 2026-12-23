import { StrideLogo } from './StrideLogo'

const LOADER_TILES = [
  // Row 1 (5 tiles — mirrors center cols of the Loopsii landing mosaic)
  { shape: 'tri-bl', tone: 'sage' },
  { shape: 'tri-bl', tone: 'coral' },
  { shape: 'circle', tone: 'lime' },
  { shape: 'tri-br', tone: 'sage' },
  { shape: 'q-bl', tone: 'lime' },
  // Row 2 (5 tiles — center coral hub with Stride mark)
  { shape: 'leaf', tone: 'coral' },
  { shape: 'q-br', tone: 'sky' },
  { hub: true },
  { shape: 'sq', tone: 'sky' },
  { shape: 'tri-tl', tone: 'sage' },
  // Row 3 (5 tiles)
  { shape: 'sq', tone: 'lime-light' },
  { shape: 'circle', tone: 'sage' },
  { shape: 'q-br', tone: 'coral' },
  { shape: 'leaf', tone: 'sage' },
  { shape: 'sq', tone: 'lime-light' },
]

export function WaveLoader({ label = 'Loading Stride…', detail = 'Preparing your workspace' }) {
  return (
    <div className="wave-loader" role="status" aria-live="polite">
      <div className="wave-loader-brand" aria-hidden="true">
        <StrideLogo size={22} />
        <span className="wave-loader-wordmark">STRIDE</span>
      </div>

      <div className="wave-loader-stage" aria-hidden="true">
        <div className="wave-loader-band">
          <div className="wave-loader-rail wave-loader-rail--left">
            <span>INTAKE</span>
            <span>SOURCES</span>
          </div>

          <div className="wave-loader-box">
            <span className="wave-loader-dot wave-loader-dot--tl" />
            <span className="wave-loader-dot wave-loader-dot--tr" />
            <span className="wave-loader-dot wave-loader-dot--bl" />
            <span className="wave-loader-dot wave-loader-dot--br" />

            <div className="wave-loader-grid">
              {LOADER_TILES.map((tile, index) =>
                tile.hub ? (
                  <div key={index} className="wave-loader-tile wave-loader-tile--hub">
                    <StrideLogo size={28} />
                  </div>
                ) : (
                  <div key={index} className="wave-loader-tile">
                    <span
                      className={`wave-loader-shape wave-loader-shape--${tile.shape} wave-loader-tone--${tile.tone}`}
                    />
                  </div>
                ),
              )}
            </div>
          </div>

          <div className="wave-loader-rail wave-loader-rail--right">
            <span>TIMETABLE</span>
            <span>EVE AI</span>
          </div>
        </div>
      </div>

      <div className="wave-loader-footer">
        <div className="wave-loader-track" aria-hidden="true">
          <span className="wave-loader-track-bar" />
        </div>
        <div className="wave-loader-copy">
          <span className="wave-loader-label">{label}</span>
          {detail ? <span className="wave-loader-detail">{detail}</span> : null}
        </div>
      </div>
    </div>
  )
}

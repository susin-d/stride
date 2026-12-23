import { useEffect, useState } from 'react'
import { StrideLogo } from '../../../components/StrideLogo'

const CYCLING_WORDS = ['timetable', 'intake', 'tasks', 'schedule']

const MOSAIC_TILES = [
  // Row 1 (9 tiles)
  { shape: 'sq', bg: 'var(--lp-lime)' },
  { shape: 'q-bl', bg: 'var(--lp-sky)' },
  { shape: 'tri-bl', bg: 'var(--lp-sage)' },
  { shape: 'tri-bl', bg: 'var(--lp-coral)' },
  { shape: 'circle', bg: 'var(--lp-lime)' },
  { shape: 'tri-br', bg: 'var(--lp-sage)' },
  { shape: 'q-bl', bg: 'var(--lp-lime)' },
  { shape: 'q-tr', bg: 'var(--lp-coral)' },
  { shape: 'arch', bg: 'var(--lp-apricot)' },
  // Row 2 (9 tiles, center index 13 is Stride coral hub)
  { shape: 'arch', bg: 'var(--lp-lime)' },
  { shape: 'sq', bg: 'var(--lp-apricot)' },
  { shape: 'leaf', bg: 'var(--lp-coral)' },
  { shape: 'q-br', bg: 'var(--lp-sky)' },
  { hub: true },
  { shape: 'sq', bg: 'var(--lp-sky)' },
  { shape: 'tri-tl', bg: 'var(--lp-sage)' },
  { shape: 'q-tl', bg: 'var(--lp-sage)' },
  { shape: 'q-tr', bg: 'var(--lp-lime)' },
  // Row 3 (9 tiles)
  { shape: 'tri-tr', bg: 'var(--lp-lime)' },
  { shape: 'sq', bg: 'var(--lp-sage)' },
  { shape: 'sq', bg: 'var(--lp-lime-light)' },
  { shape: 'circle', bg: 'var(--lp-sage)' },
  { shape: 'q-br', bg: 'var(--lp-coral)' },
  { shape: 'leaf', bg: 'var(--lp-sage)' },
  { shape: 'sq', bg: 'var(--lp-lime-light)' },
  { shape: 'tri-br', bg: 'var(--lp-sky)' },
  { shape: 'tri-tr', bg: 'var(--lp-lime)' },
]

export function Hero({ reducedMotion }) {
  const [wordIdx, setWordIdx] = useState(0)

  useEffect(() => {
    if (reducedMotion) return undefined
    const id = window.setInterval(() => {
      setWordIdx((i) => (i + 1) % CYCLING_WORDS.length)
    }, 2600)
    return () => window.clearInterval(id)
  }, [reducedMotion])

  return (
    <section id="top" className="lp-hero" aria-labelledby="hero-heading">
      <div className="lp-wrap lp-hero__top">
        <h1 id="hero-heading" className="lp-hero__h1" data-hero-reveal>
          One app for
          <br />
          your{' '}
          <span key={wordIdx} className="lp-hero__word">
            {CYCLING_WORDS[wordIdx]}
          </span>
        </h1>
        <p className="lp-hero__lead" data-hero-reveal>
          The AI timetable for students and builders. Like a personal planner, it keeps your
          Gmail, WhatsApp, tasks, and calendar connected.
        </p>
      </div>

      <div className="lp-mosaic-stage">
        <div className="lp-mosaic-band">
          <div className="lp-mosaic-rail lp-mosaic-rail--left" data-rail-left aria-hidden="true">
            <span>INTAKE</span>
            <span>SOURCES</span>
          </div>

          <div className="lp-mosaic-box" data-mosaic-box aria-label="Stride modular workflow mosaic">
            <span className="lp-dot lp-dot--tl" />
            <span className="lp-dot lp-dot--tr" />
            <span className="lp-dot lp-dot--bl" />
            <span className="lp-dot lp-dot--br" />

            <div className="lp-mosaic-grid">
              {MOSAIC_TILES.map((tile, idx) =>
                tile.hub ? (
                  <div
                    key={idx}
                    data-col={idx % 9}
                    data-mosaic-tile
                    className="lp-tile lp-tile--hub"
                    aria-label="Stride core"
                  >
                    <StrideLogo size={36} />
                  </div>
                ) : (
                  <div key={idx} data-col={idx % 9} data-mosaic-tile className="lp-tile">
                    <span
                      className={`lp-shape lp-shape--${tile.shape}`}
                      style={{ background: tile.bg }}
                    />
                  </div>
                ),
              )}
            </div>
          </div>

          <div className="lp-mosaic-rail lp-mosaic-rail--right" data-rail-right aria-hidden="true">
            <span>TIME MANAGEMENT</span>
            <span>EVE AI</span>
          </div>
        </div>
      </div>

      <div className="lp-mosaic-gutter" aria-hidden="true">
        <div />
        <div className="lp-mosaic-gutter__mid lp-grid-paper" />
        <div />
      </div>
    </section>
  )
}

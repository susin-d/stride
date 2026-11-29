import { useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { ArrowRight, ArrowDown } from 'lucide-react'
import { heroProof, heroSourcePresets } from '../data'

export function Hero({ onNavigate }) {
  const reduce = useReducedMotion()
  const [activePresetId, setActivePresetId] = useState(heroSourcePresets[0].id)
  const preset = heroSourcePresets.find((p) => p.id === activePresetId) || heroSourcePresets[0]

  const scrollToFolio = () => {
    document.getElementById('folio')?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth' })
  }

  return (
    <section className="bs-hero" aria-labelledby="hero-title">
      <div className="broadsheet__container">
        <div className="bs-hero__strip">
          <span>01 / OVERVIEW — AI TIMETABLE &amp; TASK SCHEDULER</span>
          <span>ALL SOURCES IN · ONE SCHEDULE OUT</span>
        </div>

        <div className="bs-hero__grid">
          <div>
            <motion.h1
              id="hero-title"
              className="bs-hero__title"
              initial={reduce ? false : { opacity: 0, y: 12 }}
              animate={reduce ? {} : { opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
            >
              Every message, mail, and deadline — time-blocked by AI.
            </motion.h1>

            <p className="bs-hero__lead">
              Stride ingests Gmail, WhatsApp, Google Calendar, Slack, Notion, ICS feeds, and messy
              Quick Drops — triages what matters and packs your day into a conflict-free timetable.
            </p>

            <div className="bs-hero__actions">
              <button
                type="button"
                className="bs-btn bs-btn--primary"
                onClick={() => onNavigate('/signup')}
              >
                Start scheduling <ArrowRight size={15} aria-hidden="true" />
              </button>
              <button
                type="button"
                className="bs-btn bs-btn--ghost"
                onClick={scrollToFolio}
              >
                Explore flow <ArrowDown size={15} aria-hidden="true" />
              </button>
            </div>

            <ul className="bs-hero__proof">
              {heroProof.map((item) => (
                <li key={item.index} className="bs-hero__proof-item">
                  <span className="bs-hero__proof-idx">{item.index}</span>
                  <span>{item.text}</span>
                </li>
              ))}
            </ul>
          </div>

          <motion.aside
            className="bs-workbench"
            aria-label="Interactive multi-source timetable preview"
            initial={reduce ? false : { opacity: 0, y: 12 }}
            animate={reduce ? {} : { opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.08, ease: [0.16, 1, 0.3, 1] }}
          >
            <div className="bs-workbench__head">
              <span className="bs-workbench__status">
                <span className="bs-workbench__dot" aria-hidden="true" />
                timetable-live
              </span>
              <span>{preset.status}</span>
            </div>

            <div className="bs-workbench__body">
              <div className="bs-workbench__sources" role="tablist" aria-label="Preview input source">
                {heroSourcePresets.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    role="tab"
                    aria-selected={item.id === activePresetId}
                    className={`bs-workbench__src-btn${item.id === activePresetId ? ' is-active' : ''}`}
                    onClick={() => setActivePresetId(item.id)}
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              <div className="bs-workbench__block">
                <div className="bs-workbench__label">
                  <span>Scheduled Timetable</span>
                  <span>Today</span>
                </div>
                <div className="bs-workbench__rows">
                  {preset.slots.map((slot) => (
                    <div key={slot.title} className="bs-workbench__row">
                      <span>{slot.title}</span>
                      <span className="bs-workbench__row-meta">{slot.meta}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bs-workbench__eve">
                <div className="bs-workbench__label">
                  <span>Eve Planner Loop</span>
                  <span>Active</span>
                </div>
                <code className="bs-workbench__eve-cmd">{preset.eveCmd}</code>
                <span className="bs-workbench__eve-note">{preset.eveNote}</span>
              </div>
            </div>
          </motion.aside>
        </div>
      </div>
    </section>
  )
}

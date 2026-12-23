import { ArrowLeft, CalendarClock, Inbox, Sparkles } from 'lucide-react'
import { StrideLogo } from '../StrideLogo'
import '../../styles/pages/auth-split.css'

const DEFAULT_PANEL = {
  kicker: 'Account recovery',
  title: 'We\u2019ll get you back in.',
  body: 'Three quick steps \u2014 identify, verify, reset \u2014 and your workspace is yours again.',
}

export function AuthShell({ backLabel, onBack, onHome, panel, children }) {
  const copy = { ...DEFAULT_PANEL, ...(panel ?? {}) }

  return (
    <main id="main-content" className="auth-cinematic" tabIndex={-1}>
      <div className="auth-split">
        <aside className="auth-split__brand" aria-label="About Stride">
          <div className="auth-split__brand-header">
            <button type="button" className="auth-split__brand-row" onClick={onHome} aria-label="Stride home">
              <StrideLogo size={22} />
              <span>Stride</span>
            </button>
            <span className="auth-split__note" aria-hidden="true">one calm canvas</span>
          </div>

          <div className="auth-split__editorial">
            <p className="auth-split__kicker">{copy.kicker}</p>
            <h1 className="auth-split__title">
              {copy.title} <em className="auth-split__serif">in stride.</em>
            </h1>
            <p className="auth-split__body">{copy.body}</p>
          </div>

          <div className="auth-split__cards" aria-hidden="true">
            <div className="auth-preview-card auth-preview-card--orange">
              <span className="auth-preview-card__icon">
                <CalendarClock size={16} />
              </span>
              <div>
                <strong>AI Timetable</strong>
                <p>Schedule around classes, deep work, and deadlines without overlap.</p>
              </div>
            </div>
            <div className="auth-preview-card auth-preview-card--blue">
              <span className="auth-preview-card__icon">
                <Inbox size={16} />
              </span>
              <div>
                <strong>Unified Intake</strong>
                <p>Tasks, mail, messages, and calendars aligned in one queue.</p>
              </div>
            </div>
            <div className="auth-split__chip-row">
              <span className="auth-preview-chip auth-preview-chip--lime">
                <Sparkles size={13} /> Eve AI Companion
              </span>
              <span className="auth-preview-chip auth-preview-chip--sage">
                Code &amp; Docs IDE
              </span>
            </div>
          </div>

          <p className="auth-split__triad">Code · Create · Evolve</p>
        </aside>

        <div className="auth-split__form">
          <div className="auth-split__form-inner">
            <div className="auth-split__top">
              <button type="button" className="auth-back" onClick={onBack}>
                <ArrowLeft size={16} /> {backLabel}
              </button>
            </div>
            {children}
            <p className="auth-cinematic__foot">Plan clearly. Build consistently.</p>
          </div>
        </div>
      </div>
    </main>
  )
}

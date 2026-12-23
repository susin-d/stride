import { useState } from 'react'
import { Check, RotateCcw, X } from 'lucide-react'
import { triageInitialItems } from '../data'

const ORBIT_NODES = [
  'Gmail',
  'WhatsApp',
  'Calendar',
  'Quick Drop',
  'GitHub',
  'Eve AI',
]

export function IntakeShowcase() {
  const [decisions, setDecisions] = useState({})
  const pendingCount = triageInitialItems.filter((item) => !decisions[item.id]).length

  const decide = (id, status) => setDecisions((prev) => ({ ...prev, [id]: status }))

  return (
    <section id="intake" className="lp-orbit-section lp-grid-paper" aria-labelledby="intake-heading">
      <div className="lp-wrap">
        <div className="lp-orbit-head" data-section-head>
          <span className="lp-hand">the context-switch tax</span>
          <h2 id="intake-heading" className="lp-h2">
            Your week shouldn&apos;t live across 7 apps.
          </h2>
        </div>

        <div className="lp-orbit-grid">
          <span className="lp-dot lp-dot--tl" />
          <span className="lp-dot lp-dot--tr" />
          <span className="lp-dot lp-dot--bl" />
          <span className="lp-dot lp-dot--br" />

          <div className="lp-orbit-side" data-orbit-left>
            Your whole stack,
            <br />
            in one app
          </div>

          <div className="lp-orbit-ring" data-orbit-ring aria-label="Connected Stride sources orbit">
            <div className="lp-orbit-hub">
              <span className="lp-orbit-hub__pill">Stride Timetable</span>
            </div>
            <div className="lp-orbit-track">
              {ORBIT_NODES.map((label, idx) => (
                <span key={label} className={`lp-orbit-node lp-orbit-node--${idx + 1}`}>
                  <span className="lp-orbit-node__label">{label}</span>
                </span>
              ))}
            </div>
          </div>

          <div className="lp-orbit-side lp-orbit-side--right" data-orbit-right>
            Everything on it,
            <br />
            connected.
          </div>
        </div>

        <div className="lp-triage-wrap" aria-label="Interactive Stride Triage Inbox">
          <div className="lp-triage-head">
            <span>AI TRIAGE INBOX</span>
            <span>
              {pendingCount} PENDING · 0 CONFLICTS
              {pendingCount < triageInitialItems.length && (
                <>
                  {' · '}
                  <button
                    type="button"
                    className="lp-triage-btn"
                    onClick={() => setDecisions({})}
                    aria-label="Reset triage preview"
                  >
                    <RotateCcw size={11} aria-hidden="true" /> Reset
                  </button>
                </>
              )}
            </span>
          </div>

          {triageInitialItems.map((item) => {
            const status = decisions[item.id]
            return (
              <div
                key={item.id}
                data-triage-row
                className={`lp-triage-row${status ? ' is-decided' : ''}`}
              >
                <div>
                  <div className="lp-mono" style={{ fontSize: 11, fontWeight: 600 }}>
                    {item.source} · {item.confidence} match
                  </div>
                  <div style={{ fontSize: 14.5, fontWeight: 600, marginTop: 2 }}>{item.title}</div>
                  <div style={{ fontSize: 13, opacity: 0.72 }}>{item.detail}</div>
                </div>

                <div style={{ display: 'flex', gap: 6, flexShrink: 0 }}>
                  {status ? (
                    <span className="lp-demo-tag lp-demo-tag--lime">
                      {status === 'approved' ? 'Slotted' : 'Dismissed'}
                    </span>
                  ) : (
                    <>
                      <button
                        type="button"
                        className="lp-triage-btn"
                        onClick={() => decide(item.id, 'approved')}
                      >
                        <Check size={12} aria-hidden="true" /> Approve
                      </button>
                      <button
                        type="button"
                        className="lp-triage-btn"
                        onClick={() => decide(item.id, 'dismissed')}
                        aria-label={`Dismiss ${item.title}`}
                      >
                        <X size={13} aria-hidden="true" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}

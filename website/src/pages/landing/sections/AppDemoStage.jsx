import { useState } from 'react'
import { ArrowUpRight, Sparkles } from 'lucide-react'
import { heroSourcePresets, queuedTasks } from '../data'

export function AppDemoStage({ onNavigate }) {
  const [presetId, setPresetId] = useState(heroSourcePresets[0].id)
  const [autoSlotted, setAutoSlotted] = useState(false)
  const activePreset = heroSourcePresets.find((p) => p.id === presetId) || heroSourcePresets[0]

  return (
    <section id="demo" className="lp-demo-section" aria-labelledby="demo-heading">
      <div className="lp-wrap">
        <div className="lp-demo-head" data-section-head>
          <span className="lp-hand">That&apos;s why Stride exists</span>
          <h2 id="demo-heading" className="lp-h2" style={{ marginTop: 10 }}>
            Your day, auto-packed in one calm workspace.
          </h2>
        </div>

        <div className="lp-demo-plate" data-demo-plate>
          <div className="lp-demo-window" data-demo-window>
            <div className="lp-demo-topbar">
              <span className="lp-mono" style={{ fontSize: 12, fontWeight: 600 }}>
                Sample Stride Workspace · Today
              </span>
              <div className="lp-demo-tabs" role="tablist" aria-label="Filter schedule by source">
                {heroSourcePresets.map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    role="tab"
                    aria-selected={preset.id === activePreset.id}
                    className={`lp-demo-tab${preset.id === activePreset.id ? ' is-active' : ''}`}
                    onClick={() => setPresetId(preset.id)}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="lp-demo-body">
              <div className="lp-demo-card lp-demo-card--lime">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: 15 }}>Hourly Timetable · 09:00–18:00</strong>
                  <button
                    type="button"
                    className="lp-triage-btn"
                    onClick={() => setAutoSlotted((v) => !v)}
                  >
                    <Sparkles size={13} aria-hidden="true" />
                    {autoSlotted ? 'Reset slots' : 'Auto-slot tasks'}
                  </button>
                </div>

                <div className="lp-demo-slots">
                  {activePreset.slots.map((slot, idx) => (
                    <div
                      key={`${activePreset.id}-${slot.time}-${slot.title}`}
                      className={`lp-demo-slot${autoSlotted && slot.tone === 'lime' ? ' lp-demo-slot--slotted' : ''}`}
                      style={{ '--slot-i': idx }}
                    >
                      <span className="lp-mono" style={{ fontSize: 11.5 }}>{slot.time}</span>
                      <span style={{ fontWeight: 600 }}>{slot.title}</span>
                      <span className={`lp-demo-tag lp-demo-tag--${slot.tone === 'lime' ? 'lime' : slot.tone === 'orange' ? 'coral' : 'sky'}`}>
                        {slot.meta}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="lp-demo-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong style={{ fontSize: 15 }}>Smart Task Queue</strong>
                  <span className="lp-demo-tag lp-demo-tag--lime">10m buffers</span>
                </div>

                <div className="lp-demo-slots">
                  {queuedTasks.map((task) => (
                    <div key={task.id} className="lp-demo-slot" style={{ gridTemplateColumns: '1fr auto' }}>
                      <span style={{ fontWeight: 600 }}>{task.title}</span>
                      <span className="lp-mono" style={{ fontSize: 11 }}>{task.meta}</span>
                    </div>
                  ))}
                </div>

                <div style={{ marginTop: 14, padding: '10px 12px', borderRadius: 12, background: '#1C1C1A', color: '#FFFFFF', fontSize: 12 }} className="lp-mono">
                  $ {activePreset.eveCmd}
                  <div style={{ color: '#C4F041', marginTop: 4 }}>{activePreset.eveNote}</div>
                </div>
              </div>
            </div>
          </div>

          <div className="lp-demo-cta-dock" data-demo-dock>
            <button
              type="button"
              className="lp-cta lp-cta--lg"
              onClick={() => onNavigate('/signup')}
            >
              <span className="lp-cta__arrow" aria-hidden="true">
                <ArrowUpRight size={18} strokeWidth={2.4} />
              </span>
              <span className="lp-cta__pill">Sign up for free</span>
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}

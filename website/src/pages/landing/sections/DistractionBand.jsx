const CHAOS_ITEMS = [
  { text: 'Missed a Gmail deadline', tone: '', rot: '-2.5deg', dur: '4.2s', delay: '0s' },
  { text: 'WhatsApp buried the lab slot', tone: 'coral', rot: '2deg', dur: '4.8s', delay: '0.4s' },
  { text: 'Double-booked standup & class', tone: '', rot: '-1.5deg', dur: '4.5s', delay: '0.8s' },
  { text: "Where's that ICS invite?", tone: 'lime', rot: '2.5deg', dur: '5.1s', delay: '0.2s' },
  { text: 'Forgot to pack study blocks', tone: '', rot: '-2deg', dur: '4.6s', delay: '0.6s' },
]

export function DistractionBand() {
  return (
    <section id="distraction" className="lp-dark-band" aria-label="Context switching distractions">
      <div className="lp-wrap">
        <div className="lp-dark-frame">
          <span className="lp-dot lp-dot--tl" />
          <span className="lp-dot lp-dot--tr" />
          <span className="lp-dot lp-dot--bl" />
          <span className="lp-dot lp-dot--br" />

          <h2 className="lp-dark-heading" data-dark-left>
            Too many tabs
            <br />
            pulling you away
          </h2>

          <div className="lp-paren-group">
            <span className="lp-paren" data-paren-left aria-hidden="true">(</span>
            <div className="lp-chaos-pills">
              {CHAOS_ITEMS.map((item) => (
                <span
                  key={item.text}
                  data-chaos-pill
                  className={`lp-chaos-pill${item.tone ? ` lp-chaos-pill--${item.tone}` : ''}`}
                  style={{ '--pill-rot': item.rot, '--pill-dur': item.dur, '--pill-delay': item.delay }}
                >
                  {item.text}
                </span>
              ))}
            </div>
            <span className="lp-paren" data-paren-right aria-hidden="true">)</span>
          </div>

          <h2 className="lp-dark-heading lp-dark-heading--right" data-dark-right>
            from the work
            <br />
            that actually matters
          </h2>
        </div>
      </div>
    </section>
  )
}

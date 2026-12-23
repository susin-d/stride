const CHAPTERS = [
  {
    pill: 'Intake',
    heading: 'Capture every commitment automatically',
    cards: [
      { title: 'Gmail & WhatsApp', note: 'Live sync', tone: 'lime', glyph: 'bars' },
      { title: 'Quick Drop PDF & ICS', note: 'Drag anything', tone: 'sky', glyph: 'rings' },
      { title: 'Signed Webhooks', note: 'SHA-256 verified', tone: 'sage', glyph: 'pinwheel' },
    ],
  },
  {
    pill: 'Working',
    heading: 'Keep every week moving smoothly',
    cards: [
      { title: 'Hourly Timetable', note: '10m buffers', tone: 'sky', glyph: 'ring-gap' },
      { title: 'Auto-Plan & Rebalance', note: 'Dry-run diffs', tone: 'coral', glyph: 'timeline' },
      { title: 'Eve AI Voice & Chat', note: 'Morning briefings', tone: 'lime', glyph: 'wave' },
    ],
  },
  {
    pill: 'Workspace',
    heading: 'Your code, jobs & docs in one roof',
    cards: [
      { title: 'Projects & Code IDE', note: 'Monaco built-in', tone: 'apricot', glyph: 'blocks' },
      { title: 'Hackathons & Contests', note: 'Live trackers', tone: 'steel', glyph: 'arch' },
      { title: 'Two-Way Google Cal', note: 'PostgreSQL master', tone: 'sage', glyph: 'dots' },
    ],
  },
]

function BauhausGlyph({ type }) {
  const cls = `lp-bauhaus-card__glyph lp-bauhaus-card__glyph--${type}`
  switch (type) {
    case 'bars':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <path fill="currentColor" d="M8 22h72v12H20v10h60v12H8V44h60V34H8V22z" />
        </svg>
      )
    case 'rings':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <rect x="6" y="24" width="76" height="40" rx="20" fill="none" stroke="currentColor" strokeWidth="10" />
          <circle cx="28" cy="44" r="10" fill="currentColor" />
          <circle cx="60" cy="44" r="10" fill="currentColor" />
        </svg>
      )
    case 'pinwheel':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <path fill="currentColor" d="M44 10a34 34 0 0 1 34 34H44V10zm34 34a34 34 0 0 1-34 34V44h34zM44 78A34 34 0 0 1 10 44h34v34zM10 44A34 34 0 0 1 44 10v34H10z" opacity="0.92" />
          <circle cx="44" cy="44" r="12" fill="#AAC2AA" />
        </svg>
      )
    case 'ring-gap':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <circle cx="44" cy="44" r="28" fill="none" stroke="currentColor" strokeWidth="14" strokeDasharray="124 52" />
        </svg>
      )
    case 'timeline':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          {[8, 20, 32, 44, 56, 68, 80].map((x, i) => (
            <rect key={x} x={x} y={i % 2 === 0 ? 18 : 28} width="6" height={i % 2 === 0 ? 52 : 42} rx="2" fill="currentColor" />
          ))}
        </svg>
      )
    case 'wave':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <circle cx="14" cy="44" r="5" fill="currentColor" />
          <rect x="26" y="28" width="8" height="32" rx="4" fill="currentColor" />
          <rect x="40" y="16" width="8" height="56" rx="4" fill="currentColor" />
          <rect x="54" y="32" width="8" height="24" rx="4" fill="currentColor" />
          <circle cx="74" cy="44" r="5" fill="currentColor" />
        </svg>
      )
    case 'blocks':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <path fill="currentColor" d="M8 22h28v46H8V22zm34 0h38a23 23 0 0 1 0 46H42V22z" />
        </svg>
      )
    case 'arch':
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <path fill="currentColor" d="M12 72V44a32 32 0 0 1 64 0v28H58V44a14 14 0 0 0-28 0v28H12z" />
        </svg>
      )
    default:
      return (
        <svg className={cls} viewBox="0 0 88 88" aria-hidden="true">
          <circle cx="24" cy="28" r="12" fill="currentColor" />
          <circle cx="60" cy="28" r="12" fill="currentColor" />
          <circle cx="24" cy="62" r="12" fill="currentColor" />
          <rect x="48" y="50" width="24" height="24" rx="4" fill="currentColor" />
        </svg>
      )
  }
}

export function FeatureMatrix() {
  return (
    <section id="features" className="lp-matrix-section" aria-labelledby="features-heading">
      <div className="lp-wrap">
        <div className="lp-matrix-head" data-section-head>
          <span className="lp-hand">one workspace, zero duct tape</span>
          <h2 id="features-heading" className="lp-h2">
            Everything you need, at every stage of the week.
          </h2>
        </div>

        {CHAPTERS.map((chapter) => (
          <div key={chapter.pill} className="lp-chapter" data-chapter>
            <aside className="lp-chapter__aside" data-chapter-aside>
              <span className="lp-chapter__pill">{chapter.pill}</span>
              <h3 className="lp-h3">{chapter.heading}</h3>
            </aside>

            <div className="lp-chapter__cards">
              {chapter.cards.map((card) => (
                <article
                  key={card.title}
                  data-bauhaus-card
                  className={`lp-bauhaus-card lp-bauhaus-card--${card.tone}`}
                >
                  <div>
                    <h4 className="lp-bauhaus-card__title">{card.title}</h4>
                    <span className="lp-bauhaus-card__note">{card.note}</span>
                  </div>
                  <BauhausGlyph type={card.glyph} />
                </article>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}

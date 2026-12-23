import { ArrowUpRight } from 'lucide-react'

export function Footer({ onNavigate }) {
  const currentYear = new Date().getFullYear()

  return (
    <footer className="lp-outro">
      <div className="lp-outro__card" data-outro-card>
        <span className="lp-dot lp-dot--tl" />
        <span className="lp-dot lp-dot--tr" />
        <span className="lp-dot lp-dot--bl" />
        <span className="lp-dot lp-dot--br" />

        <h2 className="lp-outro__title">Start your stride here</h2>
        <p className="lp-outro__sub">
          One account, all your channels, one calm timetable
        </p>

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

      <div className="lp-footer-bar" data-footer-bar>
        <div className="lp-footer-bar__group">
          <a className="lp-footer-bar__link" href="#intake">Why Stride</a>
          <a className="lp-footer-bar__link" href="#features">Features</a>
          <a className="lp-footer-bar__link" href="#faq">FAQ</a>
        </div>
        <div className="lp-footer-bar__group lp-footer-bar__group--right">
          <button type="button" className="lp-footer-bar__link" onClick={() => onNavigate('/privacy')}>
            Privacy Policy
          </button>
          <button type="button" className="lp-footer-bar__link" onClick={() => onNavigate('/terms')}>
            Terms of Service
          </button>
        </div>
        <div>© Stride {currentYear}</div>
        <div className="lp-footer-bar__group lp-footer-bar__group--right">
          <button type="button" className="lp-footer-bar__link" onClick={() => onNavigate('/login')}>
            Sign in
          </button>
        </div>
      </div>
    </footer>
  )
}

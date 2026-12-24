import { useRef } from 'react'
import { useLoopsiiScroll } from './useLoopsiiScroll'
import { Nav } from './sections/Nav'
import { Hero } from './sections/Hero'
import { DistractionBand } from './sections/DistractionBand'
import { AppDemoStage } from './sections/AppDemoStage'
import { IntakeShowcase } from './sections/IntakeShowcase'
import { FeatureMatrix } from './sections/FeatureMatrix'
import { FAQ } from './sections/FAQ'
import { Footer } from './sections/Footer'
import './loopsii-base.css'
import './loopsii-hero.css'
import './loopsii-sections.css'
import './loopsii-features.css'
import './loopsii-motion.css'
import './loopsii-responsive.css'

export function LandingPage({ user, onNavigate }) {
  const rootRef = useRef(null)
  const { reducedMotion, navCompact, navDark, activeSection } = useLoopsiiScroll(rootRef)

  void user

  return (
    <div ref={rootRef} className="lp-page">
      <Nav
        onNavigate={onNavigate}
        reducedMotion={reducedMotion}
        compact={navCompact}
        darkBand={navDark}
        activeSection={activeSection}
      />
      <main id="main-content" tabIndex={-1}>
        <Hero reducedMotion={reducedMotion} />
        <DistractionBand />
        <AppDemoStage onNavigate={onNavigate} />
        <IntakeShowcase />
        <FeatureMatrix />
        <FAQ />
      </main>
      <Footer onNavigate={onNavigate} />
    </div>
  )
}

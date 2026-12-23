import { useEffect, useState } from 'react'
import Lenis from 'lenis'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)'
const SPY_SECTIONS = ['intake', 'features', 'faq']

function readReducedMotion() {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  return window.matchMedia(REDUCED_MOTION_QUERY).matches
}

function stripLenisClasses() {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  root.classList.remove('lenis', 'lenis-smooth', 'lenis-stopped', 'lenis-scrolling')
}

function wireHeroChoreography(root) {
  const heroHead = root.querySelectorAll('[data-hero-reveal]')
  if (heroHead.length) {
    gsap.fromTo(
      heroHead,
      { y: 28, opacity: 0 },
      { y: 0, opacity: 1, duration: 0.78, stagger: 0.1, ease: 'power3.out', clearProps: 'transform,opacity' },
    )
  }

  const tiles = root.querySelectorAll('[data-mosaic-tile]')
  if (tiles.length) {
    gsap.fromTo(
      tiles,
      { scale: 0.35, opacity: 0, rotate: -8 },
      {
        scale: 1,
        opacity: 1,
        rotate: 0,
        duration: 0.72,
        stagger: { amount: 0.65, from: 'center', grid: [3, 9] },
        ease: 'back.out(1.45)',
        clearProps: 'transform,opacity',
      },
    )
  }

  const mosaicBox = root.querySelector('[data-mosaic-box]')
  if (mosaicBox) {
    gsap.to(mosaicBox, {
      y: -26,
      ease: 'none',
      scrollTrigger: {
        trigger: mosaicBox,
        start: 'top 65%',
        end: 'bottom top',
        scrub: 0.6,
      },
    })
  }

  const leftRail = root.querySelector('[data-rail-left]')
  const rightRail = root.querySelector('[data-rail-right]')
  if (leftRail && rightRail && mosaicBox) {
    gsap.to(leftRail, {
      y: -22,
      ease: 'none',
      scrollTrigger: { trigger: mosaicBox, start: 'top 75%', end: 'bottom top', scrub: 0.6 },
    })
    gsap.to(rightRail, {
      y: 22,
      ease: 'none',
      scrollTrigger: { trigger: mosaicBox, start: 'top 75%', end: 'bottom top', scrub: 0.6 },
    })
  }
}

function wireDistractionChoreography(root) {
  const section = root.querySelector('#distraction')
  if (!section) return

  const leftHeading = section.querySelector('[data-dark-left]')
  const rightHeading = section.querySelector('[data-dark-right]')
  const leftParen = section.querySelector('[data-paren-left]')
  const rightParen = section.querySelector('[data-paren-right]')
  const pills = section.querySelectorAll('[data-chaos-pill]')

  const tl = gsap.timeline({
    scrollTrigger: {
      trigger: section,
      start: 'top 78%',
      end: 'top 20%',
      toggleActions: 'play none none reverse',
    },
  })

  if (leftHeading) {
    tl.fromTo(leftHeading, { x: -42, opacity: 0 }, { x: 0, opacity: 1, duration: 0.65, ease: 'power3.out' }, 0)
  }
  if (rightHeading) {
    tl.fromTo(rightHeading, { x: 42, opacity: 0 }, { x: 0, opacity: 1, duration: 0.65, ease: 'power3.out' }, 0.08)
  }
  if (leftParen) {
    tl.fromTo(leftParen, { x: 34, opacity: 0, scale: 0.8 }, { x: 0, opacity: 1, scale: 1, duration: 0.7, ease: 'back.out(1.4)' }, 0.1)
  }
  if (rightParen) {
    tl.fromTo(rightParen, { x: -34, opacity: 0, scale: 0.8 }, { x: 0, opacity: 1, scale: 1, duration: 0.7, ease: 'back.out(1.4)' }, 0.1)
  }
  if (pills.length) {
    tl.fromTo(
      pills,
      { y: 26, scale: 0.72, opacity: 0 },
      { y: 0, scale: 1, opacity: 1, duration: 0.58, stagger: 0.08, ease: 'back.out(1.6)', clearProps: 'transform' },
      0.16,
    )
  }

  // Scrubbed parenthesis expansion on scroll through the dark band
  if (leftParen && rightParen) {
    gsap.to(leftParen, {
      x: -16,
      ease: 'none',
      scrollTrigger: { trigger: section, start: 'top 45%', end: 'bottom 20%', scrub: 0.6 },
    })
    gsap.to(rightParen, {
      x: 16,
      ease: 'none',
      scrollTrigger: { trigger: section, start: 'top 45%', end: 'bottom 20%', scrub: 0.6 },
    })
  }
}

function wireDemoAndOrbitChoreography(root) {
  const demoPlate = root.querySelector('[data-demo-plate]')
  if (demoPlate) {
    gsap.fromTo(
      demoPlate,
      { scale: 0.93, y: 28 },
      {
        scale: 1,
        y: 0,
        ease: 'none',
        scrollTrigger: { trigger: demoPlate, start: 'top 90%', end: 'top 35%', scrub: 0.55 },
      },
    )
  }

  const demoWin = root.querySelector('[data-demo-window]')
  if (demoWin) {
    gsap.fromTo(
      demoWin,
      { y: 48, scale: 0.92, rotateX: 5 },
      {
        y: 0,
        scale: 1,
        rotateX: 0,
        transformPerspective: 1100,
        ease: 'none',
        scrollTrigger: { trigger: demoWin, start: 'top 92%', end: 'top 30%', scrub: 0.5 },
      },
    )
  }

  const demoDock = root.querySelector('[data-demo-dock]')
  if (demoDock) {
    gsap.fromTo(
      demoDock,
      { y: 18, scale: 0.86, opacity: 0 },
      {
        y: 0,
        scale: 1,
        opacity: 1,
        duration: 0.62,
        ease: 'back.out(1.7)',
        scrollTrigger: { trigger: demoDock, start: 'top 94%', toggleActions: 'play none none reverse' },
      },
    )
  }

  const orbitRing = root.querySelector('[data-orbit-ring]')
  if (orbitRing) {
    gsap.fromTo(
      orbitRing,
      { scale: 0.84, opacity: 0.25 },
      {
        scale: 1,
        opacity: 1,
        ease: 'none',
        scrollTrigger: { trigger: orbitRing, start: 'top 90%', end: 'top 36%', scrub: 0.55 },
      },
    )
  }

  const orbitLeft = root.querySelector('[data-orbit-left]')
  const orbitRight = root.querySelector('[data-orbit-right]')
  if (orbitLeft && orbitRight && orbitRing) {
    gsap.fromTo(
      orbitLeft,
      { x: -34, opacity: 0 },
      {
        x: 0,
        opacity: 1,
        duration: 0.65,
        ease: 'power3.out',
        scrollTrigger: { trigger: orbitRing, start: 'top 78%', toggleActions: 'play none none reverse' },
      },
    )
    gsap.fromTo(
      orbitRight,
      { x: 34, opacity: 0 },
      {
        x: 0,
        opacity: 1,
        duration: 0.65,
        ease: 'power3.out',
        scrollTrigger: { trigger: orbitRing, start: 'top 78%', toggleActions: 'play none none reverse' },
      },
    )
  }

  const triageRows = root.querySelectorAll('[data-triage-row]')
  if (triageRows.length) {
    gsap.fromTo(
      triageRows,
      { y: 22, opacity: 0 },
      {
        y: 0,
        opacity: 1,
        duration: 0.52,
        stagger: 0.09,
        ease: 'power2.out',
        scrollTrigger: { trigger: triageRows[0], start: 'top 86%', toggleActions: 'play none none reverse' },
      },
    )
  }
}

function wireMatrixFaqOutroChoreography(root) {
  const heads = root.querySelectorAll('[data-section-head]')
  heads.forEach((head) => {
    gsap.fromTo(
      head,
      { y: 28, opacity: 0 },
      {
        y: 0,
        opacity: 1,
        duration: 0.64,
        ease: 'power3.out',
        scrollTrigger: { trigger: head, start: 'top 86%', toggleActions: 'play none none reverse' },
      },
    )
  })

  const chapters = root.querySelectorAll('[data-chapter]')
  chapters.forEach((chapter) => {
    const aside = chapter.querySelector('[data-chapter-aside]')
    const cards = chapter.querySelectorAll('[data-bauhaus-card]')
    if (aside) {
      gsap.fromTo(
        aside,
        { x: -24, opacity: 0 },
        {
          x: 0,
          opacity: 1,
          duration: 0.6,
          ease: 'power3.out',
          scrollTrigger: { trigger: chapter, start: 'top 88%', toggleActions: 'play none none reverse' },
        },
      )
    }
    if (cards.length) {
      gsap.fromTo(
        cards,
        { y: 42, scale: 0.92, opacity: 0 },
        {
          y: 0,
          scale: 1,
          opacity: 1,
          duration: 0.62,
          stagger: 0.11,
          ease: 'back.out(1.25)',
          clearProps: 'transform',
          scrollTrigger: { trigger: chapter, start: 'top 88%', toggleActions: 'play none none reverse' },
        },
      )
    }
  })

  const faqItems = root.querySelectorAll('[data-faq-item]')
  if (faqItems.length) {
    gsap.fromTo(
      faqItems,
      { y: 18, opacity: 0 },
      {
        y: 0,
        opacity: 1,
        duration: 0.48,
        stagger: 0.07,
        ease: 'power2.out',
        scrollTrigger: { trigger: faqItems[0], start: 'top 88%', toggleActions: 'play none none reverse' },
      },
    )
  }

  const outroCard = root.querySelector('[data-outro-card]')
  if (outroCard) {
    gsap.fromTo(
      outroCard,
      { y: 44, scale: 0.93, opacity: 0 },
      {
        y: 0,
        scale: 1,
        opacity: 1,
        duration: 0.72,
        ease: 'power3.out',
        scrollTrigger: { trigger: outroCard, start: 'top 86%', toggleActions: 'play none none reverse' },
      },
    )
  }

  const footerBar = root.querySelector('[data-footer-bar]')
  if (footerBar) {
    gsap.fromTo(
      footerBar,
      { y: 24, opacity: 0 },
      {
        y: 0,
        opacity: 1,
        duration: 0.58,
        ease: 'power2.out',
        scrollTrigger: { trigger: footerBar, start: 'top 95%', toggleActions: 'play none none reverse' },
      },
    )
  }
}

export function useLoopsiiScroll(rootRef) {
  const [reducedMotion, setReducedMotion] = useState(readReducedMotion)
  const [navCompact, setNavCompact] = useState(false)
  const [navDark, setNavDark] = useState(false)
  const [activeSection, setActiveSection] = useState('')

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return undefined
    const media = window.matchMedia(REDUCED_MOTION_QUERY)
    const onChange = () => setReducedMotion(media.matches)
    onChange()
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  useEffect(() => {
    if (typeof window === 'undefined') return undefined
    const onScroll = () => {
      setNavCompact(window.scrollY > 120)

      const darkBand = document.getElementById('distraction')
      if (darkBand) {
        const rect = darkBand.getBoundingClientRect()
        setNavDark(rect.top <= 48 && rect.bottom >= 48)
      } else {
        setNavDark(false)
      }

      let current = ''
      for (const id of SPY_SECTIONS) {
        const el = document.getElementById(id)
        if (!el) continue
        const rect = el.getBoundingClientRect()
        if (rect.top <= 180) current = `#${id}`
      }
      setActiveSection(current)
    }
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  useEffect(() => {
    if (typeof document === 'undefined') return undefined
    const root = document.documentElement
    root.setAttribute('data-motion', reducedMotion ? 'reduced' : 'on')

    if (reducedMotion || !rootRef.current) {
      stripLenisClasses()
      return () => {
        root.removeAttribute('data-motion')
        stripLenisClasses()
      }
    }

    gsap.registerPlugin(ScrollTrigger)

    const lenis = new Lenis({
      duration: 1.08,
      smoothWheel: true,
    })

    const onLenisScroll = () => ScrollTrigger.update()
    lenis.on('scroll', onLenisScroll)

    const rafFn = (time) => lenis.raf(time * 1000)
    gsap.ticker.add(rafFn)
    gsap.ticker.lagSmoothing(0)

    const ctx = gsap.context(() => {
      wireHeroChoreography(rootRef.current)
      wireDistractionChoreography(rootRef.current)
      wireDemoAndOrbitChoreography(rootRef.current)
      wireMatrixFaqOutroChoreography(rootRef.current)
    }, rootRef)

    return () => {
      ctx.revert()
      gsap.ticker.remove(rafFn)
      ScrollTrigger.getAll().forEach((trigger) => trigger.kill())
      lenis.off('scroll', onLenisScroll)
      lenis.stop()
      lenis.destroy()
      stripLenisClasses()
      root.removeAttribute('data-motion')
    }
  }, [reducedMotion, rootRef])

  return { reducedMotion, navCompact, navDark, activeSection }
}

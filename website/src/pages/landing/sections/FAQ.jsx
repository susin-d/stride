import { useState } from 'react'
import { Plus } from 'lucide-react'
import { faqs } from '../data'

export function FAQ() {
  const [openIdx, setOpenIdx] = useState(0)

  return (
    <section id="faq" className="lp-faq-section lp-grid-paper" aria-labelledby="faq-heading">
      <div className="lp-wrap lp-faq-split">
        <div data-section-head>
          <span className="lp-hand">FAQ</span>
          <h2 id="faq-heading" className="lp-h2">
            Good questions, straight answers.
          </h2>
        </div>

        <div className="lp-faq-list">
          {faqs.map((item, idx) => {
            const isOpen = openIdx === idx
            return (
              <div
                key={item.q}
                data-faq-item
                className={`lp-faq-item${isOpen ? ' is-open' : ''}`}
              >
                <button
                  type="button"
                  className="lp-faq-trigger"
                  aria-expanded={isOpen}
                  onClick={() => setOpenIdx(isOpen ? -1 : idx)}
                >
                  <span>{item.q}</span>
                  <Plus size={18} className="lp-faq-icon" aria-hidden="true" />
                </button>
                <div className="lp-faq-panel" aria-hidden={!isOpen}>
                  <div className="lp-faq-panel__inner">
                    <p className="lp-faq-answer">{item.a}</p>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}

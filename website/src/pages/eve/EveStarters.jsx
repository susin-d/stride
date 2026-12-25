import { CalendarCheck, FileText, Globe, ListChecks, Presentation, Search } from 'lucide-react'

const STARTERS = [
  { Icon: CalendarCheck, title: 'Plan my day', text: 'Fit my open tasks into my free time', prompt: 'Look at my open tasks and calendar, then plan my day.' },
  { Icon: ListChecks, title: 'Catch me up', text: 'Deadlines, overdue tasks and next steps', prompt: 'What is overdue, what is due soon, and what should I do next?' },
  { Icon: FileText, title: 'Write a document', text: 'A report, proposal or letter for Word', prompt: '/document ' },
  { Icon: Presentation, title: 'Make a presentation', text: 'Slides with notes for PowerPoint', prompt: '/presentation ' },
  { Icon: Globe, title: 'Build a website', text: 'Pages with a live preview to download', prompt: '/website ' },
  { Icon: Search, title: 'Look something up', text: 'Search the web and summarize', prompt: 'Search the web and summarize what is new about ' },
]

/** Shown in an empty chat. Choosing one fills the message field, so it can be changed before sending. */
export function EveStarters({ onChoose }) {
  return (
    <section className="eve-starters" aria-labelledby="eve-starters-title">
      <h2 id="eve-starters-title">What can I help you with?</h2>
      <ul>
        {STARTERS.map(({ Icon, title, text, prompt }) => (
          <li key={title}>
            <button type="button" onClick={() => onChoose(prompt)}>
              <Icon size={18} aria-hidden="true" />
              <span><strong>{title}</strong><small>{text}</small></span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

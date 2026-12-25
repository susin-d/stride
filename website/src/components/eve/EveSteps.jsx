import '../../styles/components/eve-steps.css'
import '../../styles/components/eve-results.css'
import { useState } from 'react'
import { Check, ChevronDown, LoaderCircle, TriangleAlert } from 'lucide-react'
import { describeStep, imagePaths, madeArtifacts, summarizeSteps } from '../../utils/eveSteps'
import { ArtifactCard } from './results/ArtifactCard'
import { openResult } from './results/openResult'
import { EveImage } from './EveImage'

const STATUS_ICONS = { running: LoaderCircle, done: Check, failed: TriangleAlert }

function StatusIcon({ status }) {
  const Icon = STATUS_ICONS[status]
  return <Icon size={13} className={`eve-step-icon ${status}`} aria-hidden="true" />
}

/** What Eve did for a reply: one line that opens to the single steps, and what she made. */
export function EveSteps({ steps: rawSteps, onOpenResult = openResult }) {
  const [isOpen, setIsOpen] = useState(false)
  const steps = (rawSteps ?? []).map(describeStep)
  if (!steps.length) return null
  const isRunning = steps.some((step) => step.status === 'running')

  return (
    <div className="eve-steps">
      <button type="button" className="eve-steps-toggle" onClick={() => setIsOpen((open) => !open)} aria-expanded={isOpen}>
        <StatusIcon status={isRunning ? 'running' : steps.some((step) => step.status === 'failed') ? 'failed' : 'done'} />
        <span role="status">{summarizeSteps(steps)}</span>
        <ChevronDown size={13} className="eve-steps-chevron" aria-hidden="true" />
      </button>
      {isOpen && (
        <ol className="eve-steps-list">
          {steps.map((step) => (
            <li key={step.id}>
              <StatusIcon status={step.status} />
              <div>
                <span className="eve-step-label">{step.label}</span>
                {step.detail && <span className="eve-step-detail">{step.detail}</span>}
                {step.error && <span className="eve-step-error">{step.error}</span>}
              </div>
            </li>
          ))}
        </ol>
      )}
      {madeArtifacts(steps).map((artifact) => (
        <ArtifactCard key={artifact.id} artifact={artifact} onOpen={onOpenResult} />
      ))}
      {imagePaths(steps).map((path) => <EveImage key={path} path={path} />)}
    </div>
  )
}

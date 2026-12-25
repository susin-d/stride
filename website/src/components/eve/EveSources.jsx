import '../../styles/components/eve-results.css'
import { Globe } from 'lucide-react'
import { describeStep, webSources } from '../../utils/eveSteps'
import { SourceList } from './results/SourceList'

/** The web pages behind a reply. */
export function EveSources({ steps }) {
  const sources = webSources((steps ?? []).map(describeStep))
  if (!sources.length) return null
  return (
    <details className="eve-sources">
      <summary><Globe size={13} aria-hidden="true" /> {sources.length === 1 ? '1 source' : `${sources.length} sources`}</summary>
      <SourceList sources={sources} />
    </details>
  )
}

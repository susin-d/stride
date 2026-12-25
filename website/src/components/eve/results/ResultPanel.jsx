import '../../../styles/components/eve-results.css'
import { ArtifactPanel } from './ArtifactPanel'
import { closeResult, useOpenedResult } from './openResult'

/** What Eve made, beside the chat. On small screens it covers the chat. */
export function ResultPanel() {
  const opened = useOpenedResult()
  if (!opened) return null
  return <ArtifactPanel key={opened.id} id={opened.id} latestVersion={opened.version} onClose={closeResult} />
}

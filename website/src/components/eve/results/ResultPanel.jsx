import '../../../styles/components/eve-results.css'
import { ArtifactPanel } from './ArtifactPanel'
import { ProjectPanel } from './ProjectPanel'
import { closeResult, hasRoomBesideChat, useOpenedResult } from './openResult'

/** What Eve made, beside the chat. On small screens it covers the chat. */
export function ResultPanel({ onNavigate, onAsk }) {
  const opened = useOpenedResult()
  if (!opened) return null
  const ask = (request, attachments) => {
    onAsk(request, attachments)
    if (!hasRoomBesideChat()) closeResult()
  }
  if (opened.type === 'project') {
    return <ProjectPanel key={opened.id} id={opened.id} change={opened.version} onNavigate={onNavigate} onClose={closeResult} />
  }
  return <ArtifactPanel key={opened.id} id={opened.id} latestVersion={opened.version} onAsk={ask} onClose={closeResult} />
}

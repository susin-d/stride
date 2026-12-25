import { useEffect, useState } from 'react'
import { Check, CircleCheck, Download, Hammer, MessageSquare, PanelRightOpen } from 'lucide-react'
import { downloadStudioProject, getStudioProject, setPlanStatus } from '../../../lib/studioApi'
import { Alert } from '../../ui'
import { openResult } from './openResult'

const approvedMessage = (projectId) =>
  `I approve the plan for project "${projectId}". Please build it now using write_studio_files.`

/**
 * The plan of a website or app. Eve can only write files after the user approved it here;
 * she has no tool for that herself.
 */
export function BuildPlanCard({ plan, onReply, onChangePlan }) {
  const [project, setProject] = useState(null)
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  useEffect(() => {
    let isCurrent = true
    getStudioProject(plan.project_id)
      .then((loaded) => { if (isCurrent) setProject(loaded) })
      .catch((loadError) => { if (isCurrent) setError(loadError.message) })
    return () => { isCurrent = false }
  }, [plan.project_id])

  const decide = async (status, afterwards) => {
    setIsSaving(true)
    setError('')
    try {
      setProject(await setPlanStatus(plan.project_id, status))
      afterwards()
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setIsSaving(false)
    }
  }

  const details = project?.plan
  // A later plan of the same project replaced this one
  const isLatest = details?.title === plan.title
  const isOpen = isLatest && project.plan_status === 'proposed'

  return (
    <section className="eve-plan-card" aria-label={`Plan: ${plan.title}`} aria-busy={isSaving}>
      <header>
        <Hammer size={18} aria-hidden="true" />
        <span>
          <strong>{plan.title}</strong>
          {isLatest && details.stack && <small>{details.stack}</small>}
        </span>
      </header>
      {isLatest && details.summary && <p>{details.summary}</p>}
      {isLatest && details.files?.length > 0 && (
        <details open={isOpen && details.files.length <= 6}>
          <summary>{details.files.length} {details.files.length === 1 ? 'file' : 'files'}</summary>
          <ul>
            {details.files.map(({ path, purpose }) => (
              <li key={path}><code>{path}</code>{purpose && <span>{purpose}</span>}</li>
            ))}
          </ul>
        </details>
      )}
      {error && <Alert variant="error">{error}</Alert>}
      {isOpen && (
        <footer>
          <button type="button" className="primary-button" disabled={isSaving} onClick={() => decide('approved', () => onReply(approvedMessage(plan.project_id)))}>
            <Check size={14} aria-hidden="true" /> Approve and build
          </button>
          <button type="button" className="secondary-button" disabled={isSaving} onClick={() => decide('rejected', () => onChangePlan('Change the plan: '))}>
            <MessageSquare size={14} aria-hidden="true" /> Ask for changes
          </button>
        </footer>
      )}
      {project && !isOpen && (
        <p className="eve-plan-state">
          {!isLatest && 'Replaced by a newer plan'}
          {isLatest && project.plan_status === 'approved' && (
            <>
              <CircleCheck size={14} aria-hidden="true" /> You approved this plan
              <button
                type="button"
                className="secondary-button"
                onClick={() => openResult({ type: 'project', id: plan.project_id })}
              >
                <PanelRightOpen size={14} aria-hidden="true" /> Preview
              </button>
              <button
                type="button"
                className="icon-button"
                onClick={() => downloadStudioProject({ id: plan.project_id, name: project.name || plan.title }).catch((err) => setError(err.message))}
                aria-label={`Download ${project.name || plan.title} as ZIP`}
                title="Download ZIP"
              >
                <Download size={14} aria-hidden="true" />
              </button>
            </>
          )}
          {isLatest && project.plan_status === 'rejected' && 'You asked for changes'}
        </p>
      )}
    </section>
  )
}

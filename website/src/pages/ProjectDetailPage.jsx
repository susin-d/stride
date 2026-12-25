import "../styles/pages/project-detail.css"
import "../styles/pages/project-lifecycle.css"
import { useState } from 'react'
import {
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  GitBranch,
  Minus,
  Pencil,
  Plus,
  Save,
  Trash2,
  Users,
} from 'lucide-react'
import { deleteProject, loadProject, restoreProject, updateProject } from '../lib/workspaceApi'
import { ConfirmDialog, CustomDropdown, Modal, UndoAction, PageTemplate } from '../components/ui'
import { LinkedRecords } from '../components/links/LinkedRecords'
import { ProjectLifecycleCard } from '../components/ProjectLifecycleCard'
import {
  getStatusForPhase,
  PROJECT_LIFECYCLE_PHASES,
} from '../utils/projectLifecycle'

export function ProjectDetailPage({ project, onBack, onSave }) {
  const [editOpen, setEditOpen] = useState(false)
  const [form, setForm] = useState({})
  const [saving, setSaving] = useState(false)
  const [phaseSaving, setPhaseSaving] = useState(false)
  const [deleteRequested, setDeleteRequested] = useState(false)
  const [removed, setRemoved] = useState(false)
  const [error, setError] = useState('')
  const updatedAt = new Date(project.updatedAt)
  const followsTasks = project.taskCount > 0

  const openEditor = () => {
    setForm({
      name: project.name,
      description: project.description,
      status: project.status,
      progress: project.progress,
      members: project.members,
      technologies: (project.technologies || []).join(', '),
      githubUrl: project.githubUrl,
      liveUrl: project.liveUrl,
      lifecyclePhase: project.lifecyclePhase,
    })
    setEditOpen(true)
  }

  const updateField = (field, value) => {
    setForm((current) => ({ ...current, [field]: value }))
  }

  const saveProject = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    const updatedPayload = {
      name: form.name,
      description: form.description,
      status: form.status,
      ...(!followsTasks && { progress: Number(form.progress) }),
      members: Number(form.members),
      technologies: form.technologies
        .split(',')
        .map((technology) => technology.trim())
        .filter(Boolean),
      githubUrl: form.githubUrl,
      liveUrl: form.liveUrl,
      lifecyclePhase: form.lifecyclePhase,
    }
    try {
      const updated = await updateProject(project.id, updatedPayload)
      onSave(updated)
      setEditOpen(false)
    } catch (err) {
      setError(err.message || 'Failed to update project.')
    } finally {
      setSaving(false)
    }
  }

  const handleStatusChange = async (newStatus) => {
    try {
      const updated = await updateProject(project.id, { status: newStatus })
      onSave(updated)
    } catch (err) {
      setError(err.message || 'Failed to update status.')
    }
  }

  const handleProgressAdjust = async (delta) => {
    const newProgress = Math.min(
      100,
      Math.max(0, (Number(project.progress) || 0) + delta),
    )
    try {
      const updated = await updateProject(project.id, { progress: newProgress })
      onSave(updated)
    } catch (err) {
      setError(err.message || 'Failed to update progress.')
    }
  }

  const handleLifecycleChange = async (newPhase) => {
    setPhaseSaving(true)
    try {
      const updated = await updateProject(project.id, {
        lifecyclePhase: newPhase,
        status: getStatusForPhase(newPhase),
      })
      onSave(updated)
    } catch (err) {
      setError(err.message || 'Failed to update lifecycle phase.')
    } finally {
      setPhaseSaving(false)
    }
  }

  const handleDelete = async () => {
    setDeleteRequested(true)
  }

  const confirmDelete = async () => {
    await deleteProject(project.id)
    setDeleteRequested(false)
    setRemoved(true)
  }

  const memberCount = Number(project.members) || 0

  if (removed) {
    return (
      <PageTemplate
        title={project.name}
        onBack={onBack}
        backLabel="Back to projects"
        notices={
          <UndoAction title={`Removed “${project.name}”`} onDismiss={onBack} onUndo={async () => {
            onSave(await restoreProject(project.id))
            setRemoved(false)
          }} />
        }
      />
    )
  }

  return (
    <PageTemplate
      onBack={onBack}
      backLabel="Back to projects"
      title={project.name}
      description={project.description}
      actions={
        <>
          <CustomDropdown
            value={project.status}
            onChange={handleStatusChange}
            ariaLabel="Change project status"
            options={['Planning', 'Active', 'On hold', 'Completed'].map((val) => ({
              value: val,
              label: val,
            }))}
          />
          <div className="project-page-links">
            <button className="project-edit-button" type="button" onClick={openEditor}>
              <Pencil size={15} />
              Edit
            </button>
            <button className="secondary-button" type="button" onClick={handleDelete}>
              <Trash2 size={15} />
              Delete
            </button>
            {project.githubUrl && (
              <a href={project.githubUrl} target="_blank" rel="noreferrer">
                <GitBranch size={15} />
                GitHub
              </a>
            )}
            {project.liveUrl && (
              <a
                className="live-link"
                href={project.liveUrl}
                target="_blank"
                rel="noreferrer"
              >
                <ExternalLink size={15} />
                Live site
              </a>
            )}
          </div>
        </>
      }
      notices={error && (
        <div className="project-page-error" role="alert">
          {error}
        </div>
      )}
      overlays={
        <>
          <Modal
            isOpen={editOpen}
            onClose={() => setEditOpen(false)}
            className="project-edit-modal"
            subtitle="Project"
            title="Edit project"
          >
            <form className="project-edit-form" onSubmit={saveProject}>
              <label>
                Project name
                <input
                  value={form.name}
                  onChange={(event) => updateField('name', event.target.value)}
                  required
                  data-modal-initial-focus
                />
              </label>
                  <label>
                    Description
                    <textarea
                      value={form.description}
                      onChange={(event) =>
                        updateField('description', event.target.value)
                      }
                      rows="3"
                    />
                  </label>
                  <div className="project-edit-form-row">
                    <label>
                      Status
                      <select
                        value={form.status}
                        onChange={(event) =>
                          updateField('status', event.target.value)
                        }
                      >
                        <option>Planning</option>
                        <option>Active</option>
                        <option>On hold</option>
                        <option>Completed</option>
                      </select>
                    </label>
                    <label>
                      Lifecycle phase
                      <select
                        value={form.lifecyclePhase}
                        onChange={(event) =>
                          updateField('lifecyclePhase', event.target.value)
                        }
                      >
                        {PROJECT_LIFECYCLE_PHASES.map((phase) => (
                          <option key={phase.id} value={phase.id}>
                            {phase.label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Progress
                      <input
                        type="number"
                        min="0"
                        max="100"
                        value={form.progress}
                        disabled={followsTasks}
                        title={followsTasks ? 'Follows from the linked tasks' : undefined}
                        onChange={(event) =>
                          updateField('progress', event.target.value)
                        }
                      />
                    </label>
                    <label>
                      Team members
                      <input
                        type="number"
                        min="1"
                        value={form.members}
                        onChange={(event) =>
                          updateField('members', event.target.value)
                        }
                      />
                    </label>
                  </div>
                  <label>
                    Technologies
                    <input
                      value={form.technologies}
                      onChange={(event) =>
                        updateField('technologies', event.target.value)
                      }
                      placeholder="React, Vite, CSS"
                    />
                  </label>
                  <label>
                    GitHub URL
                    <input
                      type="url"
                      value={form.githubUrl}
                      onChange={(event) =>
                        updateField('githubUrl', event.target.value)
                      }
                    />
                  </label>
                  <label>
                    Live site URL
                    <input
                      type="url"
                      value={form.liveUrl}
                      onChange={(event) =>
                        updateField('liveUrl', event.target.value)
                      }
                    />
                  </label>

                  <div className="todo-modal-actions">
                    <button
                      className="secondary-button"
                      type="button"
                      onClick={() => setEditOpen(false)}
                    >
                      Cancel
                    </button>
                    <button
                      className="primary-button project-save-button"
                      type="submit"
                      disabled={saving}
                    >
                      <Save size={16} />
                      {saving ? 'Saving…' : 'Save changes'}
                    </button>
                  </div>
                </form>
          </Modal>
          <ConfirmDialog
            isOpen={deleteRequested}
            title="Delete project?"
            message={`“${project.name}” will be removed. You can undo this after removal.`}
            confirmLabel="Delete project"
            onCancel={() => setDeleteRequested(false)}
            onConfirm={confirmDelete}
          />
        </>
      }
    >
      <div className="project-page-grid">
        <article className="project-overview-card">
          <div className="project-overview-heading">
            <div>
              <p>Current progress</p>
              <h2>{project.progress}% complete</h2>
            </div>
            <CheckCircle2 size={22} />
          </div>
          <div
            className="project-progress project-page-progress"
            role="progressbar"
            aria-label={`${project.name} progress`}
            aria-valuemin="0"
            aria-valuemax="100"
            aria-valuenow={project.progress}
          >
            <span style={{ width: `${project.progress}%` }} />
          </div>

          {followsTasks ? (
            <p className="project-task-progress">{project.tasksDone} of {project.taskCount} linked tasks done</p>
          ) : <div
            className="project-progress-actions project-progress-actions-detail"
          >
            <button
              type="button"
              className="project-quick-progress-btn"
              onClick={() => handleProgressAdjust(-10)}
              disabled={project.progress <= 0}
              title="Decrease progress by 10%"
            >
              <Minus size={12} /> -10%
            </button>
            <button
              type="button"
              className="project-quick-progress-btn"
              onClick={() => handleProgressAdjust(10)}
              disabled={project.progress >= 100}
              title="Increase progress by 10%"
            >
              <Plus size={12} /> +10%
            </button>
            <button
              type="button"
              className="project-quick-progress-btn"
              onClick={() => handleProgressAdjust(100 - project.progress)}
              disabled={project.progress >= 100}
              title="Mark as 100% complete"
            >
              Mark complete
            </button>
          </div>}
        </article>

        <article className="project-overview-card">
          <p className="project-card-label">Project details</p>
          <div className="project-page-details">
            <div>
              <Users size={17} />
              <span>Team</span>
              <strong>{memberCount} {memberCount === 1 ? 'member' : 'members'}</strong>
            </div>
            <div>
              <CalendarClock size={17} />
              <span>Last updated</span>
              <strong>
                {updatedAt.toLocaleDateString(undefined, {
                  month: 'long',
                  day: 'numeric',
                  year: 'numeric',
                })}
              </strong>
            </div>
          </div>
        </article>

        <article className="project-overview-card project-tech-card">
          <p className="project-card-label">Technologies</p>
          <div className="project-page-tags">
            {project.technologies && project.technologies.length ? (
              project.technologies.map((technology) => (
                <span key={technology}>{technology}</span>
              ))
            ) : (
              <span className="project-no-technologies">
                No technologies added
              </span>
            )}
          </div>
        </article>
      </div>
      <ProjectLifecycleCard
        phase={project.lifecyclePhase}
        onPhaseChange={handleLifecycleChange}
        saving={phaseSaving}
      />
      {project.source === 'manual' && (
        <LinkedRecords kind="projects" recordId={project.id} onChanged={async () => onSave(await loadProject(project.id))} />
      )}
    </PageTemplate>
  )
}

/** Projects page — single responsibility: orchestrate project list, filters and dialogs. */
import '../../styles/pages/projects-list.css'
import '../../styles/pages/project-cards.css'
import { useState } from 'react'
import { LayoutGrid, List, Plus, Search, SlidersHorizontal } from 'lucide-react'
import { createProject, deleteProject, restoreProject, updateProject } from '../../lib/workspaceApi'
import { ConfirmDialog, UndoAction, CustomDropdown, EmptyState, FilterBar, SearchBar, PageTemplate } from '../../components/ui'
import { usePersistentState } from '../../hooks/usePersistentState'
import { PROJECTS_SORT_KEY, PROJECTS_STATUS_KEY, PROJECTS_VIEW_KEY } from '../../lib/storageKeys'
import { emptyProject } from './constants'
import { useProjectFilters } from './useProjectFilters'
import { ProjectMetrics } from './ProjectMetrics'
import { ProjectGridCard } from './ProjectGridCard'
import { ProjectListCard } from './ProjectListCard'
import { ProjectFormModal } from './ProjectFormModal'

export function ProjectsPage({ projects, setProjects, onOpenProject, canLoadMore, loadingMore, onLoadMore }) {
  const [openProjects, setOpenProjects] = useState(() => new Set([projects[0]?.id]))
  const [viewMode, setViewMode] = usePersistentState(PROJECTS_VIEW_KEY, 'grid')
  const [formOpen, setFormOpen] = useState(false)
  const [form, setForm] = useState(emptyProject)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [deleteId, setDeleteId] = useState(null)
  const [removed, setRemoved] = useState(null)
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = usePersistentState(PROJECTS_STATUS_KEY, 'All')
  const [sortOrder, setSortOrder] = usePersistentState(PROJECTS_SORT_KEY, 'updated')

  const { statusCounts, filteredProjects, hasFilters } = useProjectFilters({ projects, query, statusFilter, sortOrder })

  const resetFilters = () => {
    setQuery('')
    setStatusFilter('All')
    setSortOrder('updated')
  }

  const toggleProject = (projectId) => {
    setOpenProjects((current) => {
      const next = new Set(current)
      if (next.has(projectId)) next.delete(projectId)
      else next.add(projectId)
      return next
    })
  }

  const submitProject = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      const project = await createProject({
        ...form,
        technologies: form.technologies
          .split(',')
          .map((item) => item.trim())
          .filter(Boolean),
      })
      setProjects((current) => [project, ...current])
      setForm(emptyProject)
      setFormOpen(false)
    } catch (submitError) {
      setError(submitError.message)
    } finally {
      setSaving(false)
    }
  }

  const handleQuickProgress = async (event, project, delta) => {
    event.stopPropagation()
    const newProgress = Math.min(100, Math.max(0, (Number(project.progress) || 0) + delta))
    try {
      const updated = await updateProject(project.id, { progress: newProgress })
      setProjects((current) => current.map((item) => (item.id === project.id ? updated : item)))
    } catch (err) {
      setError(err.message || 'Failed to update progress')
    }
  }

  const handleDelete = async (event, projectId) => {
    event.stopPropagation()
    setDeleteId(projectId)
  }

  const confirmDelete = async () => {
    const record = projects.find((record) => record.id === deleteId)
    if (!record) return
    await deleteProject(record.id)
    setProjects((current) => current.filter((entry) => entry.id !== record.id))
    setRemoved(record)
    setDeleteId(null)
  }

  const undoRemoval = async () => {
    const restored = await restoreProject(removed.id)
    setProjects((current) => current.some((entry) => entry.id === restored.id) ? current : [restored, ...current])
    setRemoved((current) => current?.id === restored.id ? null : current)
  }

  return (
    <PageTemplate
      title="Projects"
      notices={removed && <UndoAction key={removed.id} title={`Removed “${removed.name}”`} onUndo={undoRemoval} onDismiss={() => setRemoved(null)} />}
      toolbar={
        <FilterBar
          search={<SearchBar value={query} onChange={setQuery} placeholder="Search projects, tools, or descriptions" ariaLabel="Search projects" />}
          filters={
            <>
              <SlidersHorizontal size={15} className="text-muted" aria-hidden="true" />
              <CustomDropdown
                value={statusFilter}
                onChange={setStatusFilter}
                ariaLabel="Filter by status"
                options={['All', 'Active', 'Planning', 'On hold', 'Completed'].map((value) => ({
                  value,
                  label: value === 'All' ? 'All statuses' : value,
                }))}
              />
              <CustomDropdown
                value={sortOrder}
                onChange={setSortOrder}
                ariaLabel="Sort projects"
                options={[
                  { value: 'updated', label: 'Recently updated' },
                  { value: 'progress', label: 'Progress' },
                  { value: 'name', label: 'Name' },
                ]}
              />
            </>
          }
          actions={
            <>
              <div className="project-view-toggle" aria-label="View layout switcher">
                <button type="button" className={`project-view-btn ${viewMode === 'grid' ? 'active' : ''}`} onClick={() => setViewMode('grid')} title="Grid view" aria-label="Switch to grid view">
                  <LayoutGrid size={15} />
                </button>
                <button type="button" className={`project-view-btn ${viewMode === 'list' ? 'active' : ''}`} onClick={() => setViewMode('list')} title="List view" aria-label="Switch to list view">
                  <List size={15} />
                </button>
              </div>
              <button className="primary-button" type="button" onClick={() => setFormOpen(true)}>
                <Plus size={15} /> Add project
              </button>
            </>
          }
          isFiltered={Boolean(hasFilters)}
          onReset={resetFilters}
        />
      }
      metrics={
        <ProjectMetrics projects={projects} statusCounts={statusCounts} statusFilter={statusFilter} setStatusFilter={setStatusFilter} />
      }
      footer={canLoadMore && (
        <button className="secondary-button" type="button" onClick={onLoadMore} disabled={loadingMore}>
          {loadingMore ? 'Loading…' : 'Load more projects'}
        </button>
      )}
      overlays={
        <>
          <ProjectFormModal isOpen={formOpen} onClose={() => setFormOpen(false)} form={form} setForm={setForm} error={error} setError={setError} saving={saving} onSubmit={submitProject} />
          <ConfirmDialog
            isOpen={Boolean(deleteId)}
            title="Delete project?"
            message={`“${projects.find((record) => record.id === deleteId)?.name || 'This project'}” will be removed. You can undo this after removal.`}
            confirmLabel="Delete project"
            onCancel={() => setDeleteId(null)}
            onConfirm={confirmDelete}
          />
        </>
      }
    >
      {filteredProjects.length > 0 ? (
        viewMode === 'grid' ? (
          <div className="projects-grid-layout" aria-label="Projects grid">
            {filteredProjects.map((project) => (
              <ProjectGridCard key={project.id} project={project} onOpenProject={onOpenProject} onDelete={handleDelete} onQuickProgress={handleQuickProgress} />
            ))}
          </div>
        ) : (
          <div className="project-list" aria-label="Projects list">
            {filteredProjects.map((project) => (
              <ProjectListCard
                key={project.id}
                project={project}
                isOpen={openProjects.has(project.id)}
                onToggle={toggleProject}
                onOpenProject={onOpenProject}
                onDelete={handleDelete}
                onQuickProgress={handleQuickProgress}
              />
            ))}
          </div>
        )
      ) : (
        <EmptyState
          icon={Search}
          title="No projects match these filters"
          description="Try a different search or status."
          action={hasFilters ? <button className="secondary-button" type="button" onClick={resetFilters}>Clear filters</button> : null}
        />
      )}
    </PageTemplate>
  )
}

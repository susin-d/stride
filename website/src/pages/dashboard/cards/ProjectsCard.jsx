const MAX_PROJECTS = 6

/** Project progress as tall capsules filling from the bottom. */
export function ProjectsCard({ projects, onOpenProject }) {
  if (!projects.length) return <p className="dashboard-widget-empty">No projects yet. Create one to track its progress here.</p>
  return (
    <ul className="capsules">
      {projects.slice(0, MAX_PROJECTS).map((project, index) => {
        const progress = Math.min(100, Math.max(0, Number(project.progress) || 0))
        return (
          <li key={project.id}>
            <button type="button" style={{ '--progress': `${progress}%`, '--i': index }} title={project.name} onClick={() => onOpenProject(project.id)}>
              <span className="capsule-track"><span className="capsule-fill">{progress}%</span></span>
              <span className="capsule-name">{project.name}</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

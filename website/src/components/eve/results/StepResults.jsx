import { generatedAssets, imagePaths, madeArtifacts, submittedPlans, writtenProjects } from '../../../utils/eveSteps'
import { EveAssetCard } from '../EveAssetCard'
import { EveImage } from '../EveImage'
import { ArtifactCard } from './ArtifactCard'
import { BuildPlanCard } from './BuildPlanCard'
import { openResult } from './openResult'
import { ProjectCard } from './ProjectCard'

/** What Eve made in the steps of one reply. */
export function StepResults({ steps, onOpen = openResult, onReply, onChangePlan }) {
  return (
    <>
      {madeArtifacts(steps).map((artifact) => <ArtifactCard key={artifact.id} artifact={artifact} onOpen={onOpen} />)}
      {submittedPlans(steps).map(({ id, plan }) => (
        <BuildPlanCard key={id} plan={plan} onReply={onReply} onChangePlan={onChangePlan} />
      ))}
      {writtenProjects(steps).map((project) => <ProjectCard key={project.id} project={project} onOpen={onOpen} />)}
      {imagePaths(steps).map((path) => <EveImage key={path} path={path} />)}
      {generatedAssets(steps).map(({ path, workspaceId }) => (
        <EveAssetCard key={`${workspaceId}:${path}`} path={path} workspaceId={workspaceId} />
      ))}
    </>
  )
}

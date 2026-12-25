/** Eve's tool steps in words. A step comes live from the stream or from a saved chat. */

const LABELS = {
  search_web: ['Searching the web', 'Searched the web', 'query'],
  web_search: ['Searching the web', 'Searched the web', 'query'],
  browse_web: ['Browsing the web', 'Browsed the web', 'url'],
  fetch_web_page: ['Reading a web page', 'Read a web page', 'url'],
  read_web_page: ['Reading a web page', 'Read a web page', 'url'],
  browser_navigate: ['Opening a web page', 'Opened a web page', 'url'],
  browser_screenshot: ['Taking a screenshot', 'Took a screenshot'],
  search_workspace: ['Searching your workspace', 'Searched your workspace', 'query'],
  workspace_insight: ['Looking over your workspace', 'Looked over your workspace'],
  list_workspace_records: ['Reading your records', 'Read your records', 'resource'],
  create_workspace_record: ['Creating a record', 'Created a record', 'resource'],
  update_workspace_record: ['Updating a record', 'Updated a record', 'resource'],
  delete_workspace_record: ['Deleting a record', 'Deleted a record', 'resource'],
  remember_memory: ['Saving a memory', 'Saved a memory', 'content'],
  recall_memories: ['Checking what she remembers', 'Checked her memories', 'query'],
  plan_timetable: ['Planning your timetable', 'Planned your timetable'],
  rebalance_timetable: ['Rearranging your timetable', 'Rearranged your timetable'],
  find_free_slots: ['Finding free time', 'Found free time'],
  list_calendar_events: ['Reading your calendar', 'Read your calendar'],
  create_calendar_event: ['Adding a calendar event', 'Added a calendar event', 'title'],
  create_eve_schedule: ['Creating a schedule', 'Created a schedule', 'title'],
  read_workspace_file: ['Reading a file', 'Read a file', 'path'],
  write_workspace_file: ['Writing a file', 'Wrote a file', 'path'],
  run_workspace_command: ['Running a command', 'Ran a command', 'command'],
  run_studio_command: ['Running a command', 'Ran a command', 'command'],
  create_studio_project: ['Setting up the project', 'Set up the project', 'name'],
  get_studio_project: ['Checking the project', 'Checked the project'],
  submit_build_plan: ['Writing the build plan', 'Wrote the build plan', 'title'],
  write_studio_files: ['Writing project files', 'Wrote project files'],
  generate_image: ['Creating an image', 'Created an image', 'prompt'],
  generate_video: ['Creating a video', 'Created a video', 'prompt'],
  create_document: ['Writing the document', 'Wrote a document', 'title'],
  create_presentation: ['Making the slides', 'Made a presentation', 'title'],
  create_code: ['Writing the code', 'Wrote the code', 'title'],
  update_artifact: ['Changing the file', 'Changed the file'],
  read_artifact: ['Reading the file', 'Read the file'],
  list_artifacts: ['Looking through your files', 'Looked through your files'],
  use_skill: ['Reading a skill', 'Used a skill', 'command'],
  analyze_table: ['Calculating with the table', 'Calculated with the table', 'source'],
  create_chart: ['Drawing a chart', 'Drew a chart', 'title'],
  generate_qr_code: ['Making a QR code', 'Made a QR code'],
  read_pdf_file: ['Reading a PDF', 'Read a PDF', 'source'],
  read_whatsapp_messages: ['Reading WhatsApp messages', 'Read WhatsApp messages'],
  send_whatsapp_message: ['Drafting a WhatsApp message', 'Drafted a WhatsApp message'],
}

const WRITES_FILES = new Set(['write_studio_files', 'write_workspace_file'])
const OPENS_PAGES = new Set(['fetch_web_page', 'read_web_page', 'browse_web'])
const SEARCHES_WEB = new Set(['search_web', 'web_search'])
const MAX_SOURCES = 10
const IMAGE_PATH = /\.(png|jpe?g|webp|gif|svg)$/i
const GENERATED_ASSET_PATH = /\.(mp4|webm|mp3|wav|ogg|m4a|pdf|csv|xlsx|docx|pptx|zip)$/i

function nameToWords(name) {
  const words = String(name || 'tool').replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

function parseOutput(output) {
  if (!output) return {}
  if (typeof output === 'object') return output
  try {
    const parsed = JSON.parse(output)
    return parsed && typeof parsed === 'object' ? parsed : {}
  } catch {
    return {} // some tools answer with plain text, which has nothing to show
  }
}

export function describeStep(step, index = 0) {
  const [running, finished, detailKey] = LABELS[step.name] ?? [nameToWords(step.name), nameToWords(step.name)]
  const result = step.result ?? parseOutput(step.output)
  const isRunning = step.status === 'running'
  const status = isRunning ? 'running' : result.error ? 'failed' : 'done'
  return {
    name: step.name || '',
    id: step.id || `${step.name}-${index}`,
    label: isRunning ? running : finished,
    detail: detailKey ? String(step.arguments?.[detailKey] ?? '') : '',
    status,
    error: result.error || '',
    result,
  }
}

export function summarizeSteps(steps) {
  const current = steps.find((step) => step.status === 'running')
  if (current) return `${current.label}…`
  const failed = steps.filter((step) => step.status === 'failed').length
  if (steps.length === 1) return failed ? `${steps[0].label}: did not work` : steps[0].label
  return `${steps.length} steps${failed ? `, ${failed} did not work` : ''}`
}

/** What a step made or changed that can be opened beside the chat. */
export function stepResult(step) {
  const { artifact, project } = step.result
  if (artifact) return { type: 'artifact', id: artifact.id, version: artifact.version, isNew: step.name.startsWith('create_') }
  if (project && WRITES_FILES.has(step.name)) return { type: 'project', id: project.id, version: step.id, isNew: true }
  return null
}

/** Documents and presentations of these steps, each once with its latest title and version. */
export function madeArtifacts(steps) {
  const latest = new Map()
  for (const { result: { artifact } } of steps) {
    if (artifact) latest.set(artifact.id, artifact)
  }
  return [...latest.values()]
}

/** Websites and apps that got files in these steps. */
export function writtenProjects(steps) {
  const written = steps.filter((step) => WRITES_FILES.has(step.name) && step.result.project)
  return [...new Map(written.map(({ result: { project } }) => [project.id, project])).values()]
}

export function submittedPlans(steps) {
  return steps.filter((step) => step.result.plan?.project_id).map(({ id, result: { plan } }) => ({ id, plan }))
}

const isWebAddress = (url) => /^https?:\/\//.test(url || '') && URL.canParse(url)

/** Web pages of these steps: those Eve opened, or else what her searches found. */
export function webSources(steps) {
  const pagesOf = (names) => steps
    .filter(({ name }) => names.has(name))
    // Saved steps carry `sources`; live ones the whole answer of the tool
    .flatMap(({ result }) => result.sources ?? result.results ?? [result])
    .filter(({ url }) => isWebAddress(url))
  const pages = pagesOf(OPENS_PAGES)
  const found = pages.length ? pages : pagesOf(SEARCHES_WEB)
  const byAddress = new Map(found.map(({ title, url }) => [url, { title: title || url, url }]))
  return [...byAddress.values()].slice(0, MAX_SOURCES)
}

/** Images that Eve made in these steps, as workspace file paths. */
export function imagePaths(steps) {
  return [...new Set(steps.map((step) => step.result.path).filter((path) => IMAGE_PATH.test(path || '')))]
}

/** Non-image generated assets (video, audio, PDFs, exports) made in these steps. */
export function generatedAssets(steps) {
  const seen = new Map()
  for (const step of steps) {
    const path = step.result.path
    if (!path || IMAGE_PATH.test(path) || !GENERATED_ASSET_PATH.test(path)) continue
    const workspaceId = step.arguments?.workspace_id || 'default'
    seen.set(`${workspaceId}:${path}`, { path, workspaceId })
  }
  return [...seen.values()]
}

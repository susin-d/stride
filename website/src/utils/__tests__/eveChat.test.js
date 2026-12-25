import { describe, expect, it } from 'vitest'
import { isListLine, readList } from '../../components/ui/markdownLists'
import { codeFileName } from '../codeFiles'
import { attachmentKind, readAttachment } from '../eveAttachments'
import { buildApiMessages, toVisibleMessages } from '../eveMessages'
import { describeStep, imagePaths, summarizeSteps, madeArtifacts, stepResult, submittedPlans, webSources, writtenProjects } from '../eveSteps'

describe('Eve steps', () => {
  it('puts live and saved steps in words', () => {
    const live = describeStep({ id: '1', name: 'search_web', arguments: { query: 'cats' }, status: 'running' })
    expect(live).toMatchObject({ label: 'Searching the web', detail: 'cats', status: 'running' })
    const saved = describeStep({ id: '2', name: 'create_chart', arguments: {}, result: { path: 'media/chart.png' } })
    expect(saved).toMatchObject({ label: 'Drew a chart', status: 'done' })
    expect(imagePaths([live, saved])).toEqual(['media/chart.png'])
    expect(describeStep({ name: 'some_new_tool' }).label).toBe('Some new tool')
  })

  it('shows failures and survives output that is not JSON', () => {
    const failed = describeStep({ name: 'fetch_web_page', output: '{"error":"No answer"}', status: 'done' })
    expect(failed).toMatchObject({ status: 'failed', error: 'No answer' })
    const plain = describeStep({ name: 'fetch_web_page', output: 'just text', status: 'done' })
    expect(summarizeSteps([failed, plain])).toBe('2 steps, 1 did not work')
    expect(summarizeSteps([plain])).toBe('Read a web page')
  })
})

describe('attachments', () => {
  it('knows what Eve can read', () => {
    expect(attachmentKind({ name: 'a.png', type: 'image/png' })).toBe('image')
    expect(attachmentKind({ name: 'main.py', type: '' })).toBe('text')
    expect(attachmentKind({ name: 'Sales.CSV', type: 'application/vnd.ms-excel' })).toBe('upload')
    expect(attachmentKind({ name: 'cv.pdf', type: 'application/pdf' })).toBe('upload')
    expect(attachmentKind({ name: 'tool.exe', type: 'application/x-msdownload' })).toBeNull()
  })

  it('refuses other files and shortens long text', async () => {
    await expect(readAttachment(new File(['x'], 'tool.exe'))).rejects.toThrow('cannot read tool.exe')
    await expect(readAttachment(new File(['x'], 'a.xlsx'))).rejects.toThrow('as a CSV file')
    const { text } = await readAttachment(new File(['a'.repeat(50_000)], 'a.txt', { type: 'text/plain' }))
    expect(text.length).toBeLessThan(41_000)
  })
})

describe('messages', () => {
  it('sends attachments beside the text and leaves out what only the page needs', () => {
    const file = { name: 'a.txt', text: 'hi' }
    const [question, reply] = buildApiMessages([
      { role: 'user', content: ' Read ', attachments: [file] },
      { role: 'assistant', content: 'Done', steps: [{ name: 'x' }], thinking: 'hm' },
    ])
    expect(question).toEqual({ role: 'user', content: 'Read', attachments: [file] })
    expect(reply).toEqual({ role: 'assistant', content: 'Done' })
  })

  it('keeps the steps of saved replies', () => {
    const saved = [{ role: 'assistant', content: 'Done', steps: [{ name: 'x' }] }]
    expect(toVisibleMessages(saved)).toEqual(saved)
  })
})

describe('Markdown lists', () => {
  it('reads lists inside lists', () => {
    const { list, nextIndex } = readList(['1. One', '   - a', '   - b', '     more', '2. Two', '', 'Text'], 0)
    expect(nextIndex).toBe(5)
    expect(list).toMatchObject({ ordered: true, start: 1 })
    expect(list.items.map(({ text }) => text)).toEqual(['One', 'Two'])
    expect(list.items[0].lists[0].items.map(({ text }) => text)).toEqual(['a', 'b more'])
  })

  it('stops at another kind of list and keeps its first number', () => {
    expect(readList(['- a', '1. b'], 0).nextIndex).toBe(1)
    expect(readList(['3. c', '', '4. d'], 0).list).toMatchObject({ start: 3, items: [{ text: 'c' }, { text: 'd' }] })
    expect(isListLine('**bold** text')).toBe(false)
  })
})

describe('what Eve made', () => {
  const step = (id, name, artifact) => describeStep({ id, name, status: 'done', result: { artifact } })
  const deck = { id: 'a', kind: 'presentation', title: 'Deck', version: 1 }
  const steps = [
    step('1', 'create_presentation', deck),
    step('2', 'update_artifact', { ...deck, title: 'Better deck', version: 2 }),
    describeStep({ id: '3', name: 'search_web', status: 'done', result: {} }),
  ]

  it('shows each document once, as it is now', () => {
    expect(madeArtifacts(steps)).toEqual([{ ...deck, title: 'Better deck', version: 2 }])
  })

  it('shows a website once files were written, and its plans', () => {
    const project = { id: 'p', name: 'Bakery' }
    const building = [
      describeStep({ id: '1', name: 'create_studio_project', status: 'done', result: { project } }),
      describeStep({ id: '2', name: 'submit_build_plan', status: 'done', result: { plan: { project_id: 'p', title: 'Site' } } }),
    ]
    expect(writtenProjects(building)).toEqual([])
    expect(submittedPlans(building)).toEqual([{ id: '2', plan: { project_id: 'p', title: 'Site' } }])
    const written = describeStep({ id: '3', name: 'write_studio_files', status: 'done', result: { project } })
    expect(writtenProjects([...building, written, written])).toEqual([project])
  })

  it('opens only new ones by itself', () => {
    expect(steps.map(stepResult)).toEqual([
      { type: 'artifact', id: 'a', version: 1, isNew: true },
      { type: 'artifact', id: 'a', version: 2, isNew: false },
      null,
    ])
  })
})

describe('webSources', () => {
  const step = (name, result, id = name) => describeStep({ id, name, status: 'done', result })
  const page = (n) => ({ title: `Page ${n}`, url: `https://example.com/${n}` })

  it('prefers pages that were opened to pages that were only found', () => {
    const search = step('search_web', { results: [page(1), page(2)] })
    expect(webSources([search])).toEqual([page(1), page(2)])
    expect(webSources([search, step('fetch_web_page', { ...page(2), content: 'long' })])).toEqual([page(2)])
  })

  it('reads saved steps, once per page, and leaves out what is not a web address', () => {
    const saved = { sources: [page(1), page(1), { title: 'x', url: 'javascript:alert(1)' }, { url: 'https://' }] }
    expect(webSources([step('fetch_web_page', saved)])).toEqual([page(1)])
    expect(webSources([step('list_todos', page(3))])).toEqual([])
  })
})

describe('codeFileName', () => {
  it('adds the ending of the language once', () => {
    expect(codeFileName('Budget: 2027', 'python')).toBe('Budget 2027.py')
    expect(codeFileName('main.py', 'python')).toBe('main.py')
    expect(codeFileName('???', 'cobol')).toBe('code.txt')
  })
})

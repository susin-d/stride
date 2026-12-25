import { Markdown } from '../../ui/Markdown'
import { SourceList } from './SourceList'

const STARTS_WITH_TITLE = /^\s*#\s/

export function DocumentPreview({ artifact }) {
  const { markdown, sources = [] } = artifact.content
  return (
    <article className="eve-document">
      {!STARTS_WITH_TITLE.test(markdown) && <h1>{artifact.title}</h1>}
      <Markdown content={markdown} />
      {sources.length > 0 && <><h2>Sources</h2><SourceList sources={sources} isNumbered /></>}
    </article>
  )
}

import { Markdown } from '../../ui/Markdown'

const STARTS_WITH_TITLE = /^\s*#\s/

export function DocumentPreview({ artifact }) {
  const { markdown } = artifact.content
  return (
    <article className="eve-document">
      {!STARTS_WITH_TITLE.test(markdown) && <h1>{artifact.title}</h1>}
      <Markdown content={markdown} />
    </article>
  )
}

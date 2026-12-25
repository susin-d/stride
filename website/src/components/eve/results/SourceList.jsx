/** Web pages as links. Numbered when a text cites them as [1], [2]. */
export function SourceList({ sources, isNumbered = false }) {
  const List = isNumbered ? 'ol' : 'ul'
  return (
    <List className="eve-source-list">
      {sources.map(({ title, url }, index) => (
        <li key={`${index}-${url}`}>
          <a href={url} target="_blank" rel="noopener noreferrer">{title}</a>
          {URL.canParse(url) && <small>{new URL(url).hostname.replace(/^www\./, '')}</small>}
        </li>
      ))}
    </List>
  )
}

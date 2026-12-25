import { InlineMarkdown } from '../../ui/Markdown'

function Bullets({ items = [] }) {
  return <ul>{items.map((item, index) => <li key={index}><InlineMarkdown text={item} /></li>)}</ul>
}

function SlideTable({ table: { columns, rows = [] } }) {
  return (
    <table>
      <thead><tr>{columns.map((cell, index) => <th key={index}><InlineMarkdown text={cell} /></th>)}</tr></thead>
      <tbody>
        {rows.map((row, rowIndex) => (
          <tr key={rowIndex}>{row.map((cell, index) => <td key={index}><InlineMarkdown text={cell} /></td>)}</tr>
        ))}
      </tbody>
    </table>
  )
}

const BODIES = {
  opening: ({ slide }) => slide.subtitle && <p className="eve-slide-subtitle"><InlineMarkdown text={slide.subtitle} /></p>,
  bullets: ({ slide }) => (
    <>
      {slide.subtitle && <p className="eve-slide-subtitle"><InlineMarkdown text={slide.subtitle} /></p>}
      <Bullets items={slide.bullets} />
    </>
  ),
  columns: ({ slide }) => slide.columns.map((column, index) => (
    <div key={index}>
      {column.heading && <h4><InlineMarkdown text={column.heading} /></h4>}
      <Bullets items={column.bullets} />
    </div>
  )),
  table: ({ slide }) => <SlideTable table={slide.table} />,
  quote: ({ slide }) => (
    <blockquote>
      <p>“<InlineMarkdown text={slide.quote} />”</p>
      {slide.quote_author && <footer>— {slide.quote_author}</footer>}
    </blockquote>
  ),
}

function Slide({ slide, look, colors, number }) {
  const Body = BODIES[look.layout]
  // Sizes and colors come from the server, which makes the PowerPoint file with the same ones
  const design = {
    '--slide-background': colors.background,
    '--slide-text': colors.text,
    '--slide-muted': colors.muted,
    '--slide-accent': colors.accent,
    '--slide-panel': colors.panel,
    '--slide-title-size': look.title_size,
    '--slide-text-size': look.text_size,
  }
  return (
    <div className="eve-slide" style={design}>
      <div className={`eve-slide-canvas layout-${look.layout}`}>
        {slide.title && <h3><InlineMarkdown text={slide.title} /></h3>}
        <div className="eve-slide-content"><Body slide={slide} /></div>
        {look.layout !== 'opening' && <span className="eve-slide-number">{number}</span>}
      </div>
    </div>
  )
}

export function SlidesPreview({ artifact }) {
  const { content, design } = artifact
  return (
    <ol className="eve-slides">
      {content.slides.map((slide, index) => (
        <li key={index} aria-label={`Slide ${index + 1}`}>
          <Slide slide={slide} look={design.slides[index]} colors={design.colors} number={index + 1} />
          {slide.notes && (
            <details className="eve-slide-notes">
              <summary>Speaker notes</summary>
              <p>{slide.notes}</p>
            </details>
          )}
        </li>
      ))}
    </ol>
  )
}

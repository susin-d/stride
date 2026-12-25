import { CodeBlock } from '../../ui/CodeBlock'
import { SandboxFrame } from './SandboxFrame'

/** Code, or the running page when it is HTML. */
export function CodePreview({ artifact, showsCode }) {
  const { language, code } = artifact.content
  return artifact.preview_html && !showsCode
    ? <SandboxFrame key={artifact.version} title={`Preview of ${artifact.title}`} srcDoc={artifact.preview_html} />
    : <div className="markdown-renderer"><CodeBlock code={code} language={language} /></div>
}

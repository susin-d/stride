import { useState } from 'react'
import { FileText, WandSparkles } from 'lucide-react'
import { EveSteps } from '../../components/eve/EveSteps'
import { EveSources } from '../../components/eve/EveSources'
import { Markdown } from '../../components/ui/Markdown'
import { formatFileSize } from '../../utils/fileSize'
import { EveMessageActions } from './EveMessageActions'
import { EveMessageEditor } from './EveMessageEditor'
import { EveThoughtHistory } from './EveThoughtHistory'

function Attachments({ files }) {
  if (!files?.length) return null
  return (
    <ul className="eve-bubble-attachments">
      {files.map((file, index) => (
        <li key={`${file.name}-${index}`} className="eve-bubble-attachment-card">
          {file.data_url ? (
            <img src={file.data_url} alt="" className="eve-bubble-attachment-thumb" />
          ) : (
            <span className="eve-bubble-attachment-icon-box"><FileText size={14} aria-hidden="true" /></span>
          )}
          <span className="eve-bubble-attachment-meta">
            <span className="eve-bubble-attachment-name" title={file.name}>{file.name}</span>
            <span className="eve-bubble-attachment-size">{formatFileSize(file.size)}</span>
          </span>
        </li>
      ))}
    </ul>
  )
}

function UserMessage({ message, isBusy, onEdit }) {
  const [isEditing, setIsEditing] = useState(false)
  if (isEditing) {
    return (
      <EveMessageEditor
        content={message.content}
        onCancel={() => setIsEditing(false)}
        onSave={(content) => {
          setIsEditing(false)
          onEdit(content)
        }}
      />
    )
  }
  return (
    <article className="eve-chat-bubble user" aria-label="You">
      {message.skill && <span className="eve-bubble-skill"><WandSparkles size={12} aria-hidden="true" /> {message.skill.name}</span>}
      <Attachments files={message.attachments} />
      <p className="eve-bubble-text">{message.content}</p>
      <EveMessageActions content={message.content} isBusy={isBusy} onEdit={onEdit && (() => setIsEditing(true))} />
    </article>
  )
}

function EveReply({ message, isBusy, isLive, onRetry, onReply, onChangePlan }) {
  const { content, thinking, steps } = message
  const isWaiting = isLive && !content && !thinking && !steps?.length
  return (
    <article className="eve-chat-bubble assistant" aria-label="Eve">
      <EveThoughtHistory thinking={thinking} isLive={isLive && !content} />
      <EveSteps steps={steps} onReply={onReply} onChangePlan={onChangePlan} />
      {content && (
        <div className="eve-bubble-text eve-bubble-markdown">
          <Markdown content={content} />
        </div>
      )}
      {!isLive && <EveSources steps={steps} />}
      {isWaiting && (
        <div className="eve-typing-indicator" role="status" aria-label="Eve is thinking"><span /><span /><span /></div>
      )}
      {!isLive && <EveMessageActions content={content} isBusy={isBusy} onRetry={onRetry} />}
    </article>
  )
}

export function EveMessage({ message, isBusy = false, isLive = false, onEdit, ...replyHandlers }) {
  return message.role === 'user'
    ? <UserMessage message={message} isBusy={isBusy} onEdit={onEdit} />
    : <EveReply message={message} isBusy={isBusy} isLive={isLive} {...replyHandlers} />
}

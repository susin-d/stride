import '../../styles/pages/eve-skills.css'
import { useEffect, useRef, useState } from 'react'
import { Mic, MicOff, Paperclip, Plus, Send, Square, WandSparkles, X } from 'lucide-react'
import { ModelSelectorDropdown } from '../../components/ui/ModelSelectorDropdown'
import { formatFileSize } from '../../utils/fileSize'
import { EveQueue } from './EveQueue'
import { EveSkillMenu } from './EveSkillMenu'
import { useSkillMenu } from './useSkillMenu'
import { useEveAttachments } from './useEveAttachments'
import { useEveDictation } from './useEveDictation'

const MAX_CHARS = 20_000

export function EveComposer({ chat, library, skills }) {
  const { draft, setDraft, isSending, isBusy, isQueuePaused, queue, skill, setSkill, removeFromQueue, resumeQueue } = chat
  const composerRef = useRef(null)
  const fileInputRef = useRef(null)
  const [isDragging, setIsDragging] = useState(false)
  const { attachments, readingCount, attachmentError, processFiles, removeAttachment, clearAttachments } = useEveAttachments({ composerRef })
  const { isRecording, toggleVoiceRecording } = useEveDictation({ setDraft })
  const isEmpty = !draft.trim() && attachments.length === 0 && !skill
  const skillMenu = useSkillMenu({
    draft: skill ? '' : draft,
    skills,
    onChoose: (chosen) => {
      setSkill(chosen)
      setDraft('')
    },
  })

  // Text that comes from elsewhere, such as a starter, is there to be completed
  useEffect(() => {
    const field = composerRef.current
    if (draft && document.activeElement !== field && !isRecording) field?.focus()
  }, [draft, isRecording])

  const onFormSubmit = (e) => {
    e.preventDefault()
    if (isEmpty || readingCount) return
    chat.submit(attachments)
    clearAttachments()
  }

  return (
    <div className="eve-composer-container">
      <EveQueue
        queue={queue}
        isPaused={isQueuePaused}
        isBusy={isBusy}
        onResume={resumeQueue}
        onRemove={removeFromQueue}
        onEdit={(item) => {
          setDraft(item.content)
          removeFromQueue(item.id)
        }}
      />

      {attachmentError && <p className="eve-attachment-error" role="alert">{attachmentError}</p>}

      <form
        className="eve-page-composer"
        onSubmit={onFormSubmit}
        onDragOver={(e) => {
          e.preventDefault()
          setIsDragging(true)
        }}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget)) {
            setIsDragging(false)
          }
        }}
        onDrop={(e) => {
          e.preventDefault()
          setIsDragging(false)
          if (e.dataTransfer.files?.length) {
            processFiles(e.dataTransfer.files)
          }
        }}
      >
        <div className={`eve-composer-card ${isDragging ? 'dragging' : ''}`}>
          {skillMenu.isOpen && (
            <EveSkillMenu skills={skillMenu.matches} activeIndex={skillMenu.activeIndex} onChoose={skillMenu.choose} />
          )}
          {skill && (
            <span className="eve-skill-chip">
              <WandSparkles size={13} aria-hidden="true" /> {skill.name}
              <button type="button" onClick={() => setSkill(null)} aria-label={`Do not use ${skill.name}`}><X size={12} /></button>
            </span>
          )}
          {attachments.length > 0 && (
            <div className="eve-composer-attachments-row" aria-label="Attached files">
              {attachments.map((file, index) => (
                <div key={`${file.name}-${index}`} className="eve-composer-attachment-chip">
                  {file.data_url ? (
                    <img src={file.data_url} alt={file.name} className="eve-attachment-thumb" />
                  ) : (
                    <Paperclip size={13} className="eve-attachment-icon" />
                  )}
                  <div className="eve-attachment-meta">
                    <span className="eve-attachment-name" title={file.name}>
                      {file.name}
                    </span>
                    <span className="eve-attachment-size">{formatFileSize(file.size)}</span>
                  </div>
                  <button
                    type="button"
                    className="eve-attachment-remove-btn"
                    onClick={() => removeAttachment(index)}
                    title={`Remove ${file.name}`}
                    aria-label={`Remove ${file.name}`}
                  >
                    <X size={12} />
                  </button>
                </div>
              ))}
            </div>
          )}

          {readingCount > 0 && <p className="eve-attachment-reading" role="status">{readingCount === 1 ? 'Reading the file…' : `Reading ${readingCount} files…`}</p>}

          <textarea
            ref={composerRef}
            className="eve-composer-textarea"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            {...skillMenu.fieldProps}
            onKeyDown={(e) => {
              if (skillMenu.handleKeyDown(e)) return
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                onFormSubmit(e)
              }
            }}
            placeholder={
              attachments.length > 0
                ? 'Say what to do with the attached files…'
                : isSending ? 'Write the next message, it is sent after this reply…' : 'Message Eve, or type / for skills…'
            }
            rows={2}
            aria-label="Message Eve"
            maxLength={MAX_CHARS}
          />

          <input
            ref={fileInputRef}
            type="file"
            multiple
            hidden
            onChange={(e) => {
              if (e.target.files) {
                processFiles(e.target.files)
                e.target.value = ''
              }
            }}
          />

          <div className="eve-composer-bottom-bar eve-composer-bottom-bar--dark">
            <div className="eve-composer-bottom-left">
              <button
                type="button"
                className="eve-bottom-pill-btn"
                onClick={() => fileInputRef.current?.click()}
                title="Add files or documents"
                aria-label="Add files"
              >
                <Plus size={14} />
              </button>

              <button
                type="button"
                className="eve-bottom-pill-btn"
                onClick={() => {
                  setDraft('/')
                  composerRef.current?.focus()
                }}
                disabled={Boolean(draft.trim() || skill)}
                title="Choose a skill"
                aria-label="Choose a skill"
              >
                <WandSparkles size={14} />
              </button>

              <ModelSelectorDropdown
                direction="up"
                activeModel={library.activeModel}
                onSelectModel={library.handleSelectAiModel}
                providers={library.aiProviders}
              />
            </div>

            <div className="eve-composer-bottom-right">
              <button
                type="button"
                className={`eve-bottom-icon-btn ${isRecording ? 'recording' : ''}`}
                onClick={toggleVoiceRecording}
                title={isRecording ? 'Stop voice recording' : 'Dictate with voice'}
                aria-label={isRecording ? 'Stop voice recording' : 'Dictate with voice'}
              >
                {isRecording ? <MicOff size={16} /> : <Mic size={16} />}
              </button>

              {isSending && (
                <button
                  type="button"
                  className="eve-stop-btn eve-stop-btn--dark"
                  onClick={chat.stop}
                  title="Stop generating"
                  aria-label="Stop generating"
                >
                  <Square size={12} />
                </button>
              )}
              {!(isSending && isEmpty) && (
                <button
                  type="submit"
                  className="eve-bottom-send-btn"
                  disabled={isEmpty || readingCount > 0}
                  aria-label={isSending ? 'Send after this reply' : 'Send message to Eve'}
                  title={isSending ? 'Send after this reply' : 'Send'}
                >
                  <Send size={15} />
                </button>
              )}
            </div>
          </div>
        </div>
      </form>
    </div>
  )
}

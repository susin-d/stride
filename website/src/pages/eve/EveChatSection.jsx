import { useOpenedResult } from '../../components/eve/results/openResult'
import { ResultPanel } from '../../components/eve/results/ResultPanel'
import { useFollowResults } from '../../components/eve/results/useFollowResults'
import { EveComposer } from './EveComposer'
import { EveMessageFeed } from './EveMessageFeed'
import { EveTemporaryChat } from './EveTemporaryChat'

export function EveChatSection({ chat, error, library, skills, onNavigate }) {
  const hasResult = Boolean(useOpenedResult())
  useFollowResults(chat.steps)

  return (
    <div className={`eve-chat-layout ${hasResult ? 'has-result' : ''}`}>
      <div className="eve-chat-section">
        {!chat.isLoadingChat && (
          <EveTemporaryChat
            isTemporary={chat.isTemporary}
            isStarted={chat.messages.length > 0 || chat.isSending}
            onChange={chat.setIsTemporary}
          />
        )}
        <EveMessageFeed chat={chat} error={error} />
        <EveComposer chat={chat} library={library} skills={skills} />
      </div>
      <ResultPanel onNavigate={onNavigate} onAsk={chat.reply} />
    </div>
  )
}

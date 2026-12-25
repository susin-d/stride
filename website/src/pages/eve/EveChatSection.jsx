import { EveComposer } from './EveComposer'
import { EveMessageFeed } from './EveMessageFeed'

export function EveChatSection({ chat, error, library }) {
  return (
    <div className="eve-chat-section">
      <EveMessageFeed chat={chat} error={error} />
      <EveComposer chat={chat} library={library} />
    </div>
  )
}

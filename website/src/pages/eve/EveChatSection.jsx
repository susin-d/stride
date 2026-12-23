import { EveComposer } from './EveComposer'
import { EveMessageFeed } from './EveMessageFeed'

export function EveChatSection({
  messages,
  draft,
  setDraft,
  isSending,
  isLoadingChat = false,
  streamText = '',
  thinkingText = '',
  toolCalls = [],
  activeTool = null,
  onStop,
  error,
  promptQueue,
  addToQueue,
  removeFromQueue,
  handleSubmit,
  aiProviders = [],
  activeModel,
  onSelectAiModel,
}) {
  return (
    <div className="eve-chat-section">
      <EveMessageFeed
        messages={messages}
        isSending={isSending}
        isLoadingChat={isLoadingChat}
        streamText={streamText}
        thinkingText={thinkingText}
        toolCalls={toolCalls}
        activeTool={activeTool}
        error={error}
      />
      <EveComposer
        draft={draft}
        setDraft={setDraft}
        isSending={isSending}
        onStop={onStop}
        promptQueue={promptQueue}
        addToQueue={addToQueue}
        removeFromQueue={removeFromQueue}
        handleSubmit={handleSubmit}
        aiProviders={aiProviders}
        activeModel={activeModel}
        onSelectAiModel={onSelectAiModel}
      />
    </div>
  )
}

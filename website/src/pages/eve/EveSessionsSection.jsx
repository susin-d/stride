import { useState } from 'react'
import { MessageSquare, Plus } from 'lucide-react'
import { Alert, EmptyState, FilterBar, LoadingState, SearchBar } from '../../components/ui'
import { EveArtifactList } from './EveArtifactList'
import { EveSessionCard } from './EveSessionCard'
import { useSessionSearch } from './useSessionSearch'

export function EveSessionsSection({
  sessions,
  activeSessionId,
  isLoading,
  onResumeSession,
  onChangeSession,
  onRemoveSession,
  onStartNewChat,
  isSending,
  onOpenResult,
}) {
  const [searchQuery, setSearchQuery] = useState('')
  const search = useSessionSearch(searchQuery, sessions)
  const count = search.results.length

  return (
    <section className="eve-subpage-section" aria-label="Eve Chat Sessions">
      <FilterBar
        search={
          <SearchBar
            placeholder="Search in all chats…"
            ariaLabel="Search in all chats"
            value={searchQuery}
            onChange={setSearchQuery}
          />
        }
        actions={
          <>
            <span className="eve-sessions-count" role="status">{count} {count === 1 ? 'session' : 'sessions'}</span>
            <button type="button" className="primary-button" onClick={onStartNewChat} disabled={isSending}>
              <Plus size={14} aria-hidden="true" />
              <span>New Chat</span>
            </button>
          </>
        }
      />

      {search.error && <Alert variant="error">{search.error}</Alert>}
      {isLoading || (search.isLoading && !count) ? (
        <LoadingState message={isLoading ? 'Loading past conversations…' : 'Searching…'} />
      ) : count ? (
        <ul className="eve-sessions-grid">
          {search.results.map((session) => (
            <EveSessionCard
              key={session.id}
              session={session}
              isActive={session.id === activeSessionId}
              isDisabled={isSending}
              onOpen={() => onResumeSession(session)}
              onChange={(changes) => onChangeSession(session.id, changes)}
              onRemove={() => onRemoveSession(session.id)}
            />
          ))}
        </ul>
      ) : !search.error && (
        <EmptyState
          icon={MessageSquare}
          title={searchQuery ? 'No matching conversations' : 'No saved conversations'}
          description={searchQuery ? 'Try searching with different keywords.' : 'Every conversation you have with Eve is saved automatically here.'}
          action={!searchQuery && (
            <button type="button" className="primary-button" onClick={onStartNewChat} disabled={isSending}>
              <Plus size={14} aria-hidden="true" />
              <span>Start New Chat</span>
            </button>
          )}
        />
      )}

      <EveArtifactList onOpen={onOpenResult} />
    </section>
  )
}

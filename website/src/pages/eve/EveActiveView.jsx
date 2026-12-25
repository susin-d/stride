import { useEffect, useRef } from 'react'
import { TabNav, PageTemplate } from '../../components/ui'
import { openResult } from '../../components/eve/results/openResult'
import { EveCallSection } from './EveCallSection'
import { EveChatSection } from './EveChatSection'
import { EveMemorySection } from './EveMemorySection'
import { EveSchedulesSection } from './EveSchedulesSection'
import { EveSessionsSection } from './EveSessionsSection'
import { EveSkillsSection } from './EveSkillsSection'
import { EVE_TABS } from './eveConstants'

export function EveActiveView({
  activeTab,
  onTabChange,
  avatar,
  chat,
  error,
  library,
  skillLibrary,
  startWithSkill,
  callCenter,
  resumeSession,
  startNewChat,
  onNavigate,
}) {
  const { prefs: avatarPrefs, activeModel: avatarModel, setPrefs: setAvatarPrefs } = avatar
  const { isSending } = chat
  const viewContainerRef = useRef(null)

  useEffect(() => {
    if (viewContainerRef.current) {
      viewContainerRef.current.scrollTop = 0
    }
  }, [activeTab])

  const handleAvatarToggleRenderer = () => {
    const next = avatarPrefs?.renderer === 'vrm' ? 'live2d' : avatarPrefs?.renderer === 'live2d' ? 'auto' : 'vrm'
    setAvatarPrefs({ renderer: next })
    import('../../lib/eveAvatarApi').then(({ saveAvatarPreferences }) => { saveAvatarPreferences({ ...avatarPrefs, renderer: next }).catch(() => {}) }).catch(() => {})
  }

  return (
    <PageTemplate
      title="AI"
      variant="fill"
      tabs={
        <TabNav tabs={EVE_TABS} activeTab={activeTab} onChange={onTabChange} ariaLabel="Eve sections" />
      }
    >
      <div ref={viewContainerRef} className="eve-active-view-container full-width">
        {activeTab === 'chat' && (
          <EveChatSection chat={chat} error={error} library={library} skills={skillLibrary.skills} onNavigate={onNavigate} />
        )}

        {activeTab === 'call' && (
          <EveCallSection
            callCenter={callCenter}
            avatarPrefs={avatarPrefs}
            avatarModel={avatarModel}
            onToggleAvatarRenderer={handleAvatarToggleRenderer}
          />
        )}

        {activeTab === 'sessions' && (
          <EveSessionsSection
            sessions={library.sessions}
            activeSessionId={library.activeSessionId}
            isLoading={library.isLoadingSidebar}
            onResumeSession={resumeSession}
            onChangeSession={library.changeSession}
            onRemoveSession={library.removeSession}
            onStartNewChat={startNewChat}
            isSending={isSending}
            onOpenResult={(result) => {
              openResult(result)
              onTabChange('chat')
            }}
          />
        )}

        {activeTab === 'skills' && (
          <EveSkillsSection library={skillLibrary} onUseSkill={startWithSkill} />
        )}

        {activeTab === 'memory' && (
          <EveMemorySection
            memories={library.memories}
            isLoading={library.isLoadingSidebar}
            onAddMemory={library.addMemory}
            onRemoveMemory={library.removeMemory}
            memoryDraft={library.memoryDraft}
            setMemoryDraft={library.setMemoryDraft}
            isAddingMemory={library.isAddingMemory}
            isSending={isSending}
          />
        )}

        {activeTab === 'schedules' && (
          <EveSchedulesSection onScheduleTriggered={library.refreshSidebar} />
        )}
      </div>
    </PageTemplate>
  )
}

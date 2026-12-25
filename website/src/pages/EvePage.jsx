import "../styles/pages/eve-shell.css"
import "../styles/pages/eve-messages.css"
import "../styles/pages/eve-thoughts.css"
import "../styles/pages/eve-composer.css"
import "../styles/pages/eve-composer-box.css"
import "../styles/pages/eve-subpages.css"
import "../styles/pages/eve-schedules.css"
import "../styles/pages/eve-call-stage.css"
import "../styles/pages/eve-call-live.css"
import { useState } from 'react'
import { useEveAvatar } from '../components/eve/avatar/useEveAvatar'
import { closeResult } from '../components/eve/results/openResult'
import { EveActiveView } from './eve/EveActiveView'
import { useEveChat } from './eve/useEveChat'
import { useEveSkills } from './eve/useEveSkills'
import { useEveLibrary } from './eve/useEveLibrary'
import { rememberChat, useEveActiveTab, useEveCompanionBroadcast } from './eve/useEveViewSync'

export function EvePage({
  activeSubpage = 'chat',
  callCenter,
  onNavigate,
  onWorkspaceChanged,
  chatResetKey,
  chatId = null,
  onOpenChat,
}) {
  const [activeTab, setActiveTab] = useState(activeSubpage)
  const [error, setError] = useState('')
  const avatar = useEveAvatar()
  const library = useEveLibrary({
    activeTab,
    notifyError: setError,
    onActiveSessionDeleted: () => startNewChat(),
  })
  const skillLibrary = useEveSkills()
  const chat = useEveChat({
    chatId,
    chatResetKey,
    callCenter,
    onNavigate,
    onOpenChat,
    onWorkspaceChanged,
    refreshSidebar: library.refreshSidebar,
    setActiveSessionId: library.setActiveSessionId,
    setError,
    skills: skillLibrary.skills,
  })

  const startNewChat = () => {
    chat.clearChat()
    closeResult()
    rememberChat(null)
    setActiveTab('chat')
    onNavigate?.('eve')
  }

  const startWithSkill = (skill) => {
    startNewChat()
    chat.setSkill(skill)
  }

  const resumeSession = (session) => {
    closeResult()
    setActiveTab('chat')
    onOpenChat?.(session.id)
  }

  useEveCompanionBroadcast({ ...chat, error })
  const { switchTab } = useEveActiveTab({ activeSubpage, setActiveTab, onNavigate, onOpenChat })

  return (
    <EveActiveView
      activeTab={activeTab}
      onTabChange={switchTab}
      avatar={avatar}
      chat={chat}
      error={error}
      library={library}
      skillLibrary={skillLibrary}
      startWithSkill={startWithSkill}
      callCenter={callCenter}
      resumeSession={resumeSession}
      startNewChat={startNewChat}
      onNavigate={onNavigate}
    />
  )
}

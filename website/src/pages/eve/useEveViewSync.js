import { useEffect } from 'react'
import { TAB_PAGE_ID } from './eveConstants'

export function useEveCompanionBroadcast({ isSending, streamText, thinkingText, activeTool, error }) {
  useEffect(() => {
    const detail = { isSending, isEveSpeaking: Boolean(streamText) && isSending, isEveThinking: Boolean(thinkingText) && isSending, thinkingText, activeTool, streamText, error }
    window.dispatchEvent(new CustomEvent('stride:eve-state', { detail }))
  }, [isSending, streamText, thinkingText, activeTool, error])
}

// Eve's tabs are separate pages, so the open chat is remembered here to return to it.
let lastChatId = null

export function rememberChat(chatId) {
  lastChatId = chatId
}

export function useEveActiveTab({ activeSubpage, setActiveTab, onNavigate, onOpenChat }) {
  useEffect(() => {
    if (activeSubpage) {
      setActiveTab(activeSubpage)
    }
  }, [activeSubpage, setActiveTab])

  const switchTab = (tabId) => {
    if (tabId === activeSubpage) return
    setActiveTab(tabId)
    if (tabId === 'chat' && lastChatId) onOpenChat?.(lastChatId)
    else onNavigate?.(TAB_PAGE_ID[tabId])
  }
  return { switchTab }
}

export function useEveTabNavigation({ setActiveTab, onNavigate }) {
  const switchTab = (tabId) => {
    setActiveTab(tabId)
    onNavigate?.(TAB_PAGE_ID[tabId])
  }
  return { switchTab }
}

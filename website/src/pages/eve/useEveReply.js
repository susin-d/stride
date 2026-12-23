import { useCallback, useRef, useState } from 'react'
import { DETACHED } from '../../lib/eveStream'

/**
 * Live state of the reply being streamed. `follow(start)` runs one stream and
 * resolves with everything it produced; it never throws.
 */
export function useEveReply() {
  const [isSending, setIsSending] = useState(false)
  const [streamText, setStreamText] = useState('')
  const [thinkingText, setThinkingText] = useState('')
  const [toolCalls, setToolCalls] = useState([])
  const [activeTool, setActiveTool] = useState(null)
  const controllerRef = useRef(null)

  const clear = useCallback(() => {
    setIsSending(false)
    setStreamText('')
    setThinkingText('')
    setToolCalls([])
    setActiveTool(null)
  }, [])

  const follow = useCallback(async (start) => {
    const controller = new AbortController()
    controllerRef.current?.abort(DETACHED)
    controllerRef.current = controller
    const isCurrent = () => controllerRef.current === controller
    clear()

    const reply = { text: '', thinking: '', toolCalls: [], done: null, error: null, found: true }
    const showTools = () => { if (isCurrent()) setToolCalls([...reply.toolCalls]) }

    try {
      reply.found = await start({
        signal: controller.signal,
        begin: () => { if (isCurrent()) setIsSending(true) },
        onDelta: (text) => {
          reply.text += text
          if (isCurrent()) setStreamText(reply.text)
        },
        onThinking: (text) => {
          reply.thinking += text
          if (isCurrent()) setThinkingText(reply.thinking)
        },
        onToolStart: (name, args, callId) => {
          reply.toolCalls.push({ id: callId || `${name}-${reply.toolCalls.length}`, name, arguments: args, status: 'running' })
          if (isCurrent()) setActiveTool(name)
          showTools()
        },
        onToolEnd: (name, output, callId) => {
          const index = reply.toolCalls.findIndex((tool) => (callId ? tool.id === callId : tool.name === name && tool.status === 'running'))
          if (index !== -1) reply.toolCalls[index] = { ...reply.toolCalls[index], output, status: 'done' }
          if (isCurrent()) setActiveTool(null)
          showTools()
        },
        onDone: (payload) => { reply.done = payload },
      }) !== false
    } catch (error) {
      reply.error = error
    }
    return { ...reply, detached: !isCurrent() || Boolean(reply.error?.detached) }
  }, [clear])

  /** Ends the "sending" state once the caller has stored the reply. */
  const settle = useCallback(() => {
    controllerRef.current = null
    clear()
  }, [clear])

  const stop = useCallback(() => controllerRef.current?.abort(), [])

  /** Stops listening without stopping Eve; the reply still finishes and is saved. */
  const detach = useCallback(() => {
    controllerRef.current?.abort(DETACHED)
    settle()
  }, [settle])

  return { isSending, streamText, thinkingText, toolCalls, activeTool, follow, settle, stop, detach }
}

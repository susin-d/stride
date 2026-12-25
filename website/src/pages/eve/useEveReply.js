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
  const [steps, setSteps] = useState([])
  const [activeTool, setActiveTool] = useState(null)
  const controllerRef = useRef(null)

  const clear = useCallback(() => {
    setIsSending(false)
    setStreamText('')
    setThinkingText('')
    setSteps([])
    setActiveTool(null)
  }, [])

  const follow = useCallback(async (start) => {
    const controller = new AbortController()
    controllerRef.current?.abort(DETACHED)
    controllerRef.current = controller
    const isCurrent = () => controllerRef.current === controller
    clear()

    const reply = { text: '', thinking: '', steps: [], done: null, error: null, found: true }
    const showSteps = () => { if (isCurrent()) setSteps([...reply.steps]) }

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
          reply.steps.push({ id: callId || `${name}-${reply.steps.length}`, name, arguments: args, status: 'running' })
          if (isCurrent()) setActiveTool(name)
          showSteps()
        },
        onToolEnd: (name, output, callId) => {
          const index = reply.steps.findIndex((tool) => (callId ? tool.id === callId : tool.name === name && tool.status === 'running'))
          if (index !== -1) reply.steps[index] = { ...reply.steps[index], output, status: 'done' }
          if (isCurrent()) setActiveTool(null)
          showSteps()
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

  return { isSending, streamText, thinkingText, steps, activeTool, follow, settle, stop, detach }
}

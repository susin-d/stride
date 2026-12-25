import { useEffect, useRef, useState } from 'react'

const readRecordId = () => new URLSearchParams(window.location.search).get('record')

/** Opens the record that a link such as /app/todo?record=<id> asks for, once it is loaded. */
export function useRecordFromUrl(records, onOpen) {
  const [recordId, setRecordId] = useState(readRecordId)
  const onOpenRef = useRef(onOpen)
  onOpenRef.current = onOpen

  useEffect(() => {
    const read = () => setRecordId(readRecordId())
    window.addEventListener('popstate', read)
    return () => window.removeEventListener('popstate', read)
  }, [])

  useEffect(() => {
    const record = recordId && records.find(({ id }) => id === recordId)
    if (!record) return
    // Otherwise it would open again with every change to the records
    window.history.replaceState({}, '', window.location.pathname)
    setRecordId(null)
    onOpenRef.current(record)
  }, [recordId, records])
}

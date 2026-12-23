/** Pairing hook — single responsibility: the QR code and phone number linking flow. */
import { useCallback, useEffect, useState } from 'react'
import { fetchWhatsAppStatus, initiateWhatsAppPairing } from '../../lib'

// New codes and a finished link arrive through the socket; asking is only the fallback.
const POLL_INTERVAL_MS = 5000
const NO_CODES = { qr_code: null, pairing_code: null }

/** `onLinked` receives the status once the account is linked. */
export function useWhatsAppPairing({ isConnected, onLinked }) {
  const [isOpen, setIsOpen] = useState(false)
  const [codes, setCodes] = useState(NO_CODES)
  const [isLoading, setIsLoading] = useState(false)
  const [errorText, setErrorText] = useState('')

  const closePairing = useCallback(() => setIsOpen(false), [])

  const updateCodes = useCallback((qrCode, pairingCode) => {
    setCodes((prev) => ({ qr_code: qrCode || prev.qr_code, pairing_code: pairingCode || prev.pairing_code }))
  }, [])

  /** Returns whether the account turned out to be linked. */
  const checkStatus = useCallback(async () => {
    const status = await fetchWhatsAppStatus()
    if (!status.connected) return false
    setIsOpen(false)
    onLinked(status)
    return true
  }, [onLinked])

  const requestCodes = useCallback(
    async (phoneNumber = null) => {
      setErrorText('')
      const pair = await initiateWhatsAppPairing(phoneNumber)
      if (pair.status === 'connected') {
        await checkStatus()
        return
      }
      updateCodes(pair.qr_code, pair.pairing_code)
      if (phoneNumber && !pair.pairing_code) setErrorText(pair.message)
    },
    [checkStatus, updateCodes],
  )

  const runWithSpinner = useCallback(async (task) => {
    setIsLoading(true)
    try {
      await task()
    } catch (error) {
      console.error('WhatsApp pairing failed:', error)
      setErrorText(error.message)
    } finally {
      setIsLoading(false)
    }
  }, [])

  const openPairing = useCallback(() => {
    setIsOpen(true)
    setCodes(NO_CODES)
    return runWithSpinner(() => requestCodes())
  }, [requestCodes, runWithSpinner])

  const requestPairingCode = useCallback(
    (phoneNumber) => runWithSpinner(() => requestCodes(phoneNumber)),
    [requestCodes, runWithSpinner],
  )

  const recheck = useCallback(
    () =>
      runWithSpinner(async () => {
        if (!(await checkStatus())) await requestCodes()
      }),
    [checkStatus, requestCodes, runWithSpinner],
  )

  const hasCodes = Boolean(codes.qr_code || codes.pairing_code)
  useEffect(() => {
    if (!isOpen || isConnected) return undefined
    const timer = setInterval(async () => {
      try {
        if (!(await checkStatus()) && !hasCodes) await requestCodes()
      } catch (error) {
        console.error('Could not check the WhatsApp link:', error)
      }
    }, POLL_INTERVAL_MS)
    return () => clearInterval(timer)
  }, [checkStatus, hasCodes, isConnected, isOpen, requestCodes])

  return { isOpen, codes, isLoading, errorText, openPairing, closePairing, updateCodes, requestPairingCode, recheck }
}

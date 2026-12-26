import { useEffect, useRef } from 'react'
import { Capacitor } from '@capacitor/core'
import { registerDeviceToken, unregisterDeviceToken } from '../lib/workspaceApi'
import { DEVICE_NAME_KEY, PUSH_TOKEN_ID_KEY } from '../lib/storageKeys'

function getDeviceLabel() {
  try {
    const saved = localStorage.getItem(DEVICE_NAME_KEY)
    if (saved) return saved
  } catch {
    // Storage unavailable in restricted webviews.
  }
  const platform = Capacitor.getPlatform()
  return platform === 'android' ? 'Stride Android' : `Stride ${platform}`
}

export async function unregisterCurrentPushDevice() {
  let tokenId = null
  try {
    tokenId = localStorage.getItem(PUSH_TOKEN_ID_KEY)
    localStorage.removeItem(PUSH_TOKEN_ID_KEY)
  } catch {
    return
  }
  if (!tokenId) return
  try {
    await unregisterDeviceToken(tokenId)
  } catch (error) {
    console.debug('Could not unregister push device token:', error)
  }
}

export function usePushNotifications({ user, onNotificationReceived, onNotificationAction } = {}) {
  const onReceivedRef = useRef(onNotificationReceived)
  const onActionRef = useRef(onNotificationAction)
  onReceivedRef.current = onNotificationReceived
  onActionRef.current = onNotificationAction

  const uid = user?.uid || null

  useEffect(() => {
    if (!uid || !Capacitor.isNativePlatform()) return undefined

    let cancelled = false
    const handles = []

    const setup = async () => {
      try {
        const { PushNotifications } = await import('@capacitor/push-notifications')
        if (cancelled) return

        let permissions = await PushNotifications.checkPermissions()
        if (permissions.receive === 'prompt') {
          permissions = await PushNotifications.requestPermissions()
        }
        if (cancelled || permissions.receive !== 'granted') return

        handles.push(
          await PushNotifications.addListener('registration', async (token) => {
            if (cancelled || !token?.value) return
            try {
              const res = await registerDeviceToken(token.value, getDeviceLabel())
              if (res?.token_id) {
                try {
                  localStorage.setItem(PUSH_TOKEN_ID_KEY, res.token_id)
                } catch {
                  // Ignore storage quota / privacy errors.
                }
              }
            } catch (error) {
              console.warn('Could not register FCM device token:', error)
            }
          }),
        )

        handles.push(
          await PushNotifications.addListener('registrationError', (error) => {
            console.warn('FCM registration error:', error)
          }),
        )

        handles.push(
          await PushNotifications.addListener('pushNotificationReceived', (notification) => {
            onReceivedRef.current?.(notification)
          }),
        )

        handles.push(
          await PushNotifications.addListener('pushNotificationActionPerformed', (action) => {
            onActionRef.current?.(action)
          }),
        )

        if (!cancelled) {
          await PushNotifications.register()
        }
      } catch (error) {
        console.debug('Push notifications unavailable on this device:', error)
      }
    }

    setup()

    return () => {
      cancelled = true
      handles.forEach((handle) => {
        try {
          handle?.remove?.()
        } catch {
          // Ignore listener cleanup errors.
        }
      })
    }
  }, [uid])
}

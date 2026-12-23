import '../styles/pages/public-shell.css'
import '../styles/pages/auth-onboarding.css'
import { ArrowRight, UserRound } from 'lucide-react'
import { useRef, useState } from 'react'
import { updateUserProfile } from '../lib/authApi'
import { formatMessage } from '../lib/messages'
import { onboardingMessages as messages } from './onboardingMessages'
import { createTodo } from '../lib/todosApi'
import { SCHEDULER_GUIDE_PREFIX } from '../lib/storageKeys'
import { StrideLogo } from '../components/StrideLogo'

export function OnboardingPage({ user, onComplete }) {
  const [name, setName] = useState(user?.displayName ?? '')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [profile, setProfile] = useState(null)
  const [title, setTitle] = useState('')
  const [checkQueue, setCheckQueue] = useState(false)
  const submitting = useRef(false)

  const submit = async (event) => {
    event.preventDefault()
    if (submitting.current) return
    const cleanName = name.trim().replace(/\s+/g, ' ')
    if (cleanName.length < 2) {
      setError(formatMessage(messages.nameValidation))
      return
    }

    submitting.current = true
    setSaving(true)
    setError('')
    try {
      const updatedUser = await updateUserProfile(cleanName)
      setProfile(updatedUser)
    } catch {
      setError(formatMessage(messages.profileError))
    } finally {
      submitting.current = false
      setSaving(false)
    }
  }

  const finish = (created = false) => {
    try {
      localStorage.setItem(`${SCHEDULER_GUIDE_PREFIX}${profile.uid}`, JSON.stringify(created ? 'task-created' : 'started'))
    } catch (failure) {
      console.warn('Could not save Scheduler guide state.', failure)
    }
    onComplete(profile, profile.displayName)
  }

  const submitTask = async (event) => {
    event.preventDefault()
    if (submitting.current || checkQueue || !title.trim()) return
    submitting.current = true
    setSaving(true)
    setError('')
    try {
      await createTodo({ title: title.trim() })
      finish(true)
    } catch (failure) {
      if (['network', 'timeout', 'service'].includes(failure.category)) {
        setCheckQueue(true)
        setError(formatMessage(messages.taskUnconfirmed))
      } else {
        setError(failure.message || formatMessage(messages.taskError))
      }
    } finally {
      submitting.current = false
      setSaving(false)
    }
  }

  if (profile) {
    return (
      <main id="main-content" className="onboarding-page" tabIndex={-1}>
        <section className="onboarding-card">
          <div className="onboarding-brand" aria-hidden="true"><StrideLogo size={32} /></div>
          <span className="onboarding-step-pill">Step 2 of 2</span>
          <h1 className="onboarding-title">{formatMessage(messages.taskTitle)}</h1>
          <p className="onboarding-copy">{formatMessage(messages.taskDescription)}</p>
          <form className="onboarding-form" onSubmit={submitTask} aria-busy={saving}>
            <label htmlFor="first-task">
              {formatMessage(messages.taskName)}
              <input id="first-task" value={title} maxLength={300} required autoFocus disabled={checkQueue} onChange={(event) => setTitle(event.target.value)} />
            </label>
            {error && <span className="auth-error" role="alert">{error}</span>}
            {!checkQueue && <button type="submit" className="primary-button" disabled={saving}>{formatMessage(saving ? messages.savingTask : messages.addTask)}</button>}
            <button type="button" className="secondary-button" disabled={saving} onClick={() => finish()}>
              {formatMessage(checkQueue ? messages.checkQueue : messages.skip)}
            </button>
          </form>
        </section>
      </main>
    )
  }

  return (
    <main id="main-content" className="onboarding-page" tabIndex={-1}>
      <section className="onboarding-card">
        <div className="onboarding-brand" aria-hidden="true"><StrideLogo size={32} /></div>
        <span className="onboarding-step-pill">Step 1 of 2</span>
        <div className="onboarding-icon"><UserRound size={22} /></div>
        <h1 className="onboarding-title">{formatMessage(messages.profileTitle)}</h1>
        <span className="onboarding-copy">
          {formatMessage(messages.profileDescription)}
        </span>
        <form className="onboarding-form" onSubmit={submit} aria-busy={saving}>
          <label htmlFor="onboarding-name">
            {formatMessage(messages.name)}
            <input
              id="onboarding-name"
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
              minLength="2"
              maxLength="100"
              autoComplete="name"
              autoFocus
              required
            />
          </label>
          {error && <span className="auth-error" role="alert">{error}</span>}
          <button type="submit" disabled={saving}>
            {formatMessage(saving ? messages.savingProfile : messages.continue)}
            {!saving && <ArrowRight size={17} />}
          </button>
        </form>
        <small className="onboarding-footer-text">{formatMessage(messages.signedIn, { email: user?.email })}</small>
      </section>
    </main>
  )
}

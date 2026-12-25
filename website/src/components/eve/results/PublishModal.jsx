import { useEffect, useState } from 'react'
import { Check, Copy, ExternalLink, Globe, Trash2 } from 'lucide-react'
import {
  getPublishStatus,
  publishStudioProject,
  unpublishStudioProject,
} from '../../../lib/studioApi'
import { Alert, FormField, LoadingState, Modal, ModalActions } from '../../ui'

function sanitizeSlugInput(value) {
  return value.toLowerCase().replace(/[^a-z0-9-]/g, '-').replace(/-{2,}/g, '-')
}

/** Publish a Studio project to a public subdomain (with auto-build and unpublish). */
export function PublishModal({ isOpen, onClose, project, onPublished }) {
  const [status, setStatus] = useState(null)
  const [slug, setSlug] = useState('')
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [unpublishing, setUnpublishing] = useState(false)
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!isOpen || !project?.id) return
    let active = true
    setLoading(true)
    setError('')
    getPublishStatus(project.id)
      .then((info) => {
        if (!active) return
        setStatus(info)
        setSlug(info.slug || info.suggestedSlug || '')
      })
      .catch((err) => {
        if (active) setError(err.message || 'Could not load publish settings.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [isOpen, project?.id])

  const handlePublish = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      const result = await publishStudioProject(project.id, slug.trim())
      setStatus(result)
      setSlug(result.slug || '')
      onPublished?.(result)
    } catch (err) {
      setError(err.message || 'Could not publish this project.')
    } finally {
      setSaving(false)
    }
  }

  const handleUnpublish = async () => {
    setUnpublishing(true)
    setError('')
    try {
      await unpublishStudioProject(project.id)
      const next = {
        ...status,
        published: false,
        slug: null,
        url: null,
        subdomainUrl: null,
        fallbackUrl: null,
        publishedAt: null,
      }
      setStatus(next)
      onPublished?.(next)
    } catch (err) {
      setError(err.message || 'Could not unpublish this project.')
    } finally {
      setUnpublishing(false)
    }
  }

  const copyUrl = async () => {
    if (!status?.url) return
    try {
      await navigator.clipboard.writeText(status.url)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      setError('Could not copy URL to clipboard.')
    }
  }

  const domainSuffix = status?.publishDomain ? `.${status.publishDomain}` : '.sites'

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={`Publish ${project?.name || 'project'}`} size="md">
      {loading ? (
        <LoadingState label="Checking publish status" />
      ) : (
        <form className="eve-publish-form" onSubmit={handlePublish}>
          {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}

          <FormField
            id="studio-publish-slug"
            label="Subdomain"
            hint={
              status?.publishDomain
                ? `Your site will be live at https://${slug || 'your-site'}.${status.publishDomain}`
                : 'Choose a unique lowercase name (letters, numbers, hyphens). Set STUDIO_PUBLISH_DOMAIN on the server for custom wildcard subdomains.'
            }
          >
            <div className="eve-publish-slug-group">
              <input
                id="studio-publish-slug"
                type="text"
                value={slug}
                minLength={3}
                maxLength={48}
                required
                placeholder="my-app"
                onChange={(e) => setSlug(sanitizeSlugInput(e.target.value))}
              />
              <span className="eve-publish-domain-suffix">{domainSuffix}</span>
            </div>
          </FormField>

          {status?.published && status.url && (
            <div className="eve-publish-live-box">
              <div className="eve-publish-live-header">
                <span className="eve-publish-live-dot" aria-hidden="true" />
                <strong>Live site</strong>
              </div>
              <div className="eve-publish-live-url">
                <code>{status.url}</code>
                <button
                  type="button"
                  className="icon-button"
                  onClick={copyUrl}
                  aria-label="Copy live URL"
                  title="Copy URL"
                >
                  {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
                </button>
                <a
                  className="icon-button"
                  href={status.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Open live site"
                  title="Open live site"
                >
                  <ExternalLink size={14} aria-hidden="true" />
                </a>
              </div>
            </div>
          )}

          <ModalActions>
            {status?.published && (
              <button
                type="button"
                className="danger-button"
                disabled={unpublishing || saving}
                onClick={handleUnpublish}
              >
                <Trash2 size={14} aria-hidden="true" /> {unpublishing ? 'Unpublishing…' : 'Unpublish'}
              </button>
            )}
            <button type="button" className="secondary-button" onClick={onClose}>
              Close
            </button>
            <button type="submit" className="primary-button" disabled={saving || !slug.trim()}>
              <Globe size={14} aria-hidden="true" />{' '}
              {saving ? 'Publishing…' : status?.published ? 'Update live site' : 'Publish'}
            </button>
          </ModalActions>
        </form>
      )}
    </Modal>
  )
}

import "../styles/pages/documents.css"
import { useEffect, useState } from 'react'
import {
  CalendarClock,
  ChevronDown,
  Download,
  ExternalLink,
  FileText,
  Files,
  FolderInput,
  HardDrive,
  Pencil,
  Trash2,
  Upload,
} from 'lucide-react'
import {
  beginGoogleDriveOAuth,
  loadGoogleDriveFiles,
  uploadGoogleDriveFile,
} from '../lib/googleDriveApi'
import { deleteDocument, restoreDocument, persistDocument } from '../lib/documentsApi'
import { ConfirmDialog, UndoAction, EmptyState, FilterBar, SearchBar, PageTemplate } from '../components/ui'
import { useRecordFromUrl } from '../hooks/useRecordFromUrl'
import { DocumentEditorModal } from './documents/DocumentEditorModal'
import { DriveImportModal } from './documents/DriveImportModal'
import { EMPTY_DOCUMENT } from './documents/documentConstants'
import { useDocumentFilters } from './documents/useDocumentFilters'
import { formatFileSize } from '../utils/fileSize'

export function DocumentsPage({ documents, setDocuments, createIntent, onOpenDocument }) {
  const [openDocuments, setOpenDocuments] = useState(
    () => new Set([documents[0]?.id]),
  )
  const [editorOpen, setEditorOpen] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(EMPTY_DOCUMENT)
  const [driveOpen, setDriveOpen] = useState(false)
  const [driveFiles, setDriveFiles] = useState([])
  const [driveLoading, setDriveLoading] = useState(false)
  const [driveError, setDriveError] = useState('')
  const [driveQuery, setDriveQuery] = useState('')
  const [documentSaving, setDocumentSaving] = useState(false)
  const [documentSaveError, setDocumentSaveError] = useState('')
  const [deleteId, setDeleteId] = useState(null)
  const [removed, setRemoved] = useState(null)
  const [query, setQuery] = useState('')

  const { visibleDocuments, filteredDriveFiles } = useDocumentFilters({ documents, query, driveFiles, driveQuery })

  const handleDeleteDocument = async (documentId) => {
    setDeleteId(documentId)
  }

  const confirmDeleteDocument = async () => {
    const record = documents.find((record) => record.id === deleteId)
    if (!record) return
    await deleteDocument(record.id)
    setDocuments((current) => current.filter((entry) => entry.id !== record.id))
    setRemoved(record)
    setDeleteId(null)
  }

  const undoRemoval = async () => {
    const restored = await restoreDocument(removed.id)
    setDocuments((current) => current.some((entry) => entry.id === restored.id) ? current : [restored, ...current])
    setRemoved((current) => current?.id === restored.id ? null : current)
  }

  useEffect(() => {
    if (createIntent?.type === 'document') {
      setEditingId(null)
      setForm(EMPTY_DOCUMENT)
      setDocumentSaveError('')
      setEditorOpen(true)
    }
  }, [createIntent?.requestId, createIntent?.type])

  const toggleDocument = (documentId) => {
    setOpenDocuments((current) => {
      const next = new Set(current)
      if (next.has(documentId)) next.delete(documentId)
      else next.add(documentId)
      return next
    })
  }

  const openUpload = () => {
    setEditingId(null)
    setForm(EMPTY_DOCUMENT)
    setDocumentSaveError('')
    setEditorOpen(true)
  }

  const openEdit = (document) => {
    setEditingId(document.id)
    setForm({
      name: document.name,
      category: document.category,
      description: document.description,
      tags: document.tags.join(', '),
      file: null,
    })
    setDocumentSaveError('')
    setEditorOpen(true)
  }

  useRecordFromUrl(documents, openEdit)

  const updateField = (field, value) => {
    setForm((current) => ({ ...current, [field]: value }))
  }

  const connectGoogleDrive = async () => {
    setDriveOpen(true)
    setDriveLoading(true)
    setDriveError('')
    setDriveQuery('')
    try {
      const payload = await loadGoogleDriveFiles()
      setDriveFiles(payload.files ?? [])
    } catch (error) {
      if (
        error.message === 'Connect Google Drive first.' ||
        error.message?.includes('Google Drive') ||
        error.message?.includes('409')
      ) {
        try {
          await beginGoogleDriveOAuth()
          const payload = await loadGoogleDriveFiles()
          setDriveFiles(payload.files ?? [])
          return
        } catch (oauthError) {
          setDriveError(oauthError.message || 'Google Drive authorization was cancelled.')
          return
        }
      }
      setDriveError(error.message || 'Google Drive could not be connected.')
    } finally {
      setDriveLoading(false)
    }
  }

  const importDriveFile = async (file) => {
    const workspaceTypes = {
      'application/vnd.google-apps.document': 'Google Doc',
      'application/vnd.google-apps.spreadsheet': 'Google Sheet',
      'application/vnd.google-apps.presentation': 'Google Slides',
      'application/vnd.google-apps.form': 'Google Form',
    }
    const type =
      workspaceTypes[file.mimeType] ??
      file.name.split('.').pop()?.toUpperCase() ??
      'DRIVE'
    setDriveLoading(true)
    setDriveError('')
    try {
      const savedDocument = await persistDocument({
        id: `drive-${file.id}`,
        name: file.name,
        category: 'Google Drive',
        description: `Imported from Google Drive as ${type}.`,
        tags: ['Google Drive', ...(workspaceTypes[file.mimeType] ? ['Workspace'] : [])],
        type,
        size: file.size ? formatFileSize(Number(file.size)) : 'Cloud file',
        modifiedAt: file.modifiedTime ?? new Date().toISOString(),
        url: file.webViewLink ?? `https://drive.google.com/open?id=${file.id}`,
        driveFileId: file.id,
      })
      setDocuments((current) => [
        savedDocument,
        ...current.filter((document) => document.id !== savedDocument.id),
      ])
      setDriveOpen(false)
    } catch (error) {
      setDriveError(error.message || 'The imported file could not be saved.')
    } finally {
      setDriveLoading(false)
    }
  }

  const saveDocument = async (event) => {
    event.preventDefault()
    setDocumentSaving(true)
    setDocumentSaveError('')
    try {
      const existing = documents.find((document) => document.id === editingId)
      const file = form.file
      let driveFile = null
      if (file) {
        driveFile = await uploadGoogleDriveFile(file)
      }

      const updatedDocument = {
        ...(existing ?? {}),
        id: existing?.id ?? `drive-${driveFile.id}`,
        name: form.name || driveFile?.name || file?.name || 'Untitled document',
        category: form.category,
        description: form.description,
        tags: form.tags
          .split(',')
          .map((tag) => tag.trim())
          .filter(Boolean),
        type:
          file?.name.split('.').pop()?.toUpperCase() ??
          existing?.type ??
          'FILE',
        size: driveFile?.size
          ? formatFileSize(Number(driveFile.size))
          : file
            ? formatFileSize(file.size)
            : existing?.size ?? 'Unknown',
        modifiedAt:
          driveFile?.modifiedTime ??
          (file ? new Date().toISOString() : existing?.modifiedAt),
        url:
          driveFile?.webViewLink ??
          (driveFile?.id
            ? `https://drive.google.com/open?id=${driveFile.id}`
            : existing?.url ?? '#'),
        driveFileId: driveFile?.id ?? existing?.driveFileId,
      }

      const savedDocument = await persistDocument(updatedDocument)
      setDocuments((current) =>
        editingId
          ? current.map((document) =>
              document.id === editingId ? savedDocument : document,
            )
          : [savedDocument, ...current],
      )
      setEditorOpen(false)
    } catch (error) {
      setDocumentSaveError(
        error.code === 'auth/popup-closed-by-user'
          ? 'Google Drive upload was cancelled.'
          : error.code === 'auth/credential-already-in-use'
            ? 'This Google account is already linked to another Stride account.'
            : error.message || 'The document could not be uploaded.',
      )
    } finally {
      setDocumentSaving(false)
    }
  }

  return (
    <PageTemplate
      title="Documents"
      notices={removed && <UndoAction key={removed.id} title={`Removed “${removed.name}”`} onUndo={undoRemoval} onDismiss={() => setRemoved(null)} />}
      toolbar={
        <FilterBar
          search={
            <SearchBar
              value={query}
              onChange={setQuery}
              placeholder="Search documents by name, tag, or category"
              ariaLabel="Search documents"
            />
          }
          actions={
            <>
              <button className="secondary-button" type="button" onClick={connectGoogleDrive}>
                <FolderInput size={15} />
                Import from Drive
              </button>
              <button className="primary-button document-upload-button" type="button" onClick={openUpload}>
                <Upload size={15} />
                Upload document
              </button>
            </>
          }
        />
      }
      overlays={
        <>
          <DocumentEditorModal
            editorOpen={editorOpen}
            setEditorOpen={setEditorOpen}
            editingId={editingId}
            form={form}
            updateField={updateField}
            saveDocument={saveDocument}
            documentSaving={documentSaving}
            documentSaveError={documentSaveError}
          />
          <DriveImportModal
            driveOpen={driveOpen}
            setDriveOpen={setDriveOpen}
            driveLoading={driveLoading}
            driveError={driveError}
            driveFiles={driveFiles}
            filteredDriveFiles={filteredDriveFiles}
            driveQuery={driveQuery}
            setDriveQuery={setDriveQuery}
            onImportFile={importDriveFile}
            onRetry={connectGoogleDrive}
            projectId={import.meta.env.VITE_FIREBASE_PROJECT_ID}
          />
          <ConfirmDialog
            isOpen={Boolean(deleteId)}
            title="Delete document?"
            message={`“${documents.find((record) => record.id === deleteId)?.name || 'This document'}” will be removed. You can undo this after removal.`}
            confirmLabel="Delete document"
            onCancel={() => setDeleteId(null)}
            onConfirm={confirmDeleteDocument}
          />
        </>
      }
    >
      <div className="document-list">
        {visibleDocuments.map((document) => {
          const isOpen = openDocuments.has(document.id)
          const modifiedAt = new Date(document.modifiedAt)

          return (
            <article
              className={`contest-site-card document-list-card ${
                isOpen ? 'open' : ''
              }`}
              key={document.id}
            >
              <button
                className="contest-site-header"
                onClick={() => toggleDocument(document.id)}
                aria-expanded={isOpen}
              >
                <span className="contest-site-logo">
                  <FileText size={18} />
                </span>
                <span className="contest-site-copy">
                  <strong
                    className="document-title-link"
                    role="link"
                    tabIndex={0}
                    onClick={(event) => { event.stopPropagation(); onOpenDocument(document.id) }}
                    onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.stopPropagation(); onOpenDocument(document.id) } }}
                  >{document.name}</strong>
                  <small>{document.description}</small>
                </span>
                <span className="project-status">{document.type}</span>
                <ChevronDown size={18} />
              </button>

              {isOpen && (
                <div className="contest-site-content document-detail-content">
                  <div className="document-detail-grid">
                    <div className="document-detail-item">
                      <Files size={17} />
                      <div>
                        <span>Category</span>
                        <strong>{document.category}</strong>
                      </div>
                    </div>
                    <div className="document-detail-item">
                      <HardDrive size={17} />
                      <div>
                        <span>File size</span>
                        <strong>{document.size}</strong>
                      </div>
                    </div>
                    <div className="document-detail-item">
                      <CalendarClock size={17} />
                      <div>
                        <span>Last modified</span>
                        <strong>
                          {modifiedAt.toLocaleDateString(undefined, {
                            month: 'short',
                            day: 'numeric',
                            year: 'numeric',
                          })}
                        </strong>
                      </div>
                    </div>
                  </div>

                  <div className="document-list-footer">
                    <div className="document-tags">
                      {document.tags.map((tag) => (
                        <span key={tag}>{tag}</span>
                      ))}
                    </div>
                    <div className="document-actions">
                      <button onClick={() => openEdit(document)}>
                        <Pencil size={14} />
                        Edit
                      </button>
                      <button onClick={() => handleDeleteDocument(document.id)}>
                        <Trash2 size={14} />
                        Delete
                      </button>
                      <a href={document.url} target="_blank" rel="noreferrer">
                        <ExternalLink size={14} />
                        Open
                      </a>
                      <a
                        className="primary-document-action"
                        href={document.url}
                        download
                      >
                        <Download size={14} />
                        Download
                      </a>
                    </div>
                  </div>
                </div>
              )}
            </article>
          )
        })}
      </div>
      {!visibleDocuments.length && documents.length > 0 && (
        <EmptyState
          icon={FileText}
          title="No documents match"
          description={`Nothing matches “${query.trim()}”. Try a different search.`}
          action={<button type="button" className="secondary-button" onClick={() => setQuery('')}>Clear search</button>}
        />
      )}
      {!documents.length && (
        <EmptyState
          icon={Files}
          title="No documents yet"
          description="Upload a file or import one from Google Drive to get started."
          action={
            <div className="cluster-xs">
              <button type="button" className="primary-button" onClick={openUpload}>
                <Upload size={15} /> Upload document
              </button>
              <button type="button" className="secondary-button" onClick={connectGoogleDrive}>
                <FolderInput size={15} /> Import from Drive
              </button>
            </div>
          }
        />
      )}
    </PageTemplate>
  )
}

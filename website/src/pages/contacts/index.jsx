import { Plus, Upload } from 'lucide-react'
import { Alert, FilterBar, FilterPills, SearchBar, PageTemplate } from '../../components/ui'
import { useRecordFromUrl } from '../../hooks/useRecordFromUrl'
import { CATEGORIES } from './constants'
import { useContacts } from './useContacts'
import { useContactForm } from './useContactForm'
import { useContactImport } from './useContactImport'
import { ContactGrid } from './ContactGrid'
import { ContactFormModal } from './ContactFormModal'
import { ContactImportModal } from './ContactImportModal'

export function ContactsPage({ callCenter, onNavigate }) {
  const { contacts, setContacts, loading, error, setError, successMessage, setSuccessMessage, searchQuery, setSearchQuery, activeCategory, setActiveCategory, filteredContacts, loadAllContacts, handleDelete, handleToggleStar } =
    useContacts()

  const { isModalOpen, editingContact, isSaving, formValues, setFormValues, handleOpenAddModal, handleOpenEditModal, handleCloseModal, handleFormSubmit } = useContactForm({
    setContacts,
    setError,
    setSuccessMessage,
  })

  const { isImportModalOpen, setIsImportModalOpen, isImporting, importProgressText, fileInputRef, handleGoogleOAuthSync, handleFileUpload } = useContactImport({
    contacts,
    loadAllContacts,
    setError,
    setSuccessMessage,
  })

  useRecordFromUrl(contacts, handleOpenEditModal)

  const handleCallContact = (contact) => {
    const target = contact.phone || contact.email
    if (!target) return
    if (callCenter?.dial) {
      callCenter.dial(target, 'audio')
    } else {
      onNavigate?.('calls')
    }
  }

  const handleMailContact = (contact) => {
    if (!contact.email) return
    window.location.href = `mailto:${encodeURIComponent(contact.email)}`
  }

  return (
    <PageTemplate
      title="Contacts"
      notices={
        <>
          {error && (
            <Alert variant="error" onDismiss={() => setError(null)}>
              {error}
            </Alert>
          )}
          {successMessage && (
            <Alert variant="success" onDismiss={() => setSuccessMessage(null)}>
              {successMessage}
            </Alert>
          )}
        </>
      }
      toolbar={
        <FilterBar
          search={
            <SearchBar
              placeholder="Search contacts by name, email, phone, or company…"
              ariaLabel="Search contacts"
              value={searchQuery}
              onChange={setSearchQuery}
            />
          }
          filters={
            <FilterPills
              items={CATEGORIES}
              activeId={activeCategory}
              onChange={setActiveCategory}
              ariaLabel="Contact categories"
            />
          }
          actions={
            <>
              <button type="button" className="secondary-button" onClick={() => setIsImportModalOpen(true)} title="Import contacts from Google" aria-label="Import contacts">
                <Upload size={14} />
                <span>Import Contacts</span>
              </button>
              <button type="button" className="primary-button" onClick={handleOpenAddModal}>
                <Plus size={14} />
                <span>New Contact</span>
              </button>
            </>
          }
          isFiltered={Boolean(searchQuery || activeCategory !== 'all')}
          onReset={() => {
            setSearchQuery('')
            setActiveCategory('all')
          }}
        />
      }
      overlays={
        <>
          <ContactImportModal
            isOpen={isImportModalOpen}
            onClose={() => setIsImportModalOpen(false)}
            isImporting={isImporting}
            importProgressText={importProgressText}
            fileInputRef={fileInputRef}
            onGoogleSync={handleGoogleOAuthSync}
            onFileUpload={handleFileUpload}
          />
          <ContactFormModal
            isOpen={isModalOpen}
            onClose={handleCloseModal}
            editingContact={editingContact}
            isSaving={isSaving}
            formValues={formValues}
            setFormValues={setFormValues}
            onSubmit={handleFormSubmit}
          />
        </>
      }
    >
      <ContactGrid
        loading={loading}
        filteredContacts={filteredContacts}
        searchQuery={searchQuery}
        onToggleStar={handleToggleStar}
        onEdit={handleOpenEditModal}
        onDelete={handleDelete}
        onCall={handleCallContact}
        onMail={handleMailContact}
        onOpenAddModal={handleOpenAddModal}
        onOpenImportModal={() => setIsImportModalOpen(true)}
      />
    </PageTemplate>
  )
}

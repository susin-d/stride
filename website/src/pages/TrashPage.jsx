import '../styles/pages/trash.css'
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  BriefcaseBusiness,
  CalendarDays,
  Contact,
  CreditCard,
  FileCode2,
  Files,
  Film,
  Flag,
  FolderKanban,
  ListTodo,
  Rocket,
  RotateCcw,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react'
import {
  Alert,
  Badge,
  ConfirmDialog,
  EmptyState,
  FilterBar,
  FilterPills,
  LoadingState,
  MetricCard,
  MetricGrid,
  PageTemplate,
  SearchBar,
} from '../components/ui'
import { usePersistentState } from '../hooks/usePersistentState'
import { TRASH_FILTER_KEY } from '../lib/storageKeys'
import { emptyTrash, loadTrash, purgeTrashItem, restoreTrashItem } from '../lib/trashApi'

const KIND_META = {
  todos: { label: 'Tasks', singular: 'Task', icon: ListTodo },
  milestones: { label: 'Milestones', singular: 'Milestone', icon: Flag },
  projects: { label: 'Projects', singular: 'Project', icon: FolderKanban },
  documents: { label: 'Documents', singular: 'Document', icon: Files },
  jobs: { label: 'Jobs', singular: 'Job', icon: BriefcaseBusiness },
  hackathons: { label: 'Hackathons', singular: 'Hackathon', icon: Rocket },
  payments: { label: 'Payments', singular: 'Payment', icon: CreditCard },
  watchlist: { label: 'Watchlist', singular: 'Watchlist', icon: Film },
  contacts: { label: 'Contacts', singular: 'Contact', icon: Contact },
  eve_artifacts: { label: 'Eve Files', singular: 'Eve File', icon: FileCode2 },
  eve_skills: { label: 'Eve Skills', singular: 'Eve Skill', icon: Sparkles },
  calendar_events: { label: 'Events', singular: 'Event', icon: CalendarDays },
}

function formatDeletedDate(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

function formatDaysLeft(days) {
  if (days <= 0) return 'Purges soon'
  if (days === 1) return '1 day left'
  return `${days} days left`
}

export function TrashPage({ onRestored }) {
  const [items, setItems] = useState([])
  const [counts, setCounts] = useState({})
  const [total, setTotal] = useState(0)
  const [retentionDays, setRetentionDays] = useState(30)
  const [kindFilter, setKindFilter] = usePersistentState(TRASH_FILTER_KEY, 'all')
  const [searchQuery, setSearchQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busyKey, setBusyKey] = useState('')
  const [purgeTarget, setPurgeTarget] = useState(null)
  const [emptyConfirmOpen, setEmptyConfirmOpen] = useState(false)

  const fetchTrash = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await loadTrash()
      setItems(data.items)
      setCounts(data.counts)
      setTotal(data.total)
      setRetentionDays(data.retentionDays)
    } catch (failure) {
      setError(failure.message || 'Could not load trash.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchTrash()
  }, [fetchTrash])

  // If the saved filter kind no longer has items, fall back to 'all'
  const activeKind = kindFilter !== 'all' && !counts[kindFilter] ? 'all' : kindFilter

  const visibleItems = useMemo(() => {
    const needle = searchQuery.trim().toLowerCase()
    return items.filter((item) => {
      if (activeKind !== 'all' && item.kind !== activeKind) return false
      if (!needle) return true
      const kindLabel = KIND_META[item.kind]?.label?.toLowerCase() || item.kind
      return (
        item.title.toLowerCase().includes(needle) ||
        item.subtitle.toLowerCase().includes(needle) ||
        kindLabel.includes(needle)
      )
    })
  }, [items, activeKind, searchQuery])

  const expiringSoonCount = useMemo(
    () => items.filter((item) => item.daysRemaining <= 7).length,
    [items],
  )

  const filterPillItems = useMemo(() => {
    const pills = [{ id: 'all', label: 'All', count: total }]
    for (const [kind, meta] of Object.entries(KIND_META)) {
      if (counts[kind]) {
        pills.push({ id: kind, label: meta.label, count: counts[kind] })
      }
    }
    return pills
  }, [counts, total])

  const isFiltered = Boolean(searchQuery.trim() || activeKind !== 'all')

  const resetFilters = () => {
    setSearchQuery('')
    setKindFilter('all')
  }

  const removeItemLocally = (kind, id) => {
    setItems((current) => current.filter((item) => !(item.kind === kind && item.id === id)))
    setCounts((current) => {
      const next = { ...current }
      const remaining = (next[kind] || 1) - 1
      if (remaining <= 0) delete next[kind]
      else next[kind] = remaining
      return next
    })
    setTotal((current) => Math.max(0, current - 1))
  }

  const handleRestore = async (item) => {
    const key = `${item.kind}:${item.id}`
    setBusyKey(key)
    setError('')
    setNotice('')
    try {
      await restoreTrashItem(item.kind, item.id)
      removeItemLocally(item.kind, item.id)
      setNotice(`Restored “${item.title}”.`)
      onRestored?.()
    } catch (failure) {
      setError(failure.message || 'Could not restore item.')
    } finally {
      setBusyKey('')
    }
  }

  const handleConfirmPurge = async () => {
    if (!purgeTarget) return
    const target = purgeTarget
    const key = `${target.kind}:${target.id}`
    setBusyKey(key)
    setError('')
    setNotice('')
    try {
      await purgeTrashItem(target.kind, target.id)
      removeItemLocally(target.kind, target.id)
      setNotice(`Permanently deleted “${target.title}”.`)
    } catch (failure) {
      setError(failure.message || 'Could not permanently delete item.')
    } finally {
      setBusyKey('')
      setPurgeTarget(null)
    }
  }

  const handleConfirmEmpty = async () => {
    const targetKind = activeKind === 'all' ? '' : activeKind
    setBusyKey('empty')
    setError('')
    setNotice('')
    try {
      const purged = await emptyTrash(targetKind)
      setEmptyConfirmOpen(false)
      await fetchTrash()
      setNotice(
        purged === 1
          ? 'Permanently deleted 1 item.'
          : `Permanently deleted ${purged} items.`,
      )
    } catch (failure) {
      setError(failure.message || 'Could not empty trash.')
      setEmptyConfirmOpen(false)
    } finally {
      setBusyKey('')
    }
  }

  const emptyActionLabel =
    activeKind !== 'all'
      ? `Empty ${KIND_META[activeKind]?.label?.toLowerCase() || activeKind}`
      : 'Empty trash'

  const emptyButton = total > 0 && (
    <button
      className="danger-button"
      type="button"
      disabled={busyKey === 'empty'}
      onClick={() => setEmptyConfirmOpen(true)}
    >
      <Trash2 size={15} aria-hidden="true" /> {emptyActionLabel}
    </button>
  )

  const renderBody = () => {
    if (loading) return <LoadingState label="Loading trash" bar />
    if (visibleItems.length) {
      return (
        <>
          <ul className="trash-list" aria-label="Deleted items">
            {visibleItems.map((item) => {
              const meta = KIND_META[item.kind] || { singular: item.kind, icon: Trash2 }
              const Icon = meta.icon
              const key = `${item.kind}:${item.id}`
              const isBusy = busyKey === key || busyKey === 'empty'
              return (
                <li key={key} className="trash-item">
                  <span className="trash-item-icon" aria-hidden="true">
                    <Icon size={16} />
                  </span>
                  <div className="trash-item-copy">
                    <div className="trash-item-head">
                      <span className="trash-item-title">{item.title}</span>
                      <Badge variant="default">{meta.singular}</Badge>
                    </div>
                    <div className="trash-item-meta">
                      {item.subtitle && <span>{item.subtitle}</span>}
                      <span>Deleted {formatDeletedDate(item.deletedAt)}</span>
                    </div>
                  </div>
                  <div className="trash-item-expiry">
                    <Badge variant={item.daysRemaining <= 7 ? 'warning' : 'default'}>
                      {formatDaysLeft(item.daysRemaining)}
                    </Badge>
                  </div>
                  <div className="trash-item-actions">
                    <button
                      className="secondary-button"
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleRestore(item)}
                    >
                      <RotateCcw size={14} aria-hidden="true" /> Restore
                    </button>
                    <button
                      className="icon-button"
                      type="button"
                      disabled={isBusy}
                      aria-label={`Permanently delete ${item.title}`}
                      title="Delete forever"
                      onClick={() => setPurgeTarget(item)}
                    >
                      <Trash2 size={15} aria-hidden="true" />
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
          <p className="trash-retention-note">
            Items in Trash are automatically and permanently deleted after {retentionDays} days.
          </p>
        </>
      )
    }
    if (isFiltered) {
      return (
        <EmptyState
          icon={Search}
          title="No deleted items match"
          description="Try a different search or filter."
          action={
            <button className="secondary-button" type="button" onClick={resetFilters}>
              Clear filters
            </button>
          }
        />
      )
    }
    if (error) return null
    return (
      <EmptyState
        icon={Trash2}
        title="Trash is empty"
        description={`Deleted tasks, projects, documents, payments, and other records appear here for ${retentionDays} days before being permanently removed.`}
      />
    )
  }

  return (
    <PageTemplate
      title="Trash"
      notices={(notice || error) && (
        <>
          {notice && <Alert variant="success" onDismiss={() => setNotice('')}>{notice}</Alert>}
          {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
        </>
      )}
      toolbar={
        <FilterBar
          search={
            <SearchBar
              value={searchQuery}
              onChange={setSearchQuery}
              placeholder="Search deleted items..."
              ariaLabel="Search trash"
            />
          }
          filters={
            filterPillItems.length > 1 && (
              <FilterPills
                ariaLabel="Filter trash by type"
                items={filterPillItems}
                activeId={activeKind}
                onChange={setKindFilter}
              />
            )
          }
          actions={emptyButton}
          isFiltered={isFiltered}
          onReset={resetFilters}
        />
      }
      metrics={total > 0 && (
        <MetricGrid ariaLabel="Trash summary">
          <MetricCard className="compact" label="In Trash" value={total} detail={`${Object.keys(counts).length} categories`} />
          <MetricCard className="compact" label="Expiring within 7 days" value={expiringSoonCount} detail="Will purge automatically" />
          <MetricCard className="compact" label="Retention" value={`${retentionDays} days`} detail="Auto-purge window" />
        </MetricGrid>
      )}
      overlays={
        <>
          <ConfirmDialog
            isOpen={Boolean(purgeTarget)}
            title="Delete forever?"
            message={`“${purgeTarget?.title}” will be permanently deleted and cannot be restored.`}
            confirmLabel="Delete forever"
            onCancel={() => setPurgeTarget(null)}
            onConfirm={handleConfirmPurge}
          />
          <ConfirmDialog
            isOpen={emptyConfirmOpen}
            title={`${emptyActionLabel}?`}
            message={
              activeKind !== 'all'
                ? `All ${counts[activeKind] ?? 0} deleted ${KIND_META[activeKind]?.label?.toLowerCase() || activeKind} will be permanently removed. This cannot be undone.`
                : `All ${total} items in Trash will be permanently removed. This cannot be undone.`
            }
            confirmLabel={emptyActionLabel}
            onCancel={() => setEmptyConfirmOpen(false)}
            onConfirm={handleConfirmEmpty}
          />
        </>
      }
    >
      {renderBody()}
    </PageTemplate>
  )
}

import '../styles/pages/scheduler.css'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  FileUp,
  Inbox,
  ListTodo,
  PanelRightClose,
  PanelRightOpen,
  Plus,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-react'
import { AiGlobeIcon, Alert, EmptyState, FilterPills, LoadingState, PageTemplate } from '../components/ui'
import { usePersistentState } from '../hooks/usePersistentState'
import {
  SCHEDULER_GUIDE_PREFIX,
  SCHEDULER_RAIL_OPEN_KEY,
  SCHEDULER_RAIL_TAB_KEY,
  SCHEDULER_VIEW_KEY,
} from '../lib/storageKeys'
import { formatMessage } from '../lib/messages'
import { calendarDateKey } from '../utils/calendarEvents'
import { schedulerMessages as messages } from './scheduler/schedulerMessages'
import {
  approveIntakeItem,
  autoPlanSchedule,
  createTimetableBlock,
  deleteTimetableBlock,
  dismissIntakeItem,
  fetchIntakeItems,
  fetchSchedulerOverview,
  quickDropFile,
  quickDropText,
  rebalanceSchedule,
  saveSchedulerPreferences,
  syncAllIntakeSources,
  updateTimetableBlock,
} from '../lib/schedulerApi'
import { createTodo, updateTodo } from '../lib/todosApi'
import { TimetableGrid } from './scheduler/TimetableGrid'
import { TaskQueuePanel } from './scheduler/TaskQueuePanel'
import { BlockEditorModal } from './scheduler/BlockEditorModal'
import { SchedulerSettingsModal } from './scheduler/SchedulerSettingsModal'
import { PlannerPreviewModal } from './scheduler/PlannerPreviewModal'
import { IntakeTriagePanel } from './scheduler/IntakeTriagePanel'
import { QuickDropModal } from './scheduler/QuickDropModal'

function startOfWeek(date) {
  const d = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const day = d.getDay()
  const diff = day === 0 ? -6 : 1 - day // Monday start
  d.setDate(d.getDate() + diff)
  return d
}

export function SchedulerPage({ onTasksChanged, userId }) {
  const [view, setView] = usePersistentState(SCHEDULER_VIEW_KEY, 'week')
  const [railOpen, setRailOpen] = usePersistentState(SCHEDULER_RAIL_OPEN_KEY, true)
  const [railTab, setRailTab] = usePersistentState(SCHEDULER_RAIL_TAB_KEY, 'queue')
  const [guide, setGuide] = usePersistentState(`${SCHEDULER_GUIDE_PREFIX}${userId}`, '')
  const [anchorDate, setAnchorDate] = useState(() => new Date())
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [statusMsg, setStatusMsg] = useState('')
  const [planning, setPlanning] = useState(false)
  const [preview, setPreview] = useState(null)
  const [editorState, setEditorState] = useState({ open: false, block: null })
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [intakeItems, setIntakeItems] = useState([])
  const [syncingSources, setSyncingSources] = useState(false)
  const [quickDropOpen, setQuickDropOpen] = useState(false)
  const [overviewError, setOverviewError] = useState(null)
  const [intakeError, setIntakeError] = useState(false)
  const [lastRefresh, setLastRefresh] = useState(null)
  const loadRevision = useRef(0)

  const visibleDays = useMemo(() => {
    if (view === 'day') {
      return [new Date(anchorDate.getFullYear(), anchorDate.getMonth(), anchorDate.getDate())]
    }
    const mon = startOfWeek(anchorDate)
    return Array.from({ length: 7 }, (_, i) => {
      const d = new Date(mon)
      d.setDate(mon.getDate() + i)
      return d
    })
  }, [anchorDate, view])

  const loadOverview = useCallback(async ({ force = false } = {}) => {
    const revision = ++loadRevision.current
    setLoading(true)
    setOverviewError(null)
    try {
      const first = visibleDays[0]
      const last = new Date(visibleDays[visibleDays.length - 1])
      last.setDate(last.getDate() + 1)
      const data = await fetchSchedulerOverview(first.toISOString(), last.toISOString(), {
        includeIntake: true,
        force,
      })
      if (revision !== loadRevision.current) return
      if (Array.isArray(data?.pending_intake)) {
        setIntakeItems(data.pending_intake)
        setIntakeError(false)
      } else {
        try {
          const pending = await fetchIntakeItems('pending')
          if (revision !== loadRevision.current) return
          const hasIntake = Array.isArray(pending)
          if (hasIntake) setIntakeItems(pending)
          setIntakeError(!hasIntake)
        } catch {
          if (revision === loadRevision.current) setIntakeError(true)
        }
      }
      setOverview({ ...data, rangeStart: visibleDays[0] })
      setLastRefresh(new Date())
    } catch (err) {
      if (revision === loadRevision.current) setOverviewError(err)
    } finally {
      if (revision === loadRevision.current) setLoading(false)
    }
  }, [visibleDays])

  useEffect(() => {
    loadOverview()
    window.addEventListener('online', loadOverview)
    return () => {
      loadRevision.current += 1
      window.removeEventListener('online', loadOverview)
    }
  }, [loadOverview])

  const shiftRange = (dir) => {
    setAnchorDate((curr) => {
      const next = new Date(curr)
      next.setDate(curr.getDate() + dir * (view === 'day' ? 1 : 7))
      return next
    })
  }

  const handleSelectSlot = (day, hour) => {
    const start = new Date(day.getFullYear(), day.getMonth(), day.getDate(), hour, 0)
    const end = new Date(start.getTime() + 60 * 60 * 1000)
    setEditorState({
      open: true,
      block: { start_at: start.toISOString(), end_at: end.toISOString(), block_type: 'event' },
    })
  }

  const handleSaveBlock = async (payload) => {
    const targetId = editorState.block?.base_block_id || editorState.block?.id
    if (targetId) {
      await updateTimetableBlock(targetId, payload)
      setStatusMsg('Time block updated.')
    } else {
      await createTimetableBlock(payload)
      setStatusMsg('Time block scheduled.')
    }
    await loadOverview()
  }

  const handleDeleteBlock = async (blockId) => {
    await deleteTimetableBlock(blockId)
    setStatusMsg('Time block removed.')
    await loadOverview()
  }

  const handlePreviewPlan = async (todoIds = null) => {
    setPlanning(true)
    setError('')
    try {
      const startDate = calendarDateKey(visibleDays[0])
      const res = await autoPlanSchedule({
        start_date: startDate,
        days: view === 'day' ? 1 : 7,
        dry_run: true,
        todo_ids: todoIds,
      })
      setPreview(res)
    } catch (err) {
      setError(err.message || 'Auto-plan preview failed.')
    } finally {
      setPlanning(false)
    }
  }

  const handleApplyPreview = async () => {
    setPlanning(true)
    setError('')
    try {
      const startDate = calendarDateKey(visibleDays[0])
      const todoIds = (preview?.planned || []).map((p) => p.todo_id)
      const res = await autoPlanSchedule({
        start_date: startDate,
        days: view === 'day' ? 1 : 7,
        dry_run: false,
        todo_ids: todoIds.length ? todoIds : null,
      })
      setPreview(null)
      setStatusMsg(res.summary)
      await loadOverview()
      onTasksChanged?.()
    } catch (err) {
      setError(err.message || 'Could not apply schedule.')
    } finally {
      setPlanning(false)
    }
  }

  const handleRebalance = async () => {
    setPlanning(true)
    setError('')
    try {
      const res = await rebalanceSchedule(7)
      setStatusMsg(res.summary)
      await loadOverview()
      onTasksChanged?.()
    } catch (err) {
      setError(err.message || 'Could not rebalance schedule.')
    } finally {
      setPlanning(false)
    }
  }

  const handleAddTodo = async (payload) => {
    try {
      await createTodo(payload)
    } catch (failure) {
      if (['network', 'timeout', 'service'].includes(failure.category)) await loadOverview()
      throw failure
    }
    setStatusMsg('Task added to the queue.')
    await loadOverview()
    onTasksChanged?.()
  }

  const handleToggleTodo = async (todo) => {
    await updateTodo(todo.id, { completed: !todo.completed })
    await loadOverview()
    onTasksChanged?.()
  }

  const rangeTitle = useMemo(() => {
    const first = visibleDays[0]
    if (view === 'day') {
      return first.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })
    }
    const last = visibleDays[visibleDays.length - 1]
    const sameMonth = first.getMonth() === last.getMonth()
    if (sameMonth) {
      return `${first.toLocaleDateString(undefined, { month: 'long' })} ${first.getDate()} – ${last.getDate()}, ${last.getFullYear()}`
    }
    return `${first.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })} – ${last.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}`
  }, [visibleDays, view])

  const openTodoCount = useMemo(
    () => (overview?.todos || []).filter((t) => !t.completed).length,
    [overview?.todos],
  )
  const pendingIntakeCount = intakeItems.length
  const totalRailBadge = openTodoCount + pendingIntakeCount

  return (
    <PageTemplate
      title="Scheduler"
      variant="fill"
      className="sched-page"
      header={
        <div className="sched-topbar">
          <div className="sched-nav-group">
            <button
              type="button"
              className="sched-subtle-btn"
              onClick={() => setAnchorDate(new Date())}
            >
              Today
            </button>
            <div className="sched-step-group">
              <button
                type="button"
                className="sched-icon-btn"
                aria-label="Previous"
                onClick={() => shiftRange(-1)}
              >
                <ChevronLeft size={15} />
              </button>
              <button
                type="button"
                className="sched-icon-btn"
                aria-label="Next"
                onClick={() => shiftRange(1)}
              >
                <ChevronRight size={15} />
              </button>
            </div>
            <h2 className="sched-range-title">{rangeTitle}</h2>
          </div>

          <div className="sched-actions-group">
            <FilterPills
              ariaLabel="Timetable view"
              items={[{ id: 'day', label: 'Day' }, { id: 'week', label: 'Week' }]}
              activeId={view}
              onChange={setView}
            />

            <span className="sched-divider" aria-hidden="true" />

            <button
              type="button"
              className="sched-ghost-btn"
              onClick={() => handleSelectSlot(visibleDays[0], 9)}
            >
              <Plus size={14} aria-hidden="true" />
              <span>Block</span>
            </button>
            <button
              type="button"
              className="sched-ghost-btn"
              onClick={() => setQuickDropOpen(true)}
            >
              <FileUp size={14} aria-hidden="true" />
              <span>Quick Drop</span>
            </button>
            <button
              type="button"
              className="sched-ghost-btn"
              onClick={() => setSettingsOpen(true)}
            >
              <SlidersHorizontal size={14} aria-hidden="true" />
              <span>Hours</span>
            </button>
            <button
              type="button"
              className="sched-ghost-btn"
              onClick={handleRebalance}
              disabled={planning}
            >
              <RefreshCw size={14} aria-hidden="true" />
              <span>Rebalance</span>
            </button>

            <button
              type="button"
              className="primary-button sched-autoplan-btn"
              onClick={() => handlePreviewPlan(null)}
              disabled={planning}
            >
              <AiGlobeIcon size={15} thinking={planning} />
              <span>{planning ? 'Planning…' : 'AI Auto-Plan'}</span>
            </button>

            <button
              type="button"
              className={`sched-icon-btn sched-rail-toggle ${railOpen ? 'is-active' : ''}`}
              aria-label={railOpen ? 'Hide inspector panel' : 'Show inspector panel'}
              aria-expanded={railOpen}
              onClick={() => setRailOpen((v) => !v)}
              title={railOpen ? 'Hide inspector' : 'Show Queue & Triage'}
            >
              {railOpen ? <PanelRightClose size={15} /> : <PanelRightOpen size={15} />}
              {!railOpen && totalRailBadge > 0 && (
                <span className="sched-rail-dot" aria-label={`${totalRailBadge} items`}>
                  {totalRailBadge}
                </span>
              )}
            </button>
          </div>
        </div>
      }
      notices={
        <>
          {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
          {statusMsg && <Alert variant="success" onDismiss={() => setStatusMsg('')}>{statusMsg}</Alert>}
          {['started', 'task-created'].includes(guide) && (
            <Alert title={formatMessage(messages.guideTitle)} onDismiss={() => setGuide('dismissed')}>
              <ol>
                <li>{formatMessage(guide === 'task-created' ? messages.guideTaskAdded : messages.guideAddTask)}</li>
                <li>{formatMessage(messages.guideChooseTime)}</li>
              </ol>
              <button
                type="button"
                className="secondary-button"
                onClick={() => {
                  setRailOpen(true)
                  setRailTab('queue')
                }}
              >
                {formatMessage(messages.guideQueueLink)}
              </button>
            </Alert>
          )}
          {overviewError && overview && (
            <Alert variant="error" title={formatMessage(messages.refreshFailed)}>
              {lastRefresh && formatMessage(messages.lastUpdated, { time: new Intl.DateTimeFormat(undefined, { timeStyle: 'short' }).format(lastRefresh) })}
              <button type="button" className="secondary-button" onClick={loadOverview}>{formatMessage(messages.retryRefresh)}</button>
            </Alert>
          )}
        </>
      }
      overlays={
        <>
          <BlockEditorModal
            isOpen={editorState.open}
            initialBlock={editorState.block}
            onClose={() => setEditorState({ open: false, block: null })}
            onSave={handleSaveBlock}
            onDelete={handleDeleteBlock}
          />
          <SchedulerSettingsModal
            isOpen={settingsOpen}
            preferences={overview?.preferences}
            onClose={() => setSettingsOpen(false)}
            onSave={async (prefs) => {
              await saveSchedulerPreferences(prefs)
              setStatusMsg('Scheduler preferences saved.')
              await loadOverview()
            }}
          />
          <PlannerPreviewModal
            isOpen={Boolean(preview)}
            preview={preview}
            onClose={() => setPreview(null)}
            onApply={handleApplyPreview}
            applying={planning}
          />
          <QuickDropModal
            isOpen={quickDropOpen}
            onClose={() => setQuickDropOpen(false)}
            onSubmitText={async (text, autoApply) => {
              const created = await quickDropText(text, 'Quick Drop', autoApply)
              setStatusMsg(`Extracted ${created.length} item(s) from Quick Drop.`)
              await loadOverview()
              onTasksChanged?.()
            }}
            onSubmitFile={async (file, autoApply) => {
              const created = await quickDropFile(file, autoApply)
              setStatusMsg(`Extracted ${created.length} item(s) from ${file.name}.`)
              await loadOverview()
              onTasksChanged?.()
            }}
          />
        </>
      }
    >
      {overviewError && !overview ? (
        <EmptyState
          title={formatMessage(messages.unavailable)}
          description={formatMessage(overviewError?.category === 'offline' ? messages.rangeOffline : messages.rangeFailed)}
          action={<button type="button" className="secondary-button" onClick={loadOverview}>{formatMessage(messages.retry)}</button>}
        />
      ) : (
        <>
          {loading && <LoadingState label={formatMessage(messages.loading)} bar />}
          <div className={`sched-workspace ${railOpen ? 'has-rail' : ''}`} aria-busy={loading}>
          <TimetableGrid
            days={visibleDays}
            blocks={overview?.rangeStart === visibleDays[0] ? (overview?.blocks || []) : []}
            conflicts={overview?.rangeStart === visibleDays[0] ? (overview?.conflicts || []) : []}
            preferences={overview?.preferences}
            onSelectSlot={handleSelectSlot}
            onSelectBlock={(blk) => setEditorState({ open: true, block: blk })}
          />

          {railOpen && (
            <aside className="sched-inspector" aria-label="Scheduler inspector">
              <div className="sched-inspector-tabs" role="tablist" aria-label="Inspector sections">
                <button
                  type="button"
                  role="tab"
                  aria-selected={railTab === 'queue'}
                  className={`sched-inspector-tab ${railTab === 'queue' ? 'is-active' : ''}`}
                  onClick={() => setRailTab('queue')}
                >
                  <ListTodo size={13} aria-hidden="true" />
                  <span>Queue</span>
                  {openTodoCount > 0 && <span className="sched-tab-count">{openTodoCount}</span>}
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={railTab === 'triage'}
                  className={`sched-inspector-tab ${railTab === 'triage' ? 'is-active' : ''}`}
                  onClick={() => setRailTab('triage')}
                >
                  <Inbox size={13} aria-hidden="true" />
                  <span>Triage</span>
                  {pendingIntakeCount > 0 && <span className="sched-tab-count">{pendingIntakeCount}</span>}
                </button>
              </div>

              <div className="sched-inspector-body">
                {railTab === 'triage' ? (
                  <>
                    {intakeError && (
                      <Alert variant="error">
                        Could not refresh the intake inbox.{' '}
                        <button type="button" className="secondary-button" onClick={loadOverview}>Retry</button>
                      </Alert>
                    )}
                    {(!intakeError || intakeItems.length > 0) && (
                      <IntakeTriagePanel
                        items={intakeItems}
                        syncing={syncingSources}
                        onSyncAll={async () => {
                          setSyncingSources(true)
                          try {
                            const res = await syncAllIntakeSources()
                            setStatusMsg(`Scanned sources: ${res.total || 0} new item(s) found.`)
                            await loadOverview()
                          } catch (err) {
                            setError(err.message || 'Source scan failed.')
                          } finally {
                            setSyncingSources(false)
                          }
                        }}
                        onApprove={async (item) => {
                          await approveIntakeItem(item.id, { auto_slot: true })
                          setStatusMsg(`Approved “${item.title}”.`)
                          await loadOverview()
                          onTasksChanged?.()
                        }}
                        onDismiss={async (id) => {
                          await dismissIntakeItem(id)
                          await loadOverview()
                        }}
                      />
                    )}
                  </>
                ) : (
                  <TaskQueuePanel
                    todos={overview?.todos || []}
                    onAddTodo={handleAddTodo}
                    onToggleTodo={handleToggleTodo}
                    onAutoPlanTodo={(id) => handlePreviewPlan([id])}
                    onAutoPlanAll={() => handlePreviewPlan(null)}
                    planning={planning}
                  />
                )}
              </div>
            </aside>
          )}
        </div>
        </>
      )}
    </PageTemplate>
  )
}

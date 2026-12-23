import { CalendarDays, Clock3, Flag } from 'lucide-react'
import { formatDueDate, isOverdue } from './taskUtils'

/** Overdue flag, length, priority, due date and milestone — shared by list rows and board cards. */
export function TaskMeta({ task, milestone }) {
  return (
    <>
      {isOverdue(task) && <em className="todo-overdue-flag">Overdue</em>}
      <small><Clock3 size={12} />{task.durationMinutes}m · {task.priority}</small>
      {task.dueDate && <small><CalendarDays size={12} />{formatDueDate(task.dueDate)}</small>}
      {milestone && <small className="todo-milestone-tag"><Flag size={12} />{milestone.title}</small>}
    </>
  )
}

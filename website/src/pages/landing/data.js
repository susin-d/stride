import {
  Bot,
  CalendarClock,
  CalendarDays,
  Code2,
  FileUp,
  Mail,
  MessageCircle,
  PhoneCall,
  Sparkles,
  Workflow,
} from 'lucide-react'

export const navLinks = [
  { label: 'Intake', href: '#intake' },
  { label: 'Timetable', href: '#timetable' },
  { label: 'Eve AI', href: '#eve' },
  { label: 'Sources', href: '#sources' },
  { label: 'FAQ', href: '#faq' },
]

export const heroSourcePresets = [
  {
    id: 'all',
    label: 'All Sources',
    status: '7 channels active',
    slots: [
      { time: '09:00', title: 'Deep Work: Auth Hardening', meta: 'Locked · 90m', tone: 'blue' },
      { time: '11:30', title: 'Systems Design Interview', meta: 'Gmail -> GCal', tone: 'orange' },
      { time: '14:00', title: 'Compiler Lab Submission', meta: 'PDF Drop · 60m', tone: 'lime' },
      { time: '19:35', title: 'Codeforces Round #984', meta: 'Contest Feed', tone: 'sage' },
    ],
    eveCmd: 'plan_timetable({ days: 7, dry_run: false })',
    eveNote: '4 tasks packed into open slots with 10m buffers.',
  },
  {
    id: 'gmail',
    label: 'Gmail',
    status: '2 items staged',
    slots: [
      { time: '11:30', title: 'Systems Design Interview', meta: 'Triage -> Slotted', tone: 'orange' },
      { time: '15:00', title: 'Reply to recruiter availability', meta: 'Todo · 15m', tone: 'blue' },
      { time: '17:00', title: 'Review contract redlines', meta: 'Todo · 45m', tone: 'lime' },
    ],
    eveCmd: 'scan_gmail_schedule({ max_messages: 8 })',
    eveNote: 'Staged 2 email items in Triage Inbox with conflict check.',
  },
  {
    id: 'whatsapp',
    label: 'WhatsApp',
    status: 'Bridge synced',
    slots: [
      { time: '16:30', title: 'Team standup call', meta: 'Group -> Block', tone: 'sage' },
      { time: '18:00', title: 'Pick up hardware kit', meta: 'Self-chat -> Todo', tone: 'lime' },
      { time: '20:00', title: 'Hackathon deck sync', meta: 'Reminder · 30m', tone: 'orange' },
    ],
    eveCmd: 'process_message_for_scheduling({ source: "whatsapp" })',
    eveNote: 'Self-chat note slotted into evening window with zero overlap.',
  },
  {
    id: 'quick_drop',
    label: 'Quick Drop',
    status: 'PDF / Image / ICS',
    slots: [
      { time: '10:00', title: 'Algorithms Lecture (Mon/Wed)', meta: 'PDF -> Routine', tone: 'blue' },
      { time: '17:00', title: 'Lab 04 Deadline (Fri)', meta: 'Syllabus -> Todo', tone: 'orange' },
      { time: '14:00', title: 'Study Block (Sat)', meta: 'AI Slot · 90m', tone: 'lime' },
    ],
    eveCmd: 'quick_drop_file({ file: "fall-syllabus.pdf" })',
    eveNote: 'Parsed 12 recurring classes and 3 assignment deadlines.',
  },
]

export const triageInitialItems = [
  {
    id: 't1',
    source: 'Gmail',
    confidence: '94%',
    title: 'Systems Design Interview, Thu 11:30',
    detail: 'No calendar conflict · 60m block',
  },
  {
    id: 't2',
    source: 'WhatsApp',
    confidence: '91%',
    title: 'Ship release notes before 16:00',
    detail: 'Slots into 14:00-14:45 open window',
  },
  {
    id: 't3',
    source: 'Quick Drop',
    confidence: '98%',
    title: 'CS301 Weekly Lab (Mon/Wed 10:00)',
    detail: 'Extracted from fall-syllabus.pdf',
  },
  {
    id: 't4',
    source: 'Google Chat',
    confidence: '88%',
    title: 'Review API PR #88',
    detail: 'High priority · 30m task queue',
  },
]

export const timetableBaseSlots = [
  { id: 's1', time: '09:00-10:30', title: 'Deep Work: Scheduler API', tag: 'Locked', open: false },
  { id: 's2', time: '10:40-11:40', title: 'Algorithms Lecture', tag: 'Recurring', open: false },
  { id: 's3', time: '13:00-13:45', title: 'Open window (45m)', slottedTitle: 'Review Job Follow-ups', tag: 'AI-slotted', open: true },
  { id: 's4', time: '14:00-15:00', title: 'Open window (60m)', slottedTitle: 'Compiler Lab Submission', tag: 'AI-slotted', open: true },
  { id: 's5', time: '16:00-17:00', title: 'Product Sync', tag: 'Google Cal', open: false },
]

export const queuedTasks = [
  { id: 'q1', title: 'Review Job Follow-ups', meta: '45m · Afternoon' },
  { id: 'q2', title: 'Compiler Lab Submission', meta: '60m · High' },
  { id: 'q3', title: 'Refactor OAuth token refresh', meta: '30m · Morning' },
]

export const eveTerminalLines = [
  'find_free_slots({ date: "2026-12-07" })',
  'plan_timetable({ days: 7, dry_run: true })',
  'rebalance_timetable({ days: 7 })',
  'create_eve_schedule({ cron: "0 9 * * 1", action: "call" })',
]

export const eveDemoMessages = [
  { from: 'you', text: 'Scan my Gmail and WhatsApp, then pack tomorrow morning for deep work.' },
  { from: 'eve', text: 'Extracted 3 items. Staged 1 meeting in Triage and slotted 2 tasks into 09:00-11:30.' },
  { from: 'you', text: 'The 2pm sync ran long. Move my remaining tasks to Thursday.' },
  { from: 'eve', text: 'Moved 2 unlocked tasks into Thursday open slots with 10m buffers.' },
]

export const eveCapabilities = [
  {
    icon: Sparkles,
    title: 'Normalize seven channels',
    desc: 'One intake pipeline for Gmail, WhatsApp, Google Chat, calls, Quick Drop PDFs, ICS, and webhooks.',
  },
  {
    icon: CalendarClock,
    title: 'Pack around locked blocks',
    desc: 'Places queued tasks into open slots around classes and meetings while keeping buffers intact.',
  },
  {
    icon: PhoneCall,
    title: 'Call with morning briefings',
    desc: 'Eve calls in-app or over Twilio PSTN with overdue tasks and today’s timetable.',
  },
]

export const capabilityMatrix = [
  { icon: Mail, title: 'Gmail Intake', desc: 'Scan inbox threads for interviews, deadlines, and follow-ups.' },
  { icon: MessageCircle, title: 'WhatsApp Bridge', desc: 'Extract tasks and meeting times from chats and self-notes.' },
  { icon: FileUp, title: 'Quick Drop', desc: 'Parse syllabus PDFs, .ics exports, and timetable screenshots.' },
  { icon: CalendarDays, title: 'Google Calendar', desc: 'Read external busy blocks and push Stride slots when opted in.' },
  { icon: Workflow, title: 'GitHub, Notion & Slack', desc: 'Connect token adapters, Canvas ICS feeds, and signed webhooks.' },
  { icon: CalendarClock, title: 'Hourly Timetable', desc: 'Day, Week, and Month views with recurring routines and alerts.' },
  { icon: Code2, title: 'Builder Signals', desc: 'Jobs, hackathons, Codeforces contests, and project deadlines sync in.' },
  { icon: Bot, title: 'Eve AI Planner', desc: 'Chat or call Eve to inspect free windows and rebalance your week.' },
]

export const faqs = [
  {
    q: 'What does Stride replace?',
    a: 'Stride combines your hourly timetable, task queue, and message triage in one workspace fed by Gmail, WhatsApp, Google Calendar, Quick Drop PDFs, and coding feeds.',
  },
  {
    q: 'Will messages overwrite my calendar?',
    a: 'No. Passive channels route to the Triage Queue with confidence scores and conflict checks for 1-click approval unless you turn on auto-apply for a trusted source.',
  },
  {
    q: 'How does Quick Drop parse syllabi?',
    a: 'Drop a syllabus PDF, an .ics file, or a schedule image. Stride extracts recurring class times, exam dates, and task deadlines into staged timetable blocks.',
  },
  {
    q: 'Does it sync two-way with Google Calendar?',
    a: 'Stride stores your master timetable in PostgreSQL so recurring routines work offline. You can also enable two-way sync to push Stride blocks back to Google Calendar.',
  },
  {
    q: 'Are Workspace, Jobs, and Contests included?',
    a: 'Yes. Interviews, hackathon windows, Codeforces and LeetCode contests, and project milestones feed directly into your scheduler.',
  },
  {
    q: 'How are tokens and webhooks secured?',
    a: 'Every record is isolated by user auth. Third-party API tokens are encrypted at rest, webhook secrets are SHA-256 hashed, and external ICS feeds are SSRF-guarded.',
  },
]

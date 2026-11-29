import {
  Bot,
  CalendarClock,
  CalendarDays,
  CheckCircle2,
  Code2,
  FileUp,
  Inbox,
  Mail,
  MessageCircle,
  PhoneCall,
  Sparkles,
  Workflow,
} from 'lucide-react'

export const navLinks = [
  { label: 'Flow', href: '#folio' },
  { label: 'Eve Planner', href: '#eve' },
  { label: 'Sources', href: '#index' },
  { label: 'FAQ', href: '#faq' },
]

export const heroProof = [
  { index: '01', text: 'Gmail, WhatsApp, Chat & Call AI intake' },
  { index: '02', text: 'Quick Drop for PDFs, screenshots & ICS' },
  { index: '03', text: 'Hourly Day/Week timetable + auto-slot' },
  { index: '04', text: 'Two-way Google Calendar & conflict guard' },
]

export const heroSourcePresets = [
  {
    id: 'all',
    label: 'All Sources',
    status: 'Synced · 6 channels live',
    slots: [
      { title: '09:00 · Deep Work: Auth Hardening', meta: 'Task · 90m' },
      { title: '11:30 · Systems Design Interview', meta: 'Gmail → GCal' },
      { title: '14:00 · Compiler Lab Submission', meta: 'PDF Drop · 60m' },
      { title: '19:35 · Codeforces Round #984', meta: 'Contest Feed' },
    ],
    eveCmd: 'plan_timetable({ days: 7, dry_run: false })',
    eveNote: '4 tasks packed into open slots; 10m buffers preserved around meetings.',
  },
  {
    id: 'gmail',
    label: 'Gmail',
    status: 'Inbox scan · 2 extracted',
    slots: [
      { title: '11:30 · Systems Design Interview', meta: 'Triage → Approved' },
      { title: '15:00 · Reply to recruiter availability', meta: 'Todo · 15m' },
      { title: '17:00 · Review contract redlines', meta: 'Todo · 45m' },
    ],
    eveCmd: 'scan_gmail_schedule({ max_messages: 8 })',
    eveNote: 'Staged 2 email action items in Triage Inbox with conflict check.',
  },
  {
    id: 'whatsapp',
    label: 'WhatsApp',
    status: 'Auto-apply · active',
    slots: [
      { title: '16:30 · Team standup call', meta: 'Group → Block' },
      { title: '18:00 · Pick up hardware kit', meta: 'Self-chat → Todo' },
      { title: '20:00 · Hackathon deck sync', meta: 'Reminder · 30m' },
    ],
    eveCmd: 'process_message_for_scheduling({ source: "whatsapp" })',
    eveNote: 'Self-chat note auto-slotted into evening window without overlap.',
  },
  {
    id: 'quick_drop',
    label: 'Quick Drop',
    status: 'PDF / Image / ICS',
    slots: [
      { title: 'Mon/Wed 10:00 · Algorithms Lecture', meta: 'PDF → Routine' },
      { title: 'Fri 17:00 · Lab 04 Deadline', meta: 'Syllabus → Todo' },
      { title: 'Sat 14:00 · Study Block (90m)', meta: 'AI Auto-Slot' },
    ],
    eveCmd: 'quick_drop_file({ file: "fall-syllabus.pdf" })',
    eveNote: 'Parsed 12 recurring classes and 3 assignment deadlines into timetable.',
  },
]

export const folioScenes = [
  {
    id: 'intake',
    numeral: '01',
    pillar: 'Intake',
    label: 'AI Triage Inbox',
    icon: Inbox,
    headline: 'Every source, one triage queue',
    copy: 'Gmail threads, WhatsApp messages, Google Chat spaces, call transcripts, and Quick Drop PDFs or screenshots are normalized into structured proposals with confidence scores and conflict checks.',
    bullets: ['1-click approve & auto-slot', 'Per-source auto-apply toggles', 'Automatic deduplication'],
    vignette: {
      barLeft: 'STRIDE // AI TRIAGE INBOX',
      barRight: '3 PENDING · 0 CONFLICTS',
      cells: [
        { label: 'Gmail', value: 'Interview @ Thu 11:30', detail: '94% confidence · No conflict' },
        { label: 'WhatsApp', value: 'Ship release notes (45m)', detail: 'Auto-applied to 14:00 slot' },
        { label: 'Quick Drop', value: 'CS301 Weekly Lab', detail: 'Parsed from syllabus.pdf' },
        { label: 'Google Chat', value: 'Review API PR #88', detail: 'Queued · 30m high priority' },
      ],
    },
  },
  {
    id: 'timetable',
    numeral: '02',
    pillar: 'Schedule',
    label: 'Hourly Timetable',
    icon: CalendarClock,
    headline: 'Time-blocked days that adapt',
    copy: 'See fixed meetings, recurring weekly routines, and AI-packed task blocks on one Day/Week grid. When a meeting shifts or a task slips, rebalance the rest of your week in one click.',
    bullets: ['Day, Week & Month views', 'Recurring weekly routines', 'Locked blocks never move'],
    vignette: {
      barLeft: 'TIMETABLE // WEEK VIEW',
      barRight: 'WORK HOURS 09:00–18:00',
      cells: [
        { label: '09:00–10:30', value: 'Deep Work: Scheduler API', detail: 'Locked · Morning focus' },
        { label: '10:40–11:40', value: 'Algorithms Lecture', detail: 'Recurring · MO/WE/FR' },
        { label: '13:00–13:45', value: 'Review Job Follow-ups', detail: 'AI-slotted · 10m buffer' },
        { label: '16:00–17:00', value: 'Product Sync', detail: 'Two-way Google Calendar' },
      ],
    },
  },
  {
    id: 'tasks',
    numeral: '03',
    pillar: 'Execute',
    label: 'Smart Task Queue',
    icon: CheckCircle2,
    headline: 'Todos built for time-blocking',
    copy: 'Every task carries duration, priority, energy level, and preferred time window. Unscheduled tasks wait in your queue until you click Auto-Slot or ask Eve to pack your day.',
    bullets: ['Duration & priority weights', 'Morning / afternoon / evening fit', 'Overdue auto-rebalance'],
    vignette: {
      barLeft: 'TASK QUEUE // PRIORITIZED',
      barRight: '4 OPEN · 2 SLOTTED',
      code: [
        'POST /api/v1/scheduler/plan',
        '{',
        '  "days": 7,',
        '  "dry_run": true,',
        '  "include_external_busy": true',
        '} // -> Packed 4 tasks with 10m buffers',
      ].join('\n'),
    },
  },
  {
    id: 'connectors',
    numeral: '04',
    pillar: 'Connect',
    label: 'Connectors & Sync',
    icon: Workflow,
    headline: 'Plug in external feeds & webhooks',
    copy: 'Subscribe to Outlook or Canvas ICS URLs, receive signed webhooks from Zapier or n8n, poll Notion, Slack, or Discord, and sync Stride blocks back to Google Calendar.',
    bullets: ['Two-way Google Calendar opt-in', 'Encrypted Notion/Slack/Discord tokens', 'Signed inbound webhooks'],
    vignette: {
      barLeft: 'SOURCES HUB // LIVE CONNECTORS',
      barRight: 'ENCRYPTED AT REST',
      cells: [
        { label: 'Google Calendar', value: 'Two-way sync ready', detail: 'calendar.events opt-in' },
        { label: 'Outlook / Canvas', value: 'ICS URL feed', detail: 'SSRF-guarded polling' },
        { label: 'Notion & Slack', value: 'Token adapters', detail: 'Bot / integration sync' },
        { label: 'Zapier / n8n', value: 'Signed Webhook', detail: 'SHA-256 secret verified' },
      ],
    },
  },
]

export const eveTerminalLines = [
  'find_free_slots({ date: "2026-12-01" })',
  'plan_timetable({ days: 7, dry_run: true })',
  'rebalance_timetable({ days: 7 })',
  'create_eve_schedule({ cron: "0 9 * * 1", action: "call" })',
]

export const eveDemoMessages = [
  { from: 'you', text: 'Scan my Gmail and WhatsApp, then pack tomorrow morning for deep work.' },
  { from: 'eve', text: 'Extracted 3 items. Staged 1 meeting in Triage and slotted 2 tasks into 09:00–11:30.' },
  { from: 'you', text: 'The 2pm sync ran long — push my remaining tasks to Thursday.' },
  { from: 'eve', text: 'Rebalanced 2 unlocked tasks into Thursday open slots with 10m buffers.' },
]

export const eveCapabilities = [
  {
    icon: Sparkles,
    title: 'Multi-source AI extraction',
    desc: 'One structured intake pipeline across Gmail, WhatsApp, Google Chat, Call transcripts, Quick Drop PDFs/images, and webhooks.',
    points: ['Confidence & conflict tags', 'Deduplicated by source ID', 'Hybrid triage or auto-apply'],
  },
  {
    icon: CalendarClock,
    title: 'Conflict-aware auto-slotting',
    desc: 'Packs unscheduled todos around meetings, recurring classes, and external calendars while honoring your working hours and buffers.',
    points: ['Dry-run diff preview', 'Lock critical blocks', 'One-click day rebalance'],
  },
  {
    icon: PhoneCall,
    title: 'Voice briefings & cron',
    desc: 'Eve can call you in-app or over Twilio PSTN with your morning timetable, overdue tasks, and upcoming deadlines.',
    points: ['WebRTC live captions', 'Recurring cron schedules', 'Automated check-in prompts'],
  },
]

export const features = [
  { num: '01', icon: Mail, title: 'Gmail AI Intake', desc: 'Scan inbox threads for meetings, follow-ups, and deadlines automatically.' },
  { num: '02', icon: MessageCircle, title: 'WhatsApp Bridge', desc: 'Background message & self-chat extraction into tasks and timetable blocks.' },
  { num: '03', icon: FileUp, title: 'Quick Drop', desc: 'Drop messy notes, .ics files, PDF syllabi, or timetable screenshots.' },
  { num: '04', icon: CalendarDays, title: 'Two-Way Google Cal', desc: 'Read external busy blocks and opt into pushing Stride slots back.' },
  { num: '05', icon: Workflow, title: 'Notion, Slack & Webhooks', desc: 'Pluggable token connectors, Outlook/Canvas ICS URLs, and signed webhooks.' },
  { num: '06', icon: CalendarClock, title: 'Hourly Timetable', desc: 'Day, Week, and Month views with recurring routines and conflict alerts.' },
  { num: '07', icon: Code2, title: 'Builder Signals', desc: 'Jobs, hackathons, Codeforces/LeetCode contests, and projects feed deadlines.' },
  { num: '08', icon: Bot, title: 'Eve AI Planner', desc: 'Chat or call Eve to find free slots, pack tasks, and rebalance your week.' },
]

export const workflow = [
  {
    step: '01',
    title: 'Connect & drop sources',
    text: 'Link Gmail, Google Calendar, WhatsApp, Notion, Slack, ICS feeds, or drop a PDF/screenshot straight into Quick Drop.',
  },
  {
    step: '02',
    title: 'Triage or auto-apply',
    text: 'Choose per source whether AI stages proposals in your Triage Inbox with conflict warnings or commits directly.',
  },
  {
    step: '03',
    title: 'Auto-plan & rebalance',
    text: 'Click AI Auto-Plan to pack tasks into open slots around your routines, and Rebalance whenever plans change.',
  },
]

export const faqs = [
  {
    q: 'What is Stride?',
    a: 'An AI timetable and task scheduler that takes input from all your channels — Gmail, WhatsApp, Google Calendar, Google Chat, Calls, ICS feeds, Notion, Slack, Discord, webhooks, and Quick Drop PDFs/images — and builds a conflict-free schedule.',
  },
  {
    q: 'Will AI clutter my calendar with noisy messages?',
    a: 'No. Stride uses a Hybrid Triage Queue by default: passive channels like Gmail, Google Chat, and group chats stage proposed items with confidence scores and conflict checks for 1-click approval, while you can opt trusted sources into auto-apply.',
  },
  {
    q: 'How does Quick Drop handle PDFs and screenshots?',
    a: 'Upload a syllabus PDF, an .ics export, or a screenshot of a class/work schedule. Stride extracts text via pypdf or multimodal vision models and converts classes, deadlines, and tasks into ready-to-slot timetable items.',
  },
  {
    q: 'Does it sync two-way with Google Calendar?',
    a: 'Stride stores your timetable in its own PostgreSQL master so recurring routines and task blocks work even offline or without Google. When you want two-way sync, you can opt into the calendar.events scope to push Stride blocks to Google Calendar.',
  },
  {
    q: 'What happened to Workspace, Jobs, Contests, and Projects?',
    a: 'They are all still built in — now wired directly into your scheduler so interview dates, hackathon windows, coding contests, and project deadlines flow into your unified timetable automatically.',
  },
  {
    q: 'How are third-party tokens and data protected?',
    a: 'All data is user-scoped and isolated by auth. Third-party API/bot tokens are encrypted at rest, webhook secrets are SHA-256 hashed, and external ICS feeds are SSRF-guarded.',
  },
]

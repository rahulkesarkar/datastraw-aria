import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity, ArrowDownRight, ArrowUpRight, AudioLines, Bot, Check, CheckCircle2,
  ChevronRight, CircleHelp, Clock3, Headphones, LayoutDashboard, LoaderCircle,
  Mic, MicOff, MessageSquareText, PhoneCall, PhoneOff, Play, RefreshCw, Search,
  Settings2, ShieldCheck, Sparkles, X,
} from 'lucide-react'
import { useAriaCall, type CallStatus } from './hooks/useAriaCall'
import type { CallRecord, DashboardData, ManagerSettings, Order, TranscriptEntry } from './types'
import './App.css'

type Page = 'overview' | 'live' | 'history' | 'orders'
type Notice = { kind: 'success' | 'error' | 'info'; text: string } | null

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const DEFAULT_SETTINGS: ManagerSettings = {
  speed: 1,
  tone: 'Friendly',
  voice: 'Aoede',
  language: 'Auto-detect',
  reply_length: 'Short',
  custom_instructions: '',
}

const STARTUP_RETRY_DELAYS_MS = [1500, 2500, 4000, 6000, 8000, 8000, 8000, 8000, 8000, 8000]

async function waitForBackendReady(onRetry: () => void): Promise<void> {
  for (let attempt = 0; attempt <= STARTUP_RETRY_DELAYS_MS.length; attempt += 1) {
    let response: Response
    try {
      response = await fetch(`${API_BASE}/api/health`, {
        signal: AbortSignal.timeout(10000),
      })
    } catch {
      const delay = STARTUP_RETRY_DELAYS_MS[attempt]
      if (delay === undefined) break
      onRetry()
      await new Promise((resolve) => window.setTimeout(resolve, delay))
      continue
    }

    if (response.ok) return
    if (response.status < 500 && response.status !== 408 && response.status !== 429) {
      throw new Error(`Backend health check failed (${response.status}). Please check the deployment configuration.`)
    }

    const delay = STARTUP_RETRY_DELAYS_MS[attempt]
    if (delay === undefined) break
    onRetry()
    await new Promise((resolve) => window.setTimeout(resolve, delay))
  }

  throw new Error("Aria's server is taking longer than expected to start. Please refresh the page and try again.")
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json() as { detail?: string }
      if (body.detail) detail = body.detail
    } catch { /* response did not contain JSON */ }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}
function parseStoredDate(value?: string | null): Date | null {
  if (!value) return null

  const hasTimezone = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value)
  const date = new Date(hasTimezone ? value : `${value}Z`)

  return Number.isNaN(date.getTime()) ? null : date
}

function formatTime(value?: string | null) {
  const date = parseStoredDate(value)

  return date ? date.toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }) : "—"
}

function formatDate(value?: string | null) {
  const date = parseStoredDate(value)

  return date ? date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    timeZone: "Asia/Kolkata",
  }) : "—"
}

function formatIntent(value: string) {
  return (value || 'UNKNOWN').toLowerCase().replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function StatusPill({ status }: { status: CallStatus }) {
  const label: Record<CallStatus, string> = {
    idle: 'Ready', connecting: 'Connecting', listening: 'Listening', thinking: 'Thinking',
    speaking: 'Speaking', ended: 'Call ended', error: 'Needs attention',
  }
  return <span className={`status-pill status-${status}`}><span className="status-dot" />{label[status]}</span>
}

function SettingSelect<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: readonly T[]; onChange: (value: T) => void
}) {
  return <label className="field-label"><span>{label}</span><select value={value} onChange={(event) => onChange(event.target.value as T)}>{options.map((option) => <option key={option} value={option}>{option}</option>)}</select></label>
}

function MetricCard({ label, value, helper, icon: Icon, trend }: {
  label: string; value: string | number; helper: string; icon: typeof Activity; trend?: 'up' | 'down'
}) {
  return <article className="metric-card"><div className="metric-top"><span>{label}</span><span className="metric-icon"><Icon size={17} /></span></div><div className="metric-value">{value}</div><div className="metric-helper">{trend === 'up' ? <ArrowUpRight size={14} /> : trend === 'down' ? <ArrowDownRight size={14} /> : null}{helper}</div></article>
}

function TranscriptBubble({ entry }: { entry: TranscriptEntry }) {
  return <div className={`transcript-row ${entry.speaker === 'aria' ? 'from-aria' : 'from-customer'}`}>
    <div className="transcript-avatar">{entry.speaker === 'aria' ? <Sparkles size={15} /> : <MessageSquareText size={15} />}</div>
    <div className="transcript-body"><div className="transcript-meta"><strong>{entry.speaker === 'aria' ? 'Aria' : 'Customer'}</strong><span>{formatTime(entry.timestamp)}</span>{entry.response_time_ms != null && <span className="latency-chip">{(entry.response_time_ms / 1000).toFixed(2)}s response</span>}</div><p>{entry.text}</p></div>
  </div>
}

function App() {
  const [page, setPage] = useState<Page>('overview')
  const [settings, setSettings] = useState<ManagerSettings>(DEFAULT_SETTINGS)
  const [settingsLoaded, setSettingsLoaded] = useState(false)
  const [orders, setOrders] = useState<Order[]>([])
  const [calls, setCalls] = useState<CallRecord[]>([])
  const [dashboard, setDashboard] = useState<DashboardData>({ total_calls: 0, resolved_calls: 0, resolved_share_percent: 0, needs_follow_up_count: 0, distinct_reasons_count: 0, top_reasons: [], calls_needing_follow_up: [] })
  const [selectedCall, setSelectedCall] = useState<CallRecord | null>(null)
  const [loading, setLoading] = useState(true)
  const [backendWaking, setBackendWaking] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [notice, setNotice] = useState<Notice>(null)
  const [previewingVoice, setPreviewingVoice] = useState<string | null>(null)
  const [historyQuery, setHistoryQuery] = useState('')
  const saveTimer = useRef<number | null>(null)
  const previewAudio = useRef<HTMLAudioElement | null>(null)

  const call = useAriaCall(settings)
  const sendSettingsUpdate = call.sendSettingsUpdate

  const refreshData = useCallback(async (silent = false) => {
    if (!silent) setRefreshing(true)
    try {
      const [nextOrders, nextCalls, nextDashboard] = await Promise.all([
        api<Order[]>('/api/orders'), api<CallRecord[]>('/api/calls'), api<DashboardData>('/api/dashboard'),
      ])
      setOrders(nextOrders)
      setCalls(nextCalls)
      setDashboard(nextDashboard)
    } catch (error) {
      setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Unable to load application data.' })
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    let mounted = true

    const loadInitialData = async () => {
      try {
        await waitForBackendReady(() => {
          if (mounted) setBackendWaking(true)
        })
        if (!mounted) return

        setBackendWaking(false)
        const [nextSettings, nextOrders, nextCalls, nextDashboard] = await Promise.all([
          api<ManagerSettings>('/api/settings'),
          api<Order[]>('/api/orders'),
          api<CallRecord[]>('/api/calls'),
          api<DashboardData>('/api/dashboard'),
        ])
        if (!mounted) return

        setSettings(nextSettings)
        setOrders(nextOrders)
        setCalls(nextCalls)
        setDashboard(nextDashboard)
        setSettingsLoaded(true)
      } catch (error: unknown) {
        if (mounted) setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Unable to connect to the Aria backend.' })
      } finally {
        if (mounted) setLoading(false)
      }
    }

    void loadInitialData()
    return () => { mounted = false }
  }, [])

  useEffect(() => {
    if (!settingsLoaded) return
    if (saveTimer.current) window.clearTimeout(saveTimer.current)
    saveTimer.current = window.setTimeout(() => {
      api<ManagerSettings>('/api/settings', { method: 'PUT', body: JSON.stringify(settings) })
        .then((saved) => {
          sendSettingsUpdate(saved)
          setNotice({ kind: 'success', text: 'Manager settings saved.' })
        })
        .catch((error: unknown) => setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Could not save manager settings.' }))
    }, 350)
    return () => { if (saveTimer.current) window.clearTimeout(saveTimer.current) }
  }, [settings, settingsLoaded, sendSettingsUpdate]) // The active call is updated after the persisted server response.

  useEffect(() => {
    if (call.orderUpdates.length === 0) return
    const latest = call.orderUpdates[call.orderUpdates.length - 1]
    setOrders((current) => current.map((order) => order.order_id === latest.order_id ? { ...order, status: latest.status } : order))
  }, [call.orderUpdates])

  useEffect(() => {
    if (call.status !== 'ended' && call.status !== 'error') return
    const timer = window.setTimeout(() => void refreshData(true), 1400)
    return () => window.clearTimeout(timer)
  }, [call.status, refreshData])

  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(null), notice.kind === 'error' ? 8000 : 2800)
    return () => window.clearTimeout(timer)
  }, [notice])

  const updateSetting = <K extends keyof ManagerSettings>(key: K, value: ManagerSettings[K]) => {
    setSettings((current) => ({ ...current, [key]: value }))
  }

  const resetSettings = async () => {
    try {
      const reset = await api<ManagerSettings>('/api/settings/reset', { method: 'POST' })
      setSettings(reset)
      sendSettingsUpdate(reset)
      setNotice({ kind: 'success', text: 'All voice settings have been restored to their defaults.' })
    } catch (error) {
      setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Could not reset settings.' })
    }
  }

  const previewVoice = async (voice: 'Aoede' | 'Kore') => {
    setPreviewingVoice(voice)
    try {
      const response = await fetch(`${API_BASE}/api/voice-preview`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ voice }),
      })
      if (!response.ok) {
        let message = `Voice preview failed (${response.status}).`
        try { const body = await response.json() as { detail?: string }; if (body.detail) message = body.detail } catch { /* ignore */ }
        throw new Error(message)
      }
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      previewAudio.current?.pause()
      const audio = new Audio(url)
      previewAudio.current = audio
      audio.onended = () => URL.revokeObjectURL(url)
      await audio.play()
    } catch (error) {
      setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Voice preview could not be played.' })
    } finally {
      setPreviewingVoice(null)
    }
  }

  const resetOrders = async () => {
    try {
      await api('/api/orders/reset', { method: 'POST' })
      await refreshData(true)
      setNotice({ kind: 'success', text: 'The six original sample orders have been restored.' })
    } catch (error) {
      setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Could not reset demo orders.' })
    }
  }

  const openCall = async (callId: string) => {
    try {
      setSelectedCall(await api<CallRecord>(`/api/calls/${encodeURIComponent(callId)}`))
    } catch (error) {
      setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Could not open that call.' })
    }
  }

  const filteredCalls = useMemo(() => {
    const query = historyQuery.trim().toLowerCase()
    if (!query) return calls
    return calls.filter((item) => [item.call_id, item.customer_intent, item.order_id ?? '', item.call_summary, item.language].join(' ').toLowerCase().includes(query))
  }, [calls, historyQuery])

  const nav = [
    { id: 'overview' as const, label: 'Overview', icon: LayoutDashboard },
    { id: 'live' as const, label: 'Live agent', icon: Headphones },
    { id: 'history' as const, label: 'Call history', icon: Clock3 },
    { id: 'orders' as const, label: 'Test orders', icon: Search },
  ]

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand-lockup"><div className="brand-mark"><AudioLines size={21} /></div><div><strong>ARIA</strong><span>AURA SKINCARE</span></div></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav className="main-nav" aria-label="Main navigation">
        {nav.map(({ id, label, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? 'active' : ''}`} onClick={() => setPage(id)}><Icon size={17} /><span>{label}</span>{id === 'history' && calls.length > 0 && <span className="nav-count">{calls.length}</span>}</button>)}
      </nav>
      <div className="sidebar-bottom"><div className="secure-note"><ShieldCheck size={17} /><div><strong>Policy protected</strong><span>Brand rules always take priority.</span></div></div><div className="sidebar-version">DATastRAW · ASSESSMENT BUILD</div></div>
    </aside>

    <main className="main-area">
      <header className="topbar"><div className="breadcrumb">Aura Skincare <ChevronRight size={14} /> <strong>{nav.find((item) => item.id === page)?.label}</strong></div><div className="topbar-right"><span className="environment-chip"><span /> DEMO WORKSPACE</span><button className="icon-button" aria-label="Refresh data" onClick={() => void refreshData()} disabled={refreshing}>{refreshing ? <LoaderCircle className="spin" size={17} /> : <RefreshCw size={17} />}</button><div className="avatar">AM</div></div></header>

      {notice && <div className={`notice notice-${notice.kind}`} role="status"><span>{notice.text}</span><button onClick={() => setNotice(null)} aria-label="Dismiss message"><X size={15} /></button></div>}

      {page === 'overview' && <section className="page-content">
        <div className="page-heading"><div><div className="eyebrow">SUPPORT OPERATIONS</div><h1>Good day, Manager</h1><p>Here's what's happening across your Aura Skincare support calls.</p></div><button className="primary-button" onClick={() => setPage('live')}><PhoneCall size={16} /> Open live agent</button></div>
        <div className="metrics-grid">
          <MetricCard label="Calls handled" value={dashboard.total_calls} helper="All recorded sessions" icon={PhoneCall} />
          <MetricCard label="Resolved calls" value={dashboard.resolved_calls} helper={`${dashboard.resolved_share_percent.toFixed(1)}% resolution share`} icon={CheckCircle2} trend="up" />
          <MetricCard label="Needs follow-up" value={dashboard.needs_follow_up_count} helper="Human handoff or unresolved" icon={ArrowUpRight} />
          <MetricCard label="Support reasons" value={dashboard.distinct_reasons_count} helper="Distinct reasons recorded" icon={Activity} />
        </div>
        <div className="overview-grid">
          <section className="panel recent-panel"><div className="panel-heading"><div><h2>Recent calls</h2><p>Latest customer conversations</p></div><button className="text-button" onClick={() => setPage('history')}>View all <ChevronRight size={15} /></button></div>
            {calls.length === 0 ? <div className="empty-state"><div className="empty-icon"><PhoneCall size={22} /></div><strong>No calls yet</strong><span>Start a conversation with Aria to see call records here.</span><button className="secondary-button" onClick={() => setPage('live')}>Start a call</button></div> : <div className="call-list">{calls.slice(0, 5).map((item) => <button className="call-list-row" key={item.call_id} onClick={() => void openCall(item.call_id)}><div className="call-list-icon"><MessageSquareText size={17} /></div><div className="call-list-main"><strong>{formatIntent(item.customer_intent)}</strong><span>{item.order_id ?? item.call_id} · {formatDate(item.started_at)} at {formatTime(item.started_at)}</span></div><span className={`resolution-tag ${item.resolution_status.toLowerCase()}`}>{item.resolution_status.replaceAll('_', ' ')}</span><ChevronRight size={16} className="row-chevron" /></button>)}</div>}
          </section>
          <section className="panel reasons-panel"><div className="panel-heading"><div><h2>Top contact reasons</h2><p>Based on recorded customer intent</p></div><Activity size={18} className="muted-icon" /></div>
            {dashboard.top_reasons.length === 0 ? <div className="compact-empty">Reason breakdown will appear after your first call.</div> : <div className="reason-bars">{dashboard.top_reasons.map((reason) => { const max = Math.max(...dashboard.top_reasons.map((entry) => entry.count), 1); return <div className="reason-row" key={reason.reason}><div className="reason-label"><span>{formatIntent(reason.reason)}</span><strong>{reason.count}</strong></div><div className="reason-track"><div className="reason-fill" style={{ width: `${(reason.count / max) * 100}%` }} /></div></div> })}</div>}
          </section>
        </div>
        <div className="bottom-grid"><section className="panel handoff-panel"><div className="panel-heading"><div><h2>Calls needing follow-up</h2><p>Cases that may need a support representative</p></div><span className="small-count">{dashboard.needs_follow_up_count}</span></div>{dashboard.calls_needing_follow_up.length === 0 ? <div className="compact-empty">No outstanding follow-up cases.</div> : dashboard.calls_needing_follow_up.slice(0, 3).map((item) => <button className="followup-row" key={item.call_id} onClick={() => void openCall(item.call_id)}><div><strong>{item.order_id || item.call_id}</strong><span>{item.handoff_details?.reason || item.call_summary}</span></div><ChevronRight size={16} /></button>)}</section>
          <section className="quick-action-card"><div className="quick-action-icon"><Bot size={21} /></div><div><strong>Ready to assist</strong><p>Aria is configured for English, Hindi and Hinglish customer support.</p><button className="text-button" onClick={() => setPage('live')}>Go to live agent <ChevronRight size={15} /></button></div></section></div>
      </section>}

      {page === 'live' && <section className="page-content live-page">
        <div className="page-heading"><div><div className="eyebrow">CUSTOMER CONVERSATION</div><h1>Talk to Aria</h1><p>Start a browser-based support call. Speak naturally in English, Hindi or Hinglish.</p></div><StatusPill status={call.status} /></div>
        <div className="live-layout">
          <div className="live-main-column">
            <section className="call-stage panel">
              <div className="call-stage-top"><span className="stage-kicker"><span className="live-indicator" /> LIVE VOICE SESSION</span><span className="call-id">{call.callId ?? 'NEW SESSION'}</span></div>
              <div className={`aria-orb orb-${call.status}`}><div className="orb-inner"><AudioLines size={34} /></div><span className="orb-ring ring-one" /><span className="orb-ring ring-two" /></div>
              <h2>{call.status === 'speaking' ? 'Aria is speaking' : call.status === 'thinking' ? 'Aria is thinking' : call.status === 'listening' ? 'Aria is listening' : call.status === 'connecting' ? 'Connecting to Aria' : call.status === 'ended' ? 'Call completed' : 'Your support assistant'}</h2>
              <p className="stage-subtitle">{call.status === 'speaking' ? 'You can interrupt at any time.' : call.status === 'listening' ? 'Go ahead. Aria is listening to you.' : call.status === 'thinking' ? 'Working on the right answer.' : call.status === 'connecting' ? 'Preparing your secure voice session.' : 'Click start call and allow microphone access to begin.'}</p>
              <div className="stage-actions">{call.isActive ? <button className="end-call-button" onClick={call.endCall}><PhoneOff size={17} /> End call</button> : <button className="start-call-button" onClick={() => void call.startCall()} disabled={call.status === 'connecting'}><Mic size={18} /> Start call</button>}</div>
              {call.error && <div className="inline-error"><MicOff size={16} /><span>{call.error}</span><button onClick={call.clearError} aria-label="Dismiss error"><X size={15} /></button></div>}
              {call.handoff && <div className="handoff-banner"><div className="handoff-banner-icon"><Headphones size={18} /></div><div><strong>Human handoff recorded</strong><span>{call.handoff.customer} · {call.handoff.order_id ?? 'No verified order'} · {call.handoff.reason}</span><p>{call.handoff.summary}</p></div></div>}
            </section>
            <section className="panel test-helper-panel"><div className="panel-heading"><div><h2>Test helper</h2><p>Sample order IDs and registered phone digits</p></div><button className="reset-link" onClick={() => void resetOrders()}>Reset demo data</button></div><div className="helper-order-list">{orders.map((order) => <div className="helper-order-row" key={order.order_id}><strong>{order.order_id}</strong><span>{order.customer}</span><span className="helper-phone">Phone: <strong>{order.phone_last4}</strong></span><span className={`order-status ${order.status.toLowerCase().replaceAll(' ', '-')}`}>{order.status}</span></div>)}</div></section>
            <section className="panel transcript-panel"><div className="panel-heading"><div><h2>Live transcript</h2><p>Conversation messages and response timing</p></div><span className="transcript-count">{call.messages.length} messages</span></div>
              <div className="transcript-stream">{call.messages.length === 0 && !call.partialTranscript ? <div className="transcript-empty"><div className="transcript-empty-icon"><MessageSquareText size={20} /></div><strong>Your conversation will appear here</strong><span>Aria's replies and your spoken messages will be transcribed live.</span></div> : <>{call.messages.map((entry, index) => <TranscriptBubble key={`${entry.timestamp}-${index}`} entry={entry} />)}{call.partialTranscript && <div className={`transcript-row ${call.partialTranscript.speaker === 'aria' ? 'from-aria' : 'from-customer'} partial`}><div className="transcript-avatar"><AudioLines size={15} /></div><div className="transcript-body"><div className="transcript-meta"><strong>{call.partialTranscript.speaker === 'aria' ? 'Aria' : 'Customer'}</strong><span>Live</span></div><p>{call.partialTranscript.text}<span className="typing-cursor" /></p></div></div>}</>}</div>
              {call.responseTimes.length > 0 && <div className="latency-footer"><Clock3 size={14} /><span>Average response start: <strong>{(call.responseTimes.reduce((sum, item) => sum + item, 0) / call.responseTimes.length / 1000).toFixed(2)}s</strong></span><span>Latest: <strong>{(call.responseTimes[call.responseTimes.length - 1] / 1000).toFixed(2)}s</strong></span></div>}
            </section>
            {call.toolsUsed.length > 0 && <section className="panel tools-panel"><div className="panel-heading"><div><h2>Actions during this call</h2><p>Backend tools actually executed</p></div><ShieldCheck size={18} className="muted-icon" /></div><div className="tool-chips">{call.toolsUsed.map((tool) => <span className="tool-chip" key={tool}><Check size={13} />{tool}</span>)}</div></section>}
          </div>
          <aside className="control-column"><section className="panel control-panel"><div className="panel-heading"><div><h2><Settings2 size={17} /> Voice controls</h2><p>Manager configuration</p></div><button className="reset-link" onClick={() => void resetSettings()}>Reset</button></div>
              <div className="setting-block speed-setting"><div className="setting-title"><label htmlFor="speed-slider">Speaking speed</label><strong>{settings.speed.toFixed(1)}x</strong></div><input id="speed-slider" type="range" min="0.7" max="1.3" step="0.1" value={settings.speed} onChange={(event) => updateSetting('speed', Number(event.target.value))} /><div className="range-labels"><span>0.7x slower</span><span>1.3x faster</span></div><span className="setting-note">Applies to the next spoken response.</span></div>
              <SettingSelect label="Tone" value={settings.tone} options={['Friendly', 'Formal', 'Empathetic'] as const} onChange={(value) => updateSetting('tone', value)} />
              <div className="voice-setting"><div className="field-heading"><span>Voice</span><small>{call.isActive && call.voiceAppliesNextCall ? 'Applies from next call' : 'Choose a voice and preview it'}</small></div>{(['Aoede', 'Kore'] as const).map((voice) => <div className={`voice-option ${settings.voice === voice ? 'selected' : ''}`} key={voice}><button className="voice-choice" onClick={() => updateSetting('voice', voice)}><span className="voice-radio">{settings.voice === voice && <span />}</span><span><strong>{voice === 'Aoede' ? 'Aoede' : 'Kore'}</strong><small>{voice === 'Aoede' ? 'Breezy' : 'Firm'}</small></span></button><button className="preview-button" onClick={() => void previewVoice(voice)} disabled={previewingVoice !== null}>{previewingVoice === voice ? <LoaderCircle className="spin" size={15} /> : <Play size={14} />} Preview</button></div>)}</div>
              <SettingSelect label="Language" value={settings.language} options={['Auto-detect', 'English', 'Hindi', 'Hinglish'] as const} onChange={(value) => updateSetting('language', value)} />
              <SettingSelect label="Reply length" value={settings.reply_length} options={['Short', 'Detailed'] as const} onChange={(value) => updateSetting('reply_length', value)} />
              <label className="field-label custom-field"><span>Custom instructions</span><textarea rows={4} maxLength={1000} value={settings.custom_instructions} onChange={(event) => updateSetting('custom_instructions', event.target.value)} placeholder="Example: Mention this week's 10% offer on orders above ₹999." /><small>Brand policies always take priority over custom instructions.</small></label>
              <div className="settings-saved"><span className="saved-dot" /> Settings save automatically</div>
            </section>
            <section className="policy-reminder"><ShieldCheck size={17} /><div><strong>Policy always wins</strong><p>Aria cannot bypass verification, approve ineligible cancellations, or provide medical advice.</p></div></section>
          </aside>
        </div>
      </section>}

      {page === 'history' && <section className="page-content"><div className="page-heading"><div><div className="eyebrow">CONVERSATION RECORDS</div><h1>Call history</h1><p>Review transcripts, tool activity and outcomes from previous calls.</p></div><button className="secondary-button" onClick={() => void refreshData()}><RefreshCw size={15} /> Refresh</button></div>
        <section className="panel history-panel"><div className="history-toolbar"><div className="search-input"><Search size={16} /><input value={historyQuery} onChange={(event) => setHistoryQuery(event.target.value)} placeholder="Search by call ID, order or reason" /></div><span>{filteredCalls.length} records</span></div>
          {filteredCalls.length === 0 ? <div className="empty-state"><div className="empty-icon"><Clock3 size={22} /></div><strong>{calls.length === 0 ? 'No saved calls yet' : 'No matching calls'}</strong><span>{calls.length === 0 ? 'Completed calls will be stored here automatically.' : 'Try a different search term.'}</span></div> : <div className="table-wrap"><table className="data-table"><thead><tr><th>Call</th><th>Reason</th><th>Order</th><th>Language</th><th>Time</th><th>Outcome</th><th /></tr></thead><tbody>{filteredCalls.map((item) => <tr key={item.call_id} onClick={() => void openCall(item.call_id)}><td><strong>{item.call_id}</strong></td><td>{formatIntent(item.customer_intent)}</td><td>{item.order_id ?? '—'}</td><td>{item.language}</td><td>{formatDate(item.started_at)} · {formatTime(item.started_at)}</td><td><span className={`resolution-tag ${item.resolution_status.toLowerCase()}`}>{item.resolution_status.replaceAll('_', ' ')}</span></td><td><ChevronRight size={16} /></td></tr>)}</tbody></table></div>}
        </section>
      </section>}

      {page === 'orders' && <section className="page-content"><div className="page-heading"><div><div className="eyebrow">DEMO DATA</div><h1>Test orders</h1><p>Reference these sample records when testing verification, tracking and cancellation.</p></div><button className="secondary-button" onClick={() => void resetOrders()}><RefreshCw size={15} /> Reset demo data</button></div>
        <div className="test-data-note"><CircleHelp size={17} /><span>These are the six synthetic sample orders supplied in the assignment. Phone digits are displayed here only to support evaluator testing.</span></div>
        <section className="panel orders-panel"><div className="panel-heading"><div><h2>Aura Skincare orders</h2><p>{orders.length} original demo records · reset restores the supplied data</p></div><span className="small-count">{orders.length}</span></div><div className="table-wrap"><table className="data-table orders-table"><thead><tr><th>Order ID</th><th>Customer</th><th>Phone (last 4)</th><th>Item</th><th>Value</th><th>Status</th><th>Delivery details</th></tr></thead><tbody>{orders.map((order) => <tr key={order.order_id}><td><strong>{order.order_id}</strong></td><td>{order.customer}</td><td><span className="phone-digits">{order.phone_last4}</span></td><td>{order.item}</td><td>₹{order.amount_inr.toLocaleString('en-IN')}<small>{order.payment_type}</small></td><td><span className={`order-status ${order.status.toLowerCase().replaceAll(' ', '-')}`}>{order.status}</span></td><td>{order.courier && <strong>{order.courier} {order.tracking_id}</strong>}<small>{order.notes}</small></td></tr>)}</tbody></table></div></section>
      </section>}

      <footer className="page-footer"><span>ARIA · AURA SKINCARE CUSTOMER SUPPORT</span><span>Demo environment · Synthetic order data only</span></footer>
    </main>

    {selectedCall && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedCall(null) }}><section className="call-detail-modal" role="dialog" aria-modal="true" aria-labelledby="call-detail-title"><div className="modal-heading"><div><div className="eyebrow">SAVED CONVERSATION</div><h2 id="call-detail-title">{selectedCall.call_id}</h2><p>{formatDate(selectedCall.started_at)} · {formatTime(selectedCall.started_at)}</p></div><button className="icon-button" onClick={() => setSelectedCall(null)} aria-label="Close call details"><X size={18} /></button></div><div className="detail-summary-grid"><div><span>Customer intent</span><strong>{formatIntent(selectedCall.customer_intent)}</strong></div><div><span>Order</span><strong>{selectedCall.order_id ?? '—'}</strong></div><div><span>Verification</span><strong>{selectedCall.customer_verified ? 'Verified' : 'Not verified'}</strong></div><div><span>Resolution</span><strong>{selectedCall.resolution_status}</strong></div><div><span>Language</span><strong>{selectedCall.language}</strong></div><div><span>Sentiment</span><strong>{selectedCall.customer_sentiment}</strong></div><div><span>Human handoff</span><strong>{selectedCall.handed_off_to_human ? 'Yes' : 'No'}</strong></div></div><div className="detail-summary-text"><span>Voice settings</span><p>Speed: {selectedCall.voice_settings.speed != null ? `${selectedCall.voice_settings.speed.toFixed(1)}x` : '—'} · Tone: {selectedCall.voice_settings.tone ?? '—'} · Voice: {selectedCall.voice_settings.voice ?? '—'} · Reply length: {selectedCall.voice_settings.reply_length ?? '—'}</p></div><div className="detail-summary-text"><span>Call summary</span><p>{selectedCall.call_summary}</p></div>{selectedCall.handoff_details && <div className="detail-summary-text"><span>Human handoff</span><p>{selectedCall.handoff_details.customer} · {selectedCall.handoff_details.reason}<br />{selectedCall.handoff_details.summary}</p></div>}<div className="detail-tools"><span>Tools used</span>{selectedCall.tools_used.length ? selectedCall.tools_used.map((tool) => <span key={tool} className="tool-chip"><Check size={13} />{tool}</span>) : <small>None</small>}</div><div className="modal-transcript"><h3>Full transcript</h3>{selectedCall.transcript.length ? selectedCall.transcript.map((entry, index) => <TranscriptBubble key={`${entry.timestamp}-${index}`} entry={entry} />) : <div className="compact-empty">No transcript entries were recorded.</div>}</div></section></div>}

    {loading && <div className="loading-screen"><div className="loading-mark"><AudioLines size={24} /></div><strong>{backendWaking ? "Waking up Aria's server" : 'Preparing Aria'}</strong><span>{backendWaking ? 'The server is starting after inactivity. This may take up to a minute.' : 'Connecting to the server and loading manager settings and demo data.'}</span></div>}
  </div>
}

export default App

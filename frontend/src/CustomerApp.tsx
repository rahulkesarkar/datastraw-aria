import { useEffect, useRef, useState } from 'react'
import {
  AudioLines, Check, ChevronRight, Clock3, Headphones, Mic, MicOff,
  MessageSquareText, PhoneOff, RefreshCw, ShieldCheck, Sparkles, X,
} from 'lucide-react'
import { useAriaCall, type CallStatus } from './hooks/useAriaCall'
import type { ManagerSettings, Order, TranscriptEntry } from './types'
import './App.css'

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

type Notice = { kind: 'success' | 'error'; text: string } | null

async function waitForBackendReady(onRetry: () => void): Promise<void> {
  for (let attempt = 0; attempt <= STARTUP_RETRY_DELAYS_MS.length; attempt += 1) {
    let response: Response
    try {
      response = await fetch(`${API_BASE}/api/health`, { signal: AbortSignal.timeout(10000) })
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

function formatTime(value?: string | null) {
  if (!value) return '—'
  const hasTimezone = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value)
  const date = new Date(hasTimezone ? value : `${value}Z`)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleTimeString('en-IN', {
    hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
  })
}

function StatusPill({ status }: { status: CallStatus }) {
  const label: Record<CallStatus, string> = {
    idle: 'Ready', connecting: 'Connecting', listening: 'Listening', thinking: 'Thinking',
    speaking: 'Speaking', ended: 'Call ended', error: 'Needs attention',
  }
  return <span className={`status-pill status-${status}`}><span className="status-dot" />{label[status]}</span>
}

function TranscriptBubble({ entry }: { entry: TranscriptEntry }) {
  return <div className={`transcript-row ${entry.speaker === 'aria' ? 'from-aria' : 'from-customer'}`}>
    <div className="transcript-avatar">{entry.speaker === 'aria' ? <Sparkles size={15} /> : <MessageSquareText size={15} />}</div>
    <div className="transcript-body">
      <div className="transcript-meta">
        <strong>{entry.speaker === 'aria' ? 'Aria' : 'Customer'}</strong>
        <span>{formatTime(entry.timestamp)}</span>
        {entry.response_time_ms != null && <span className="latency-chip">{(entry.response_time_ms / 1000).toFixed(2)}s response</span>}
      </div>
      <p>{entry.text}</p>
    </div>
  </div>
}

function CustomerApp() {
  const [settings, setSettings] = useState<ManagerSettings>(DEFAULT_SETTINGS)
  const settingsRef = useRef<ManagerSettings>(DEFAULT_SETTINGS)
  const [settingsLoaded, setSettingsLoaded] = useState(false)
  const [orders, setOrders] = useState<Order[]>([])
  const [loading, setLoading] = useState(true)
  const [backendWaking, setBackendWaking] = useState(false)
  const [notice, setNotice] = useState<Notice>(null)
  const call = useAriaCall(settings)

  useEffect(() => {
    let mounted = true

    const loadCustomerData = async () => {
      try {
        await waitForBackendReady(() => {
          if (mounted) setBackendWaking(true)
        })
        if (!mounted) return
        setBackendWaking(false)
        const [nextSettings, nextOrders] = await Promise.all([
          api<ManagerSettings>('/api/settings'),
          api<Order[]>('/api/orders'),
        ])
        if (!mounted) return
        settingsRef.current = nextSettings
        setSettings(nextSettings)
        setOrders(nextOrders)
        setSettingsLoaded(true)
      } catch (error) {
        if (mounted) setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Unable to connect to Aria.' })
      } finally {
        if (mounted) setLoading(false)
      }
    }

    void loadCustomerData()
    return () => { mounted = false }
  }, [])

  // Manager settings are stored by the backend. Polling lets a separate manager
  // browser tab update an active customer call without putting manager controls
  // on the customer page or requiring a second WebSocket connection.
  useEffect(() => {
    if (!settingsLoaded) return
    let active = true

    const syncManagerSettings = async () => {
      try {
        const latest = await api<ManagerSettings>('/api/settings')
        if (!active) return
        const previous = settingsRef.current
        const changed = (Object.keys(latest) as Array<keyof ManagerSettings>)
          .some((key) => latest[key] !== previous[key])
        if (!changed) return

        settingsRef.current = latest
        setSettings(latest)
        if (call.isActive) call.sendSettingsUpdate(latest)
      } catch {
        // A temporary settings-poll failure must not interrupt an ongoing call.
      }
    }

    const interval = window.setInterval(() => void syncManagerSettings(), call.isActive ? 1000 : 2500)
    return () => {
      active = false
      window.clearInterval(interval)
    }
  }, [settingsLoaded, call.isActive, call.sendSettingsUpdate])

  useEffect(() => {
    if (call.orderUpdates.length === 0) return
    const latest = call.orderUpdates[call.orderUpdates.length - 1]
    setOrders((current) => current.map((order) => order.order_id === latest.order_id ? { ...order, status: latest.status } : order))
  }, [call.orderUpdates])

  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(null), notice.kind === 'error' ? 8000 : 2800)
    return () => window.clearTimeout(timer)
  }, [notice])

  const resetOrders = async () => {
    try {
      await api('/api/orders/reset', { method: 'POST' })
      setOrders(await api<Order[]>('/api/orders'))
      setNotice({ kind: 'success', text: 'The six original sample orders have been restored.' })
    } catch (error) {
      setNotice({ kind: 'error', text: error instanceof Error ? error.message : 'Could not reset demo orders.' })
    }
  }

  return <div className="customer-shell">
    <header className="customer-topbar">
      <a className="customer-brand" href="/" aria-label="Aura Skincare customer support home">
        <span className="customer-brand-mark"><AudioLines size={20} /></span>
        <span><strong>ARIA</strong><small>AURA SKINCARE</small></span>
      </a>
      <div className="customer-header-right">
        <span className="customer-service-label">CUSTOMER SUPPORT</span>
        <a href="/manager" className="manager-workspace-link">Manager workspace <ChevronRight size={15} /></a>
      </div>
    </header>

    <main className="customer-main">
      <div className="customer-intro">
        <div><div className="eyebrow">AURA SKINCARE SUPPORT</div><h1>How can we help today?</h1><p>Speak naturally with Aria in English, Hindi or Hinglish. No account is required.</p></div>
        <StatusPill status={call.status} />
      </div>

      {notice && <div className={`notice notice-${notice.kind}`} role="status"><span>{notice.text}</span><button onClick={() => setNotice(null)} aria-label="Dismiss message"><X size={15} /></button></div>}

      <div className="customer-grid">
        <div className="customer-call-column">
          <section className="call-stage panel customer-call-stage">
            <div className="call-stage-top"><span className="stage-kicker"><span className="live-indicator" /> LIVE VOICE SESSION</span><span className="call-id">{call.callId ?? 'NEW SESSION'}</span></div>
            <div className={`aria-orb orb-${call.status}`}><div className="orb-inner"><AudioLines size={34} /></div><span className="orb-ring ring-one" /><span className="orb-ring ring-two" /></div>
            <h2>{call.status === 'speaking' ? 'Aria is speaking' : call.status === 'thinking' ? 'Aria is thinking' : call.status === 'listening' ? 'Aria is listening' : call.status === 'connecting' ? 'Connecting to Aria' : call.status === 'ended' ? 'Call completed' : 'Your support assistant'}</h2>
            <p className="stage-subtitle">{call.status === 'speaking' ? 'You can interrupt at any time.' : call.status === 'listening' ? 'Go ahead. Aria is listening to you.' : call.status === 'thinking' ? 'Working on the right answer.' : call.status === 'connecting' ? 'Preparing your voice session.' : 'Click Start Call and allow microphone access to begin.'}</p>
            <div className="stage-actions">
              {call.isActive
                ? <button className="end-call-button" onClick={call.endCall}><PhoneOff size={17} /> End call</button>
                : <button className="start-call-button" onClick={() => void call.startCall()} disabled={call.status === 'connecting'}><Mic size={18} /> Start call</button>}
            </div>
            {call.error && <div className="inline-error"><MicOff size={16} /><span>{call.error}</span><button onClick={call.clearError} aria-label="Dismiss error"><X size={15} /></button></div>}
            {call.handoff && <div className="handoff-banner"><div className="handoff-banner-icon"><Headphones size={18} /></div><div><strong>Human handoff recorded</strong><span>{call.handoff.customer} · {call.handoff.order_id ?? 'No verified order'} · {call.handoff.reason}</span><p>{call.handoff.summary}</p></div></div>}
          </section>

          <section className="panel transcript-panel customer-transcript-panel">
            <div className="panel-heading"><div><h2>Live transcript</h2><p>Conversation messages and response timing</p></div><span className="transcript-count">{call.messages.length} messages</span></div>
            <div className="transcript-stream">
              {call.messages.length === 0 && !call.partialTranscript
                ? <div className="transcript-empty"><div className="transcript-empty-icon"><MessageSquareText size={20} /></div><strong>Your conversation will appear here</strong><span>Aria's replies and your spoken messages will be transcribed live.</span></div>
                : <>{call.messages.map((entry, index) => <TranscriptBubble key={`${entry.timestamp}-${index}`} entry={entry} />)}
                  {call.partialTranscript && <div className={`transcript-row ${call.partialTranscript.speaker === 'aria' ? 'from-aria' : 'from-customer'} partial`}><div className="transcript-avatar"><AudioLines size={15} /></div><div className="transcript-body"><div className="transcript-meta"><strong>{call.partialTranscript.speaker === 'aria' ? 'Aria' : 'Customer'}</strong><span>Live</span></div><p>{call.partialTranscript.text}<span className="typing-cursor" /></p></div></div>}
                </>}
            </div>
            {call.responseTimes.length > 0 && <div className="latency-footer"><Clock3 size={14} /><span>Average response start: <strong>{(call.responseTimes.reduce((sum, item) => sum + item, 0) / call.responseTimes.length / 1000).toFixed(2)}s</strong></span><span>Latest: <strong>{(call.responseTimes[call.responseTimes.length - 1] / 1000).toFixed(2)}s</strong></span></div>}
          </section>

          {call.toolsUsed.length > 0 && <section className="panel tools-panel"><div className="panel-heading"><div><h2>Actions during this call</h2><p>Backend tools actually executed</p></div><ShieldCheck size={18} className="muted-icon" /></div><div className="tool-chips">{call.toolsUsed.map((tool) => <span className="tool-chip" key={tool}><Check size={13} />{tool}</span>)}</div></section>}
        </div>

        <aside className="customer-aside">
          <section className="panel customer-helper-panel">
            <div className="panel-heading"><div><h2>Test helper</h2><p>Sample order IDs and registered phone digits</p></div><button className="reset-link" onClick={() => void resetOrders()}><RefreshCw size={13} /> Reset</button></div>
            <div className="customer-order-list">
              {orders.map((order) => <div className="customer-order-row" key={order.order_id}>
                <div><strong>{order.order_id}</strong><span>{order.customer}</span></div>
                <div><span className="customer-phone">Phone · <strong>{order.phone_last4}</strong></span><span className={`order-status ${order.status.toLowerCase().replaceAll(' ', '-')}`}>{order.status}</span></div>
              </div>)}
            </div>
            <p className="customer-helper-footnote">These six fictional orders are provided for assignment testing.</p>
          </section>

          <section className="panel customer-guidance-panel">
            <div className="customer-guidance-icon"><ShieldCheck size={18} /></div>
            <h2>Your details stay protected</h2>
            <p>For order-specific help, Aria will ask for your order ID and the last four digits of the registered phone number before sharing order information.</p>
          </section>
        </aside>
      </div>

      <footer className="customer-footer"><span>ARIA · AURA SKINCARE CUSTOMER SUPPORT</span><span>Browser-based voice support · No customer login required</span></footer>
    </main>

    {loading && <div className="loading-screen"><div className="loading-mark"><AudioLines size={24} /></div><strong>{backendWaking ? "Waking up Aria's server" : 'Preparing Aria'}</strong><span>{backendWaking ? 'The server is starting after inactivity. This may take up to a minute.' : 'Connecting to the support service and loading sample orders.'}</span></div>}
  </div>
}

export default CustomerApp

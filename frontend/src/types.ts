export type Tone = 'Friendly' | 'Formal' | 'Empathetic'
export type Voice = 'Aoede' | 'Kore'
export type Language = 'Auto-detect' | 'English' | 'Hindi' | 'Hinglish'
export type ReplyLength = 'Short' | 'Detailed'

export interface ManagerSettings {
  speed: number
  tone: Tone
  voice: Voice
  language: Language
  reply_length: ReplyLength
  custom_instructions: string
}

export interface Order {
  order_id: string
  customer: string
  phone_last4: string
  item: string
  amount_inr: number
  payment_type: string
  status: string
  courier?: string | null
  tracking_id?: string | null
  notes: string
}

export interface TranscriptEntry {
  speaker: 'customer' | 'aria'
  text: string
  timestamp: string
  response_time_ms?: number | null
}

export interface CallRecord {
  call_id: string
  created_at: string | null
  started_at: string | null
  ended_at: string | null
  customer_intent: string
  order_id: string | null
  customer_verified: boolean
  resolution_status: string
  tools_used: string[]
  handed_off_to_human: boolean
  language: string
  customer_sentiment: string
  voice_settings: Partial<ManagerSettings>
  call_summary: string
  transcript: TranscriptEntry[]
  response_times: number[]
  handoff_details?: {
    customer: string
    order_id: string | null
    reason: string
    summary: string
  } | null
}

export interface DashboardData {
  total_calls: number
  resolved_calls: number
  resolved_share_percent: number
  needs_follow_up_count: number
  distinct_reasons_count: number
  top_reasons: Array<{ reason: string; count: number }>
  calls_needing_follow_up: CallRecord[]
}

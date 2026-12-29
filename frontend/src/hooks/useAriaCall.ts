import { useCallback, useEffect, useRef, useState } from 'react'
import type { CallRecord, ManagerSettings, TranscriptEntry } from '../types'

export type CallStatus = 'idle' | 'connecting' | 'listening' | 'thinking' | 'speaking' | 'ended' | 'error'

function websocketUrl() {
  const configured = import.meta.env.VITE_API_BASE_URL as string | undefined
  if (configured) {
    const base = configured.replace(/^http/, 'ws').replace(/\/$/, '')
    return `${base}/ws/call`
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}/ws/call`
}

function decodeBase64Pcm(value: string): Int16Array {
  const binary = atob(value)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i)
  return new Int16Array(bytes.buffer)
}

function encodeBase64Pcm(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer)
  let binary = ""
  const chunkSize = 0x8000
  for (let offset = 0; offset < bytes.length; offset += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + chunkSize, bytes.length)))
  }
  return btoa(binary)
}

function formatError(error: unknown): string {
  if (error instanceof DOMException && error.name === 'NotAllowedError') {
    return 'Microphone permission was blocked. Allow microphone access in Chrome, then try again.'
  }
  if (error instanceof DOMException && error.name === 'NotFoundError') {
    return 'No microphone was found. Connect a microphone and try again.'
  }
  return error instanceof Error ? error.message : 'The call could not be started. Please try again.'
}

export function useAriaCall(settings: ManagerSettings) {
  const [status, setStatus] = useState<CallStatus>('idle')
  const [messages, setMessages] = useState<TranscriptEntry[]>([])
  const [partialTranscript, setPartialTranscript] = useState<{ speaker: 'customer' | 'aria'; text: string } | null>(null)
  const [responseTimes, setResponseTimes] = useState<number[]>([])
  const [toolsUsed, setToolsUsed] = useState<string[]>([])
  const [orderUpdates, setOrderUpdates] = useState<Array<{ order_id: string; status: string }>>([])
  const [handoff, setHandoff] = useState<CallRecord['handoff_details']>(null)
  const [callId, setCallId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [voiceAppliesNextCall, setVoiceAppliesNextCall] = useState(false)

  const wsRef = useRef<WebSocket | null>(null)
  const mediaStreamRef = useRef<MediaStream | null>(null)
  const audioContextRef = useRef<AudioContext | null>(null)
  const captureNodeRef = useRef<AudioWorkletNode | null>(null)
  const sourceNodeRef = useRef<MediaStreamAudioSourceNode | null>(null)
  const muteGainRef = useRef<GainNode | null>(null)
  const playbackSourcesRef = useRef<AudioBufferSourceNode[]>([])
  const nextPlaybackTimeRef = useRef(0)
  const playbackSpeedRef = useRef(settings.speed)
  const responseSpeedRef = useRef(settings.speed)
  const activeRef = useRef(false)

  useEffect(() => { playbackSpeedRef.current = settings.speed }, [settings.speed])

  const stopPlayback = useCallback(() => {
    for (const source of playbackSourcesRef.current) {
      try { source.stop() } catch { /* already stopped */ }
      try { source.disconnect() } catch { /* already disconnected */ }
    }
    playbackSourcesRef.current = []
    nextPlaybackTimeRef.current = 0
  }, [])

  const cleanupMedia = useCallback(() => {
    activeRef.current = false
    captureNodeRef.current?.port.postMessage({ type: 'reset' })
    try { sourceNodeRef.current?.disconnect() } catch { /* ignored */ }
    try { captureNodeRef.current?.disconnect() } catch { /* ignored */ }
    try { muteGainRef.current?.disconnect() } catch { /* ignored */ }
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop())
    mediaStreamRef.current = null
    sourceNodeRef.current = null
    captureNodeRef.current = null
    muteGainRef.current = null
    const context = audioContextRef.current
    audioContextRef.current = null
    if (context && context.state !== 'closed') void context.close()
    stopPlayback()
  }, [stopPlayback])

  const endCall = useCallback(() => {
    const websocket = wsRef.current
    if (websocket?.readyState === WebSocket.OPEN) {
      try { websocket.send(JSON.stringify({ type: 'call.end' })) } catch { /* connection already closing */ }
      cleanupMedia()
      window.setTimeout(() => {
        if (websocket.readyState === WebSocket.OPEN || websocket.readyState === WebSocket.CONNECTING) {
          websocket.close(1000, 'Customer ended the call')
        }
      }, 600)
    } else {
      cleanupMedia()
      wsRef.current = null
    }
    setStatus('ended')
  }, [cleanupMedia])

  const playAudioChunk = useCallback((base64Audio: string) => {
    const context = audioContextRef.current
    if (!context || context.state === 'closed') return
    const pcm = decodeBase64Pcm(base64Audio)
    if (pcm.length === 0) return
    const buffer = context.createBuffer(1, pcm.length, 24000)
    const channel = buffer.getChannelData(0)
    for (let i = 0; i < pcm.length; i += 1) channel[i] = pcm[i] < 0 ? pcm[i] / 0x8000 : pcm[i] / 0x7fff
    const source = context.createBufferSource()
    source.buffer = buffer
    const speed = responseSpeedRef.current
    source.playbackRate.value = speed
    source.connect(context.destination)
    const startAt = Math.max(context.currentTime + 0.025, nextPlaybackTimeRef.current)
    source.start(startAt)
    nextPlaybackTimeRef.current = startAt + buffer.duration / speed
    playbackSourcesRef.current.push(source)
    source.onended = () => {
      playbackSourcesRef.current = playbackSourcesRef.current.filter((item) => item !== source)
      try { source.disconnect() } catch { /* ignored */ }
    }
  }, [])

  const startCall = useCallback(async () => {
    if (activeRef.current || status === 'connecting') return
    setError(null)
    setMessages([])
    setPartialTranscript(null)
    setResponseTimes([])
    setToolsUsed([])
    setOrderUpdates([])
    setHandoff(null)
    setCallId(null)
    setVoiceAppliesNextCall(false)
    setStatus('connecting')

    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('This browser does not support microphone access. Open the application in Chrome over HTTPS or localhost.')
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
      mediaStreamRef.current = stream
      const audioContext = new AudioContext()
      audioContextRef.current = audioContext
      await audioContext.resume()
      await audioContext.audioWorklet.addModule('/pcm-capture.worklet.js')

      const microphone = audioContext.createMediaStreamSource(stream)
      const worklet = new AudioWorkletNode(audioContext, 'pcm-capture-processor', {
        numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1],
      })
      const muteGain = audioContext.createGain()
      muteGain.gain.value = 0
      microphone.connect(worklet)
      worklet.connect(muteGain)
      muteGain.connect(audioContext.destination)
      sourceNodeRef.current = microphone
      captureNodeRef.current = worklet
      muteGainRef.current = muteGain

      const websocket = new WebSocket(websocketUrl())
      wsRef.current = websocket
      websocket.binaryType = 'arraybuffer'

      worklet.port.onmessage = (event: MessageEvent<{ type: string; data: ArrayBuffer }>) => {
        if (event.data?.type === "pcm" && websocket.readyState === WebSocket.OPEN && activeRef.current) {
          const encodedAudio = encodeBase64Pcm(event.data.data)
          websocket.send(JSON.stringify({ type: "audio.chunk", data: encodedAudio }))
        }
      }

      websocket.onopen = () => {
        activeRef.current = true
        setStatus('connecting')
      }
      websocket.onmessage = (event) => {
        let message: Record<string, unknown>
        try { message = JSON.parse(String(event.data)) as Record<string, unknown> }
        catch { return }
        switch (message.type) {
          case 'call.connecting':
            if (typeof message.call_id === 'string') setCallId(message.call_id)
            setStatus('connecting')
            break
          case 'call.ready':
            if (typeof message.call_id === 'string') setCallId(message.call_id)
            setStatus('listening')
            break
          case 'call.status':
            if (['listening', 'thinking', 'speaking'].includes(String(message.status))) setStatus(message.status as CallStatus)
            break
          case 'transcript.partial':
            if ((message.speaker === 'customer' || message.speaker === 'aria') && typeof message.text === 'string') {
              setPartialTranscript({ speaker: message.speaker, text: message.text })
            }
            break
          case 'transcript.message': {
            const entry = message.message as TranscriptEntry | undefined
            if (entry?.text) {
              setMessages((current) => [...current, entry])
              setPartialTranscript(null)
            }
            break
          }
          case 'audio.start':
            responseSpeedRef.current = playbackSpeedRef.current
            if (typeof message.response_time_ms === 'number') setResponseTimes((current) => [...current, message.response_time_ms as number])
            setStatus('speaking')
            break
          case 'audio.chunk':
            if (typeof message.data === 'string') playAudioChunk(message.data)
            break
          case 'audio.interrupted':
            stopPlayback()
            setStatus('listening')
            break
          case 'audio.stop':
            if (playbackSourcesRef.current.length === 0) setStatus('listening')
            break
          case 'tool.result': {
            const name = String(message.name ?? '')
            if (name) setToolsUsed((current) => current.includes(name) ? current : [...current, name])
            const result = message.result as Record<string, unknown> | undefined
            if (name === 'cancel_order' && result?.cancelled === true && typeof result.order_id === 'string' && typeof result.status === 'string') {
              const orderId = result.order_id
              const orderStatus = result.status
              setOrderUpdates((current) => [...current.filter((item) => item.order_id !== orderId), { order_id: orderId, status: orderStatus }])
            }
            if (result?.handoff_created) {
              setHandoff({
                customer: String(result.customer ?? 'Not yet verified'),
                order_id: result.order_id ? String(result.order_id) : null,
                reason: String(result.reason ?? 'Human assistance requested'),
                summary: String(result.summary ?? ''),
              })
            }
            break
          }
          case 'settings.applied':
            setVoiceAppliesNextCall(Boolean(message.voice_applies_next_call))
            break
          case 'call.error':
            setError(String(message.message ?? 'The voice provider returned an error.'))
            setStatus('error')
            break
          case 'call.end_requested':
            endCall()
            break
          case 'call.ended':
            setStatus('ended')
            cleanupMedia()
            wsRef.current = null
            break
        }
      }
      websocket.onerror = () => {
        setError('The connection to the voice service failed. Check that the backend is running and the API key is configured.')
        setStatus('error')
      }
      websocket.onclose = () => {
        if (activeRef.current) setStatus((current) => current === 'error' ? 'error' : 'ended')
        cleanupMedia()
        wsRef.current = null
      }
    } catch (caught) {
      cleanupMedia()
      setError(formatError(caught))
      setStatus('error')
    }
  }, [cleanupMedia, endCall, playAudioChunk, status, stopPlayback])

  const sendSettingsUpdate = useCallback((updated: ManagerSettings) => {
    playbackSpeedRef.current = updated.speed
    const websocket = wsRef.current
    if (websocket?.readyState === WebSocket.OPEN && activeRef.current) {
      websocket.send(JSON.stringify({ type: 'settings.update', settings: updated }))
    }
  }, [])

  useEffect(() => () => {
    try { wsRef.current?.close(1000, 'Page closed') } catch { /* ignored */ }
    cleanupMedia()
  }, [cleanupMedia])

  return {
    status, messages, partialTranscript, responseTimes, toolsUsed, orderUpdates, handoff, callId, error,
    voiceAppliesNextCall,
    isActive: ['connecting', 'listening', 'thinking', 'speaking'].includes(status),
    startCall, endCall, sendSettingsUpdate,
    clearError: () => setError(null),
  }
}

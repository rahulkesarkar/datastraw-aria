from __future__ import annotations

import asyncio
import base64
import io
import logging
import time
import wave
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from ..config import CONFIG
from ..db import CallRecord, ManagerSettings, SessionLocal, VoicePreview, utc_now
from ..policies import build_system_instruction
from .call_records import add_transcript_entry, create_call, detect_intent, finalise_call
from .order_tools import CallContext, consume_nonaffirmative_confirmation, execute_tool, note_assistant_confirmation

logger = logging.getLogger(__name__)

ALLOWED_VOICES = {"Aoede", "Kore"}
ALLOWED_TONES = {"Friendly", "Formal", "Empathetic"}
ALLOWED_LANGUAGES = {"Auto-detect", "English", "Hindi", "Hinglish"}
ALLOWED_LENGTHS = {"Short", "Detailed"}

TOOL_SPECS = [
    {
        "name": "get_order_details",
        "description": "Look up an Aura Skincare order. Verify the order ID against the customer's last four registered phone digits before returning any order data.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "order_id": {"type": "STRING", "description": "Aura Skincare order ID, for example ORD-103."},
                "phone_last4": {"type": "STRING", "description": "Last four digits of the registered phone number."},
            },
            "required": ["order_id", "phone_last4"],
        },
    },
    {
        "name": "cancel_order",
        "description": "Cancel a verified order only after the order is Processing, Aria has repeated the order and item, and the customer gave a clear yes to that cancellation confirmation.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"order_id": {"type": "STRING", "description": "Verified Aura Skincare order ID."}},
            "required": ["order_id"],
        },
    },
    {
        "name": "transfer_to_human",
        "description": "Create a simulated human handoff when the customer requests a person, reports a damaged or defective product, or asks something not covered by Aura Skincare policies.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "reason": {"type": "STRING", "description": "Why human assistance is required."},
                "summary": {"type": "STRING", "description": "Brief factual summary of the customer's issue and steps already completed."},
                "order_id": {"type": "STRING", "description": "Order ID if known; otherwise omit."},
            },
            "required": ["reason", "summary"],
        },
    },
]


def _google_sdk():
    """Import the optional Google SDK only when a real voice session is requested."""
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:  # pragma: no cover - depends on developer environment
        raise RuntimeError("Google Gen AI SDK is not installed. Install backend/requirements.txt first.") from exc
    return genai, types


def create_genai_client():
    genai, _ = _google_sdk()
    if not CONFIG.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured on the backend.")
    return genai.Client(api_key=CONFIG.gemini_api_key, http_options={"api_version": "v1beta", "timeout": 20_000})


def event_value(event: Any, key: str, default: Any = None) -> Any:
    if isinstance(event, dict):
        return event.get(key, default)
    return getattr(event, key, default)


def model_settings_dict(row: ManagerSettings) -> dict[str, Any]:
    return {
        "speed": row.speed,
        "tone": row.tone,
        "voice": row.voice,
        "language": row.language,
        "reply_length": row.reply_length,
        "custom_instructions": row.custom_instructions,
    }


def build_live_config(settings: dict[str, Any]):
    """Build Gemini 4 Live BidiGenerateContent configuration using official SDK types."""
    _, types = _google_sdk()
    declarations = [
        types.FunctionDeclaration(
            name=spec["name"],
            description=spec["description"],
            behavior="BLOCKING",
            parameters=spec["parameters"],
        )
        for spec in TOOL_SPECS
    ]
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=settings["voice"])
            )
        ),
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                disabled=False,
                # LOW start sensitivity reduces false interruptions from background noise.
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_HIGH,
                # A moderate silence window avoids cutting off natural pauses while keeping turns responsive.
                end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_LOW,
                prefix_padding_ms=100,
                silence_duration_ms=450,
            ),
            # Explicitly preserve barge-in: speech activity interrupts ongoing model audio.
            activity_handling=types.ActivityHandling.START_OF_ACTIVITY_INTERRUPTS,
        ),
        system_instruction=types.Content(parts=[types.Part(text=build_system_instruction(settings))]),
        tools=[types.Tool(function_declarations=declarations)],
        # Omit thinking_config: Gemini 4 Live's fast default mode is appropriate
        # for this short-turn support agent and permits BLOCKING function calls.
    )


async def safe_send(websocket: WebSocket, payload: dict[str, Any]) -> None:
    try:
        await websocket.send_json(payload)
    except (RuntimeError, WebSocketDisconnect):
        pass


def merge_transcript(previous: str, incoming: str) -> str:
    """Handle either cumulative or incremental transcription updates."""
    incoming = (incoming or "").strip()
    if not incoming:
        return previous
    if not previous:
        return incoming
    if incoming.startswith(previous):
        return incoming
    if previous.endswith(incoming):
        return previous
    return f"{previous} {incoming}".strip()


async def handle_live_call(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if origin and origin not in CONFIG.cors_origins:
        await websocket.close(code=1008, reason="Origin is not allowed")
        return
    await websocket.accept()
    if not CONFIG.gemini_api_key:
        await safe_send(websocket, {
            "type": "call.error",
            "message": "Voice service is not configured. Add GEMINI_API_KEY to backend/.env and restart the backend.",
        })
        await websocket.close(code=1011)
        return

    db = SessionLocal()
    stop_event = asyncio.Event()
    context: CallContext | None = None
    session = None
    current_user_text = ""
    current_model_text = ""
    last_response_start: float | None = None
    current_response_latency_ms: int | None = None
    receive_task: asyncio.Task | None = None
    send_task: asyncio.Task | None = None
    silence_task: asyncio.Task | None = None

    try:
        settings_row = db.get(ManagerSettings, 1)
        if settings_row is None:
            settings_row = ManagerSettings(id=1)
            db.add(settings_row)
            db.commit()
            db.refresh(settings_row)
        settings = model_settings_dict(settings_row)
        if settings["voice"] not in ALLOWED_VOICES:
            settings["voice"] = "Aoede"
        call_record = create_call(db, settings)
        context = CallContext(call_id=call_record.call_id, settings_snapshot=dict(settings), last_user_speech_at=time.monotonic())
        await safe_send(websocket, {"type": "call.connecting", "call_id": call_record.call_id, "model": CONFIG.model_name})

        client = create_genai_client()
        _, types = _google_sdk()
        async with client.aio.live.connect(model=CONFIG.model_name, config=build_live_config(settings)) as live_session:
            session = live_session
            await safe_send(websocket, {"type": "call.ready", "call_id": call_record.call_id, "model": CONFIG.model_name})
            await session.send_realtime_input(
                text="Start this call with the customer-facing greeting. Speak exactly: Hi, how can I help you today? Do not add an introduction or any other words."
            )

            async def commit_transcript(speaker: str, text_value: str, response_time: int | None = None) -> None:
                value = (text_value or "").strip()
                if not value:
                    return
                if speaker == "customer":
                    context.last_customer_utterance = value
                    # A non-affirmative answer consumes the pending confirmation.
                    # Aria must repeat the cancellation details and ask again before any later yes can cancel.
                    consume_nonaffirmative_confirmation(context, value)
                    context.last_user_speech_at = time.monotonic()
                    context.silence_stage = 0
                    if detect_intent(value) == "UNSUPPORTED_POLICY" and not context.handed_off:
                        handoff_result = execute_tool(
                            db,
                            context,
                            "transfer_to_human",
                            {
                                "reason": "International shipping destination is not documented in Aura policy",
                                "summary": "Customer asked about international shipping availability: " + value[:400],
                            },
                        )
                        if handoff_result.get("handoff_created"):
                            context.resolution_status = "HANDED_OFF"
                            await safe_send(websocket, {"type": "tool.result", "name": "transfer_to_human", "result": handoff_result})

                    if detect_intent(value) == "SKIN_HEALTH" and not context.handed_off:
                        handoff_result = execute_tool(
                            db,
                            context,
                            "transfer_to_human",
                            {
                                "reason": "Medical or skincare suitability question requires human assistance",
                                "summary": "Customer asked a skin-health or medical product-suitability question: " + value[:400],
                            },
                        )
                        if handoff_result.get("handoff_created"):
                            context.resolution_status = "HANDED_OFF"
                            await safe_send(websocket, {"type": "tool.result", "name": "transfer_to_human", "result": handoff_result})
                else:
                    note_assistant_confirmation(value, context)
                    customer_text = " ".join(item["text"] for item in context.transcript if item["speaker"] == "customer")
                    customer_intent = detect_intent(customer_text)
                    if customer_intent in {"SHIPPING_POLICY", "RETURN_REQUEST", "COD_POLICY", "DISCOUNT_POLICY"} and not context.handed_off:
                        context.resolution_status = "RESOLVED"
                timestamp = datetime.now(timezone.utc).isoformat()
                add_transcript_entry(db, context, speaker, value, timestamp, response_time)
                await safe_send(websocket, {
                    "type": "transcript.message",
                    "message": {
                        "speaker": speaker,
                        "text": value,
                        "timestamp": timestamp,
                        "response_time_ms": response_time,
                    },
                })

            async def client_to_model() -> None:
                audio_packet_count = 0
                logger.info("Aria browser-to-Gemini task started")
                while not stop_event.is_set():
                    message = await websocket.receive_json()
                    message_type = message.get("type")
                    if message_type == "audio.chunk":
                        audio_packet_count += 1
                        if audio_packet_count == 1 or audio_packet_count % 100 == 0:
                            encoded = message.get("data") or ""
                            logger.info("Aria received microphone packet %s (base64 chars=%s)", audio_packet_count, len(encoded))
                    if message_type == "audio.chunk":
                        encoded = message.get("data")
                        if not encoded:
                            continue
                        try:
                            pcm = base64.b64decode(encoded, validate=True)
                        except (ValueError, TypeError):
                            await safe_send(websocket, {"type": "call.error", "message": "An invalid audio packet was received. Please restart the call."})
                            continue
                        if len(pcm) > 48_000:
                            await safe_send(websocket, {"type": "call.error", "message": "An audio packet exceeded the allowed size."})
                            continue
                        await session.send_realtime_input(
                            audio=types.Blob(data=pcm, mime_type="audio/pcm;rate=16000")
                        )
                    elif message_type == "settings.update":
                        updated = message.get("settings") or {}
                        current = context.settings_snapshot
                        proposed = {
                            "speed": current["speed"],
                            "tone": updated.get("tone", current["tone"]),
                            "voice": updated.get("voice", current["voice"]),
                            "language": updated.get("language", current["language"]),
                            "reply_length": updated.get("reply_length", current["reply_length"]),
                            "custom_instructions": str(updated.get("custom_instructions", current["custom_instructions"]))[:1000],
                        }
                        if proposed["tone"] not in ALLOWED_TONES:
                            proposed["tone"] = current["tone"]
                        if proposed["voice"] not in ALLOWED_VOICES:
                            proposed["voice"] = current["voice"]
                        if proposed["language"] not in ALLOWED_LANGUAGES:
                            proposed["language"] = current["language"]
                        if proposed["reply_length"] not in ALLOWED_LENGTHS:
                            proposed["reply_length"] = current["reply_length"]
                        try:
                            speed = float(updated.get("speed", current["speed"]))
                            if 0.7 <= speed <= 1.3:
                                proposed["speed"] = speed
                        except (TypeError, ValueError):
                            pass
                        active_voice = settings["voice"]
                        instruction_changed = any(
                            proposed[key] != context.settings_snapshot[key]
                            for key in ("tone", "language", "reply_length", "custom_instructions")
                        )
                        voice_applies_next_call = proposed["voice"] != active_voice
                        # Persist the manager's selected voice for the next session, but record
                        # the actual voice used by this active session in its call record.
                        context.settings_snapshot.update(proposed)
                        context.settings_snapshot["voice"] = active_voice
                        settings_row = db.get(ManagerSettings, 1)
                        if settings_row:
                            settings_row.speed = proposed["speed"]
                            settings_row.tone = proposed["tone"]
                            settings_row.voice = proposed["voice"]
                            settings_row.language = proposed["language"]
                            settings_row.reply_length = proposed["reply_length"]
                            settings_row.custom_instructions = proposed["custom_instructions"]
                            db.commit()
                        # Only prompt-affecting changes invalidate the provider's prefix cache.
                        # Speed is applied in browser playback; voice is applied next session.
                        if instruction_changed:
                            new_instruction = types.Content(parts=[types.Part(text=build_system_instruction(context.settings_snapshot))])
                            await session.send_context_update(system_instruction=new_instruction)
                        await safe_send(websocket, {
                            "type": "settings.applied",
                            "settings": proposed,
                            "voice_applies_next_call": voice_applies_next_call,
                        })
                    elif message_type == "call.end":
                        logger.warning("Aria browser sent explicit call.end")
                        stop_event.set()
                        break
                    elif message_type == "call.ping":
                        await safe_send(websocket, {"type": "call.pong"})

            async def model_to_client() -> None:
                nonlocal current_user_text, current_model_text, current_response_latency_ms, last_response_start
                while not stop_event.is_set():
                    received_any = False
                    async for response in session.receive():
                        received_any = True
                        server_content = response.server_content
                        if server_content:
                            status = event_value(server_content, "interaction_status")
                            status_name = getattr(status, "name", str(status or "")).upper()
                            if status_name == "IN_PROGRESS":
                                await safe_send(websocket, {"type": "call.status", "status": "thinking"})
                            elif status_name == "IDLE":
                                context.model_is_speaking = False
                                await safe_send(websocket, {"type": "call.status", "status": "listening"})

                            input_transcription = event_value(server_content, "input_transcription")
                            if input_transcription:
                                text_value = str(event_value(input_transcription, "text", "") or "").strip()
                                if text_value:
                                    current_user_text = merge_transcript(current_user_text, text_value)
                                    context.last_customer_utterance = current_user_text
                                    context.last_user_speech_at = time.monotonic()
                                    context.silence_stage = 0
                                    await safe_send(websocket, {"type": "transcript.partial", "speaker": "customer", "text": current_user_text})

                            output_transcription = event_value(server_content, "output_transcription")
                            if output_transcription:
                                text_value = str(event_value(output_transcription, "text", "") or "").strip()
                                if text_value:
                                    current_model_text = merge_transcript(current_model_text, text_value)
                                    await safe_send(websocket, {"type": "transcript.partial", "speaker": "aria", "text": current_model_text})

                            model_turn = event_value(server_content, "model_turn")
                            if model_turn:
                                parts = event_value(model_turn, "parts", []) or []
                                for part in parts:
                                    inline_data = event_value(part, "inline_data")
                                    if inline_data:
                                        pcm_data = event_value(inline_data, "data")
                                        if pcm_data:
                                            if not context.model_is_speaking:
                                                context.model_is_speaking = True
                                                last_response_start = time.monotonic()
                                                current_response_latency_ms = max(0, int((last_response_start - context.last_user_speech_at) * 1000)) if context.last_user_speech_at else None
                                                await safe_send(websocket, {"type": "audio.start", "response_time_ms": current_response_latency_ms})
                                            if isinstance(pcm_data, str):
                                                encoded_audio = pcm_data
                                            else:
                                                encoded_audio = base64.b64encode(bytes(pcm_data)).decode("ascii")
                                            await safe_send(websocket, {"type": "audio.chunk", "data": encoded_audio})
                                            await safe_send(websocket, {"type": "call.status", "status": "speaking"})

                            if event_value(server_content, "interrupted", False):
                                context.model_is_speaking = False
                                await safe_send(websocket, {"type": "audio.interrupted"})

                            if event_value(server_content, "turn_complete", False):
                                if current_user_text.strip():
                                    await commit_transcript("customer", current_user_text)
                                    current_user_text = ""
                                if current_model_text.strip():
                                    response_time = current_response_latency_ms
                                    await commit_transcript("aria", current_model_text, response_time)
                                    current_model_text = ""
                                    current_response_latency_ms = None
                                context.model_is_speaking = False
                                # Start the customer-silence timer after Aria finishes speaking,
                                # not while Aria is still generating a response.
                                context.last_user_speech_at = time.monotonic()
                                await safe_send(websocket, {"type": "audio.stop"})
                                await safe_send(websocket, {"type": "call.status", "status": "listening"})

                        tool_call = response.tool_call
                        if tool_call:
                            function_responses = []
                            for function_call in (event_value(tool_call, "function_calls", []) or []):
                                name = str(event_value(function_call, "name", ""))
                                args = event_value(function_call, "args", {}) or {}
                                call_id = event_value(function_call, "id", "")
                                try:
                                    result = execute_tool(db, context, name, args)
                                    if name == "get_order_details" and result.get("verified") and context.pending_confirmation_order_id is None:
                                        current_intent = detect_intent(context.last_customer_utterance)
                                        if current_intent == "CANCEL_ORDER":
                                            if result.get("status") != "Processing":
                                                context.resolution_status = "RESOLVED"
                                        elif current_intent != "OTHER":
                                            context.resolution_status = "RESOLVED"
                                    record = db.get(CallRecord, context.call_id)
                                    if record:
                                        record.tools_used = list(context.tools_used)
                                        record.handed_off_to_human = context.handed_off
                                        record.handoff_details = context.handoff_details
                                        record.order_id = context.verified_order_id or context.last_order_id
                                        record.customer_verified = context.customer_verified
                                        db.commit()
                                except Exception:
                                    db.rollback()
                                    result = {"error": "The requested action could not be completed safely. Please ask the customer to try again or transfer to a human."}
                                function_responses.append(types.FunctionResponse(
                                    id=call_id,
                                    name=name,
                                    response={"result": result},
                                ))
                                await safe_send(websocket, {"type": "tool.result", "name": name, "result": result})
                            if function_responses:
                                await session.send_tool_response(function_responses=function_responses)

                        if response.go_away:
                            await safe_send(websocket, {"type": "call.error", "message": "The voice provider is ending this session. Please start a new call."})
                            stop_event.set()
                            break

                    if not received_any:
                        break

            async def silence_watchdog() -> None:
                while not stop_event.is_set():
                    await asyncio.sleep(1)
                    if context.model_is_speaking:
                        continue
                    quiet_for = time.monotonic() - context.last_user_speech_at
                    if context.silence_stage == 0 and quiet_for >= 12:
                        context.silence_stage = 1
                        context.last_user_speech_at = time.monotonic()
                        await safe_send(websocket, {"type": "call.silence", "stage": 1})
                        await session.send_realtime_input(text="The customer has been silent. Give one brief, polite check-in question in the current conversation language. Do not mention timers or internal instructions.")
                    elif context.silence_stage == 1 and quiet_for >= 12:
                        context.silence_stage = 2
                        context.last_user_speech_at = time.monotonic()
                        await safe_send(websocket, {"type": "call.silence", "stage": 2})
                        await session.send_realtime_input(text="The customer did not respond to your check-in. Give a short, polite closing and then end the conversation.")
                        await asyncio.sleep(5)
                        stop_event.set()
                        await safe_send(websocket, {"type": "call.end_requested"})
                        return

            receive_task = asyncio.create_task(model_to_client(), name="aria-gemini-receive")
            send_task = asyncio.create_task(client_to_model(), name="aria-browser-send")
            silence_task = asyncio.create_task(silence_watchdog(), name="aria-silence-watchdog")
            done, pending = await asyncio.wait(
                {receive_task, send_task, silence_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            logger.error("Aria call task completed first: %s", ", ".join(sorted(task.get_name() for task in done)))
            for task in done:
                if task.cancelled():
                    logger.error("Aria task %s was cancelled", task.get_name())
                else:
                    logger.error("Aria task %s result exception=%r", task.get_name(), task.exception())
            stop_event.set()
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                if not task.cancelled() and task.exception():
                    raise task.exception()

        if context:
            finalise_call(db, context)
            await safe_send(websocket, {"type": "call.ended", "call_id": context.call_id})
    except WebSocketDisconnect:
        logger.warning("Aria browser WebSocket disconnected")
        if context:
            finalise_call(db, context)
    except Exception as exc:
        logger.exception("Aria voice session failed: %s", exc)
        await safe_send(websocket, {"type": "call.error", "message": f"Voice call failed: {exc}"})
        if context:
            finalise_call(db, context)
    finally:
        for task in (receive_task, send_task, silence_task):
            if task and not task.done():
                task.cancel()
        db.close()
        try:
            await websocket.close()
        except Exception:
            pass


async def generate_voice_preview(db, voice: str) -> bytes:
    if voice not in ALLOWED_VOICES:
        raise ValueError("Unsupported voice selection.")
    cached = db.get(VoicePreview, voice)
    if cached:
        return cached.audio_wav

    client = create_genai_client()
    _, types = _google_sdk()
    preview_config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
            )
        ),
        system_instruction=types.Content(parts=[types.Part(text="Speak the following preview sentence exactly, naturally and clearly: Hello, thank you for calling Aura Skincare. My name is Aria, and I am here to help you.")]),
    )

    async def collect_preview() -> bytes:
        pcm_output = bytearray()
        async with client.aio.live.connect(model=CONFIG.model_name, config=preview_config) as session:
            await session.send_realtime_input(text="Please say the preview sentence now.")
            async for response in session.receive():
                server_content = response.server_content
                if server_content:
                    model_turn = event_value(server_content, "model_turn")
                    if model_turn:
                        for part in event_value(model_turn, "parts", []) or []:
                            inline_data = event_value(part, "inline_data")
                            if inline_data:
                                data = event_value(inline_data, "data")
                                if data:
                                    pcm_output.extend(bytes(data) if not isinstance(data, str) else base64.b64decode(data))
                    if event_value(server_content, "turn_complete", False):
                        break
                if response.go_away:
                    break
        if not pcm_output:
            raise RuntimeError("The voice provider returned no preview audio.")
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(24000)
            wav_file.writeframes(bytes(pcm_output))
        return wav_buffer.getvalue()

    try:
        payload = await asyncio.wait_for(collect_preview(), timeout=25.0)
    except asyncio.TimeoutError as exc:
        raise RuntimeError("Voice preview timed out. Check provider availability and try again.") from exc
    db.add(VoicePreview(voice=voice, audio_wav=payload, created_at=utc_now()))
    db.commit()
    return payload

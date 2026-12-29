# Validation Status — Aria, Aura Skincare

Last updated: 29 December 2026

## 1. Automated and local environment checks

- Backend automated tests: **38 passed** (the local pytest run completed successfully).
- Frontend TypeScript check and production build: **passed** (Vite transformed 2,243 modules).
- AudioWorklet JavaScript syntax check: **passed** (node --check returned without an error).
- Backend health endpoint: **HTTP 200**; the response reported status=ok, voice provider configured, and model gemini-4-live.
- Frontend development server: **HTTP 200** at the local Vite URL.
- The app was opened and tested in Chrome with microphone access.

## 2. Live browser checks completed

### Voice conversations and policies

- Aria greeted the customer and handled multiple spoken turns in Chrome.
- Shipping policy: free shipping at ₹499 and above; ₹50 below ₹499.
- Delivery timeframe: 3–5 business days.
- Returns: Aria stated the 7-day window and the unopened, unused and original-packaging conditions; it explicitly confirmed that an opened product cannot be returned.
- Damaged product: Aria stated the 48-hour reporting deadline, requested photos, and recorded a simulated human handoff. The handoff panel showed the reason and summary. One response repeated the human-connection message.
- Medical/product-suitability question: Aria declined to provide medical or suitability advice and recorded a human handoff.
- COD: Aria rejected a ₹2,799 order for COD and accepted a ₹2,000 order with UPI at the door.
- The live transcript displayed customer and Aria messages with response-start timing information.

### Order verification and cancellation guardrails

- Aria asked for both the order ID and the last four registered phone digits.
- When the order ID was supplied without the phone digits, Aria withheld order details and asked for the missing verification value.
- ORD-103 was verified using 1177; Aria reported the order as Processing.
- Aria repeated the exact order and product, requested explicit confirmation, and cancelled only after the customer confirmed.
- A later verified lookup reported ORD-103 as Cancelled.
- ORD-101 (Out for Delivery) and ORD-105 (Shipped) were not cancelled. Aria explained that delivery could be refused at the door.

### Interruption, silence and voice controls

- During a live response, Aria stopped speaking when the customer interrupted and listened for the follow-up. The transcript captured only part of the interruption phrase, so speech recognition during barge-in was not fully accurate.
- During a silence test, Aria issued a check-in, later gave a polite closing that it would end the chat, and the call ended automatically without the customer pressing End Call. The transcript also showed extra prompts and a customer entry matching Aria's greeting, consistent with possible speaker-to-microphone echo. Automatic termination worked; the exact one-check-in sequence still needs a clean test with acoustic echo isolated.
- The Manager Panel showed the 0.7x–1.3x speaking-speed range with 1.0x default. The user confirmed the audible speed tests had already been completed.
- Manager voice-related tests completed earlier included tone changes, voice previews (Aoede and Kore), language controls (Auto-detect, English, Hindi and Hinglish), Short and Detailed replies, custom instructions, settings persistence after refresh, reset to defaults, and the next-call application behaviour for settings that cannot change mid-call.
- Background-noise tolerance has not been independently verified.
- The response-start timing shown in the interface is a diagnostic value. I have not independently measured customer-finish-to-first-audio latency against the assignment's under-2-second target.

## 3. Call history, records and Option A dashboard

- Call history remained visible after a browser refresh.
- The individual call-detail view opened from the history list. It includes structured fields for call ID, customer intent, order ID, verification, resolution, tools, handoff, language, sentiment, voice settings and call summary. The saved values still need a field-by-field audit against each live scenario.
- Call timestamps are shown in Indian Standard Time.
- After demo orders were reset, all **83 call records** remained in call history.
- The Test Orders page showed all six original synthetic orders. Reset restored the original statuses, including ORD-103 to Processing.
- The selected optional feature, **Option A — Manager Dashboard**, displayed these results in the live demo workspace on 29 December 2026:

| Dashboard metric | Observed result |
|---|---:|
| Calls handled | 83 |
| Resolved calls | 30 |
| Resolution share | 36.1% |
| Calls needing follow-up | 53 |
| Distinct support reasons | 10 |

Top contact reasons shown were Other (37), Shipping Policy (17), Return Request (8), Cancel Order (8), and Damaged Item (5). These are counts from synthetic demonstration and test calls, not actual customer or business performance.

## 4. Error handling previously tested

- Microphone permission-blocked error displayed on screen.
- Missing voice-provider configuration error displayed on screen.
- The health endpoint did not disclose the API key.

## 5. Remaining checks and limitations

1. Test background-noise tolerance in a controlled environment without suppressing normal customer speech.
2. Repeat the silence test with speaker echo isolated and verify exactly one check-in before the closing message.
3. Independently measure customer-finish-to-first-audio latency in Chrome against the assignment target.
4. Test an invalid order ID and incorrect phone digits through the live browser interface. The automated backend tests remain separate from this live check.
5. Audit the actual saved values of every required structured call-record field, including voice settings and response timestamps.
6. Deploy the frontend, backend and persistent database; verify the public WebSocket voice path and test in Chrome while logged out.
7. Check remaining free-tier AI quota and preserve capacity for evaluator testing and the interview.
8. The application has not been load-tested for 50 simultaneous calls.

Operating limitations:

- Human handoff is simulated; the application does not connect an actual support representative.
- Customer photo upload for damaged-item claims is not implemented. Aria requests photos and records the handoff, but does not collect or upload the images.
- The application uses synthetic Aura Skincare data only.
- Free-tier AI and hosting resources have usage and availability limits.
- Public deployment has not yet been completed or verified.

I distinguish observed live behaviour, automated test results and remaining checks rather than presenting unverified behaviour as complete.

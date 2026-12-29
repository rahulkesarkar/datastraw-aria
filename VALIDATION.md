# Validation Status — Aria, Aura Skincare

Last updated: 29 December 2026

## 1. Automated and local environment checks

- Backend automated tests: **38 passed** on the updated navigation branch (`pytest tests -q`, 0.33 seconds).
- Frontend TypeScript check and production build: **passed before the latest Reset/Refresh frontend correction**; Vite 8.4.6 transformed 2,244 modules. The latest frontend commit still needs a fresh build/deployment check.
- AudioWorklet JavaScript syntax check: **passed** with no syntax error.
- Local backend health endpoint: **HTTP 200**; service reported status ok, voice provider configured, and model gemini-4-live.
- Local frontend development server: **HTTP 200**.
- The application was opened and tested in Chrome with microphone access.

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
- The Manager Panel showed the 0.7x–1.3x speaking-speed range with 1.0x default. Audible speed changes were tested earlier.
- Manager voice-related tests included tone changes, voice previews (Aoede and Kore), language controls (Auto-detect, English, Hindi and Hinglish), Short and Detailed replies, custom instructions and settings persistence after refresh. The candidate subsequently confirmed that active-call speed/tone changes work in the deployed workspace. A public check found that Reset left modified settings unchanged; the latest frontend commit serializes pending settings saves and waits for them to finish before requesting the defaults. This correction awaits a successful Render redeployment and retest.
- Background-noise tolerance has not been independently verified.
- The response-start timing shown in the interface is a diagnostic value. I have not independently measured customer-finish-to-first-audio latency against the assignment's under-2-second target.

## 3. Call history, records and Option A dashboard

- Local call history remained visible after a browser refresh.
- The individual call-detail view opened from the history list. It displays structured fields for call ID, customer intent, order ID, verification, resolution, language, sentiment, human handoff, voice settings and call summary, along with tools used and the full transcript.
- I inspected the saved public shipping-policy call record. It showed Shipping Policy, RESOLVED, English, NEUTRAL, no handoff, voice settings of 1.0x/Friendly/Aoede/Short, a correct summary, the full transcript and response timing. Tools used was None, which is expected for a policy-only question that did not need an order tool.
- The displayed transcript includes per-response timestamps and response-start timings. A complete field-by-field audit across different call scenarios remains outstanding.
- Call timestamps are shown in Indian Standard Time.
- In the local test workspace, call history remained available after resetting demo orders; all 83 local records were retained.
- The Test Orders page showed all six original synthetic orders. Reset restored the original statuses, including ORD-103 to Processing.
- The selected optional feature, **Option A — Manager Dashboard**, displayed these results in the local test workspace on 29 December 2026:

| Dashboard metric | Observed result |
|---|---:|
| Calls handled | 83 |
| Resolved calls | 30 |
| Resolution share | 36.1% |
| Calls needing follow-up | 53 |
| Distinct support reasons | 10 |

Top contact reasons in that local snapshot were Other (37), Shipping Policy (17), Return Request (8), Cancel Order (8), and Damaged Item (5). These are counts from synthetic demonstration and test calls, not actual customer or business performance. The public deployment uses its own Neon database; its first public test session showed two call records after refresh.

## 4. Public deployment checks

- Public frontend: https://aria-aura-skincare-web.onrender.com
- Public backend health endpoint: https://aria-aura-skincare-api.onrender.com/api/health
- Public backend health check returned HTTP 200 and reported the voice provider as configured.
- I opened the public frontend in Chrome Incognito without signing in.
- I started a public voice call, asked about shipping charges, heard the correct spoken response, and saw the live transcript.
- I made a second public call and then opened Call History. Both public calls appeared after refreshing the page.
- I opened the public shipping-policy record and checked its structured call details, voice settings and transcript.
- I tested public order retrieval in a separate voice call. The abbreviated ID `103` was not found; after supplying the full ID `ORD103` and registered phone suffix `1177`, Aria verified the customer and returned the Green Tea Face Wash + Toner order as Processing, with a total of ₹850.
- I inspected the saved public order-lookup call record: `customer_verified` was `true`, `order_id` was `ORD103`, and `tools_used` included `get_order_details`.
- The public transcript showed 9 messages. The interface reported 0.60s average response start and 0.53s for the latest response; these are UI diagnostics, not an independent end-to-end latency benchmark.
- The public app is deployed on Render with a persistent Neon PostgreSQL database. The candidate confirmed that the updated Voice Agent deployment is Live and works. The candidate also confirmed that interruption, silence handling, active-call speed/tone changes, order lookup, cancellation and human handoff work, and that the handoff is recorded.
- The candidate reported that manager Reset did not restore defaults. The latest frontend commit corrects the settings-save/reset ordering; the refreshed Call History control now fetches `/api/calls` and displays a result message. Both UI corrections await verification after the next successful Render deployment.
- Render Free services can spin down after inactivity, so a cold start may delay the first request. Public access has been verified, but uninterrupted always-warm availability is not guaranteed on the free plan.

## 5. Error handling previously tested

- Microphone permission-blocked error displayed on screen.
- Missing voice-provider configuration error displayed on screen.
- The health endpoint did not disclose the API key.

## 6. Remaining checks and limitations

1. Test background-noise tolerance in a controlled environment without suppressing normal customer speech.
3. Independently measure customer-finish-to-first-audio latency in Chrome against the assignment target.
4. Test an incorrect registered phone suffix through the live browser interface. The abbreviated ID `103` was rejected and the full ID `ORD103` was accepted; an incorrect phone suffix has not yet been tested. Automated backend tests do not replace this live check.
5. Audit the actual saved values of every required structured call-record field across multiple call scenarios.
6. Check remaining free-tier AI quota and preserve capacity for evaluator testing and the interview.
7. After the latest frontend commit is Live on Render, verify that Reset restores all defaults and that the Call History Refresh button reloads records and displays its status.

Operating limitations:

- Human handoff is simulated; the application does not connect an actual support representative.
- Customer photo upload for damaged-item claims is not implemented. Aria requests photos and records the handoff, but does not collect or upload the images.
- The application uses synthetic Aura Skincare data only.
- Free-tier AI and hosting resources have usage and availability limits.
- Render Free can spin down after inactivity; a cold-start delay may occur.

I distinguish observed live behaviour, automated test results and remaining checks rather than presenting unverified behaviour as complete.


## 7. Voice-first workspace navigation — validation status

The updated workspace navigation is implemented on branch `separate-customer-manager-pages` and is deployed to the public Render service:

- Voice Agent: `/` — default opening page for the customer call experience.
- Overview: `/overview` — Option A support-operations metrics.
- Manager Dashboard: `/manager` — speaking speed, tone, voice previews, language, reply length, custom instructions and reset.
- Call History: `/history` — saved calls and detailed records.
- Test Orders: `/orders` — the six synthetic sample orders and reset action.

**Confirmed by the candidate on the live deployment:**
- Render deployment status is Live and the Voice Agent works.
- Interruption, silence handling, and speaking-speed/tone changes during an active call work.
- Order lookup, cancellation and human handoff work.
- Human handoff details are recorded.
- Manager settings remain saved after refresh.

**Latest frontend corrections committed after that live check:**
- Reset now clears a pending debounce save, waits for any settings write already in progress, and only then requests the server defaults. This prevents an older settings write from overwriting the reset.
- The redundant refresh icon beside the AM avatar has been removed.
- The written Refresh button on Call History now fetches the call records directly, shows a loading state, and reports how many records were loaded.
- These corrections need a successful new Render deployment and a browser retest. The latest source change has not yet been build-verified in this environment.

**Previously verified automated checks:** the backend test suite passed (38 tests), and the prior frontend TypeScript check and production build passed (Vite 8.4.6; 2,244 modules). Those results predate the latest frontend corrections.

Separate mobile-layout testing and exhaustive direct-route testing are not assignment requirements. Remaining limitations and checks are listed above.

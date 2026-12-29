# Validation Status — Aria, Aura Skincare

Last updated: 29 December 2026

## 1. Automated and local environment checks

- Backend automated tests: **38 passed** on the updated navigation branch (`pytest tests -q`, 0.33 seconds).
- Frontend TypeScript check and production build: **passed** after the latest manager-layout update; Vite 8.4.6 transformed 2,244 modules.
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
- Manager voice-related tests completed earlier included tone changes, voice previews (Aoede and Kore), language controls (Auto-detect, English, Hindi and Hinglish), Short and Detailed replies, custom instructions, settings persistence after refresh, reset to defaults, and next-call application behaviour for settings that cannot change mid-call.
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
- The public app is deployed on Render with a persistent Neon PostgreSQL database. The public frontend, backend and database path have therefore passed a basic real-call and persistence check.
- Render Free services can spin down after inactivity, so a cold start may delay the first request. Public access has been verified, but uninterrupted always-warm availability is not guaranteed on the free plan.

## 5. Error handling previously tested

- Microphone permission-blocked error displayed on screen.
- Missing voice-provider configuration error displayed on screen.
- The health endpoint did not disclose the API key.

## 6. Remaining checks and limitations

1. Test background-noise tolerance in a controlled environment without suppressing normal customer speech.
2. Repeat the silence test with speaker echo isolated and verify exactly one check-in before the closing message.
3. Independently measure customer-finish-to-first-audio latency in Chrome against the assignment target.
4. Test an incorrect registered phone suffix through the live browser interface. The abbreviated ID `103` was rejected and the full ID `ORD103` was accepted; an incorrect phone suffix has not yet been tested. Automated backend tests do not replace this live check.
5. Audit the actual saved values of every required structured call-record field across multiple call scenarios.
6. Check remaining free-tier AI quota and preserve capacity for evaluator testing and the interview.

Operating limitations:

- Human handoff is simulated; the application does not connect an actual support representative.
- Customer photo upload for damaged-item claims is not implemented. Aria requests photos and records the handoff, but does not collect or upload the images.
- The application uses synthetic Aura Skincare data only.
- Free-tier AI and hosting resources have usage and availability limits.
- Render Free can spin down after inactivity; a cold-start delay may occur.

I distinguish observed live behaviour, automated test results and remaining checks rather than presenting unverified behaviour as complete.


## 7. Voice-first workspace navigation — validation status

The updated workspace navigation is implemented on branch `separate-customer-manager-pages`:

- Voice Agent: `/` and the default opening page. It contains the customer call experience: Start Call, End Call, call status, live transcript, response timings, tool activity and handoff information. It does not display manager configuration or sample-order controls.
- Overview: `/overview`. It contains the Option A support-operations metrics: calls handled, resolution share, top contact reasons and follow-up cases.
- Manager Dashboard: `/manager`. It contains all manager voice configuration controls, including speed, tone, voice previews, language, reply length, custom instructions and reset.
- Call History: `/history`. It contains saved calls and their detailed records.
- Test Orders: `/orders`. It contains the six synthetic sample orders and the reset action required for evaluator testing.

**Verified on the updated branch:**
- Frontend TypeScript check and production build passed (Vite 8.4.6; 2,244 modules transformed).
- Backend test suite passed: 38 tests.
- Local backend and frontend health endpoints returned HTTP 200.
- I confirmed in Chrome that `/` opened on the Voice Agent page with Start Call visible; no manager configuration or sample-order controls were shown.
- I visually checked the Manager Dashboard layout and Language selector spacing.

**Assignment requirements still awaiting final verification on the updated branch:**
- Start and complete a real voice conversation from the Voice Agent page in Chrome.
- Verify that speaking speed and tone changes made by the manager take effect during an active call, starting with Aria's next reply. The assignment permits other controls to be labelled "Applies from next call" when the provider cannot change them live.
- Verify the required manager-setting persistence and reset behaviour, and call-history persistence after refresh, on the updated workspace.
- Verify that the public app link serves this updated version in Chrome without setup.

These are the remaining assignment-level checks for this navigation change. Separate mobile-layout testing and exhaustive direct-route testing are not specified in the assignment and are not release gates. The updated branch is not yet merged or deployed. Do not treat the remaining assignment checks as passed.

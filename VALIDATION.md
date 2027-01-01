# Validation Status — Eva, Soft Skincare

Last updated: 1 January 2027

## 1. Automated and local environment checks

- Final automated checks on the merged application source: **38 backend tests passed** (`python -m pytest tests -q`, 0.65 seconds), including the revised 17-record follow-up regression test.
- Python compilation passed: `python -m compileall -q backend/app backend/tests`.
- Frontend dependency installation passed (`npm ci`). TypeScript check and production build passed (`npm run build`); Vite 8.4.6 transformed 2,244 modules and built successfully in 311 ms.
- The checks ran on GitHub Actions in run [53111310315](https://github.com/rahulkesarkar/eva-soft-skincare/actions/runs/53111310315). I removed the one-off workflow after the run; no permanent workflow was added.
- AudioWorklet JavaScript syntax check: **passed** with no syntax error.
- Local backend health endpoint: **HTTP 200**; service reported status ok, voice provider configured, and model gemini-4-live.
- Local frontend development server: **HTTP 200**.
- The application was opened and tested in Chrome with microphone access.

## 2. Live browser checks completed

### Voice conversations and policies

- Eva greeted the customer and handled multiple spoken turns in Chrome.
- Shipping policy: free shipping at ₹499 and above; ₹50 below ₹499.
- Delivery timeframe: 3–5 business days.
- Returns: Eva stated the 7-day window and the unopened, unused and original-packaging conditions; it explicitly confirmed that an opened product cannot be returned.
- Damaged product: Eva stated the 48-hour reporting deadline, requested photos, and recorded a simulated human handoff. The handoff panel showed the reason and summary. One response repeated the human-connection message.
- Medical/product-suitability question: Eva declined to provide medical or suitability advice and recorded a human handoff.
- COD: Eva rejected a ₹2,799 order for COD and accepted a ₹2,000 order with UPI at the door.
- The live transcript displayed customer and Eva messages with response-start timing information.

### Order verification and cancellation guardrails

- Eva asked for both the order ID and the last four registered phone digits.
- When the order ID was supplied without the phone digits, Eva withheld order details and asked for the missing verification value.
- I tested an incorrect registered phone suffix through the public voice interface. Eva rejected the verification and stated that the digits did not match.
- ORD-103 was verified using 1177; Eva reported the order as Processing.
- Eva repeated the exact order and product, requested explicit confirmation, and cancelled only after the customer confirmed.
- A later verified lookup reported ORD-103 as Cancelled.
- ORD-101 (Out for Delivery) and ORD-105 (Shipped) were not cancelled. Eva explained that delivery could be refused at the door.

### Interruption, silence and voice controls

- During a live response, Eva stopped speaking when the customer interrupted and listened for the follow-up. The transcript captured only part of the interruption phrase, so speech recognition during barge-in was not fully accurate.
- I confirmed that a silence test produced a check-in, polite closing and automatic call termination. The transcript in one earlier test showed extra prompts and a customer entry matching Eva's greeting, consistent with possible speaker-to-microphone echo. A clean isolated test of exactly one check-in, without echo, remains outstanding.
- The Manager Panel showed the 0.7x–1.3x speaking-speed range with 1.0x default. Audible speed changes were tested earlier.
- Manager voice-related tests included tone changes, voice previews (Aoede and Kore), language controls (Auto-detect, English, Hindi and Hinglish), Short and Detailed replies, custom instructions and settings persistence after refresh. I confirmed that active-call speed/tone changes work in the deployed workspace. I also confirmed that Reset restores defaults and the Call History Refresh button reloads records successfully.
- I confirmed that light background noise does not unnecessarily interrupt the live conversation.
- I also confirmed that customer-finish-to-first-audio response timing meets the assignment target in my live test. The UI's response-start figures remain diagnostics and are not presented as the independent measurement.

## 3. Call history, records and Option A dashboard

- Local call history remained visible after a browser refresh.
- The individual call-detail view opened from the history list. It displays structured fields for call ID, customer intent, order ID, verification, resolution, language, sentiment, human handoff, voice settings and call summary, along with tools used and the full transcript.
- I inspected the saved public shipping-policy call record. It showed Shipping Policy, RESOLVED, English, NEUTRAL, no handoff, voice settings of 1.0x/Friendly/Aoede/Short, a correct summary, the full transcript and response timing. Tools used was None, which is expected for a policy-only question that did not need an order tool.
- The displayed transcript includes per-response timestamps and response-start timings.
- I audited all 17 records returned in the public dashboard's `calls_needing_follow_up` array. Every record contained all required top-level fields: `call_id`, `customer_intent`, `order_id`, `customer_verified`, `resolution_status`, `tools_used`, `handed_off_to_human`, `language`, `customer_sentiment`, `voice_settings`, `call_summary`, timestamps, transcript, response times and handoff details. All 17 voice-settings objects contained speed, tone, voice, language, reply length and custom instructions.
- Cross-field checks found no mismatch between the human-handoff flag, `transfer_to_human` tool and handoff details; no verified record lacked an order ID; and transcript response timings matched the stored `response_times` arrays.
- One very short call (`CALL-D296AFC805`) had an empty transcript, consistent with the call ending before a spoken turn was stored. Separately, I completed the audit of all six resolved-call records; this closes the earlier gap because the dashboard's `calls_needing_follow_up` payload contains only the 17 follow-up records.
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

- Public frontend: https://eva-soft-skincare-web.onrender.com
- Public backend health endpoint: https://eva-soft-skincare-api.onrender.com/api/health
- **Rebrand deployment is pending:** These are the new target hostnames configured in `render.yaml`. I have not renamed the existing Render services or verified the new URLs yet. The live checks listed in this section were performed on the original deployment before the name change; repeat the public smoke test after renaming and redeploying both services.
- Public backend health check returned HTTP 200 and reported the voice provider as configured.
- I opened the public frontend in Chrome Incognito without signing in.
- I started a public voice call, asked about shipping charges, heard the correct spoken response, and saw the live transcript.
- I made a second public call and then opened Call History. Both public calls appeared after refreshing the page.
- I opened the public shipping-policy record and checked its structured call details, voice settings and transcript.
- I tested public order retrieval in a separate voice call. The abbreviated ID `103` was not found; after supplying the full ID `ORD103` and registered phone suffix `1177`, Eva verified the customer and returned the Green Tea Face Wash + Toner order as Processing, with a total of ₹850.
- I inspected the saved public order-lookup call record: `customer_verified` was `true`, `order_id` was `ORD103`, and `tools_used` included `get_order_details`.
- I tested an incorrect registered phone suffix through the public voice interface; Eva responded that the digits did not match.
- The public transcript showed 9 messages. The interface reported 0.60s average response start and 0.53s for the latest response; these are UI diagnostics. Separately, I confirmed in a live test that the assignment's response-time target is met.
- The public app is deployed on Render with a persistent Neon PostgreSQL database. I confirmed that the updated Voice Agent deployment is Live and works. I also confirmed that interruption, silence handling, active-call speed/tone changes, order lookup, cancellation and human handoff work, and that the handoff is recorded.
- I confirmed that Reset restores the defaults and that Call History Refresh reloads call records and displays its result message.
- Render Free services can spin down after inactivity, so a cold start may delay the first request. Public access has been verified, but uninterrupted always-warm availability is not guaranteed on the free plan.
- I confirmed that my LinkedIn profile opens for a viewer who is not signed in.

## 5. Error handling previously tested

- Microphone permission-blocked error displayed on screen.
- Missing voice-provider configuration error displayed on screen.
- The health endpoint did not disclose the API key.

## 6. Remaining refinement and limitations

The incorrect registered-phone-suffix test, the audit of all six resolved-call records and the Gemini AI Studio usage review are complete. The normal silence test also produced a check-in, polite closing and automatic call termination. One refinement remains: repeat the silence test with microphone/speaker echo isolated to confirm the exact one-check-in sequence without possible acoustic feedback.

### Gemini AI Studio usage review

I checked the Free-tier Rate Limits dashboard for the Default Gemini Project with the 28-day time range selected. It displayed these peak-usage comparisons:

| Model | Peak RPM | Peak TPM | Peak RPD |
|---|---:|---:|---:|
| Gemini 4 Live | 3 / Unlimited | 5.34K / 65K | 68 / Unlimited |
| Gemini Helium | 0 / 5 | 0 / 250K | 0 / 20 |

These figures are peak usage over the selected 28-day period, not remaining quota. The displayed Gemini 4 Live token-per-minute peak was about 8.2% of its 65K TPM limit. No RPM or RPD cap was displayed for Gemini 4 Live in this dashboard view.

Operating limitations:

- Human handoff is simulated; the application does not connect an actual support representative.
- Customer photo upload for damaged-item claims is not implemented. Eva requests photos and records the handoff, but does not collect or upload the images.
- The application uses synthetic Soft Skincare data only.
- Free-tier AI and hosting resources have usage and availability limits.
- The Rate Limits dashboard was checked directly for the selected project and 28-day range. The figures above are historical peak-usage comparisons; they do not report remaining quota.
- Render Free can spin down after inactivity; a cold-start delay may occur.

I distinguish observed live behaviour, automated test results and remaining checks rather than presenting unverified behaviour as complete.


## 7. Voice-first workspace navigation — validation status

The updated workspace navigation is implemented on branch `separate-customer-manager-pages` and is deployed to the public Render service:

- Voice Agent: `/` — default opening page for the customer call experience.
- Overview: `/overview` — Option A support-operations metrics.
- Manager Dashboard: `/manager` — speaking speed, tone, voice previews, language, reply length, custom instructions and reset.
- Call History: `/history` — saved calls and detailed records.
- Test Orders: `/orders` — the six synthetic sample orders and reset action.

**Live deployment checks I confirmed:**
- Render deployment status is Live and the Voice Agent works.
- Interruption, silence handling, and speaking-speed/tone changes during an active call work.
- Order lookup, cancellation and human handoff work.
- Human handoff details are recorded.
- Manager settings remain saved after refresh.

**UI corrections confirmed in the deployed version:**
- Reset restores the default voice settings.
- The redundant refresh icon beside the AM avatar has been removed.
- The written Refresh button on Call History reloads call records and reports the result.

**Overview follow-up list — deployed and verified:**
- The dashboard API no longer caps follow-up records at ten.
- The frontend no longer limits the rendered list to three rows.
- The public dashboard response returned `needs_follow_up_count: 17` and 17 entries in `calls_needing_follow_up`.
- I confirmed that all 17 records are visible and accessible in the scrollable Overview panel; each row opens its saved call details.

**Final automated verification:** The merged source passed the final GitHub Actions run: 38 backend tests passed (0.65 seconds), Python compilation passed, `npm ci` passed, and `npm run build` passed with Vite 8.4.6 (2,244 modules). The 17-record dashboard regression test is included in the 38 passing tests. The one-off workflow was removed after the run.

Separate mobile-layout testing and exhaustive direct-route testing are not assignment requirements. Remaining limitations and checks are listed above.

# Validation Status — Aria, Aura Skincare

Last updated: 29 December 2026

## 1. Automated checks I completed

- Backend automated tests: **38 passed**.
- Python compilation: passed using `python3 -m compileall -q backend/app backend/tests`.
- Frontend TypeScript check: passed.
- Frontend production build: passed using `npm run build`.
- AudioWorklet JavaScript syntax check: passed using `node --check frontend/public/pcm-capture.worklet.js`.

## 2. Functional behaviour I tested

### Voice conversations
- Realtime browser-based voice conversations with Gemini Live.
- Automatic greeting and multiple turns within the same call.
- English, Hindi and Hinglish responses.
- Microphone capture and streamed audio playback.

### Order tools and business rules
- Order lookup using the order ID and registered phone number's last four digits.
- Verified order details before disclosure.
- Cancellation of an eligible Processing order after customer confirmation.
- Refusal to cancel an order in Shipped status.
- Updated cancellation status visible in a subsequent order lookup.
- Human handoff for damaged products, unsupported policy questions and customer requests for a person.

### Manager controls
- Audible speaking-speed change from 1.0x to 1.3x.
- Friendly-to-Formal tone change during an active call.
- Preview testing of the Aoede and Kore voices.
- Short and Detailed response behaviour.
- Custom instructions and brand-policy priority.

### Call records and dashboard
- Saved call transcripts and call history after browser refresh.
- Call timestamps displayed in Indian Standard Time.
- Recorded tool activity and human handoff information.
- Manager Dashboard aggregate metrics calculated from saved records.
- Demo-order reset to the original sample orders.

### Error handling
- Microphone permission-blocked error displayed on screen.
- Missing voice-provider configuration error displayed on screen.

## 3. Manager Dashboard test results

During my test using 60 saved call records, I verified the following aggregate results:

| Metric | Result |
|---|---:|
| Calls handled | 60 |
| Resolved calls | 24 |
| Resolution share | 40% |
| Calls needing follow-up | 36 |
| Distinct support reasons | 8 |

These figures represent my synthetic test dataset and are not actual business performance results.

## 4. Checks I still need to complete

1. Test interruption handling and verify that Aria stops speaking when interrupted with the updated LOW speech-start sensitivity.
2. Test light background noise to verify LOW speech-start sensitivity reduces false triggers without causing missed customer speech.
3. Verify that silence triggers exactly one check-in followed by polite call termination.
4. Measure customer-finish-to-Aria-audio-start latency in Chrome. The assignment targets under 2 seconds, with under 1.5 seconds considered strong.
5. Verify all three tones, the complete 0.7x–1.3x speed range, and all language-control modes.
6. Verify that manager settings persist after refresh and that Reset Settings restores defaults.
7. Verify that controls which cannot change during an active call display "Applies from next call".
8. Test wrong and missing order IDs and incorrect registered phone digits through the live interface.
9. Verify COD eligibility at the ₹2,500 threshold, return eligibility, delivery information and damaged-item photo requirements.
10. Verify every structured record field in saved call details, including the displayed speed, tone, voice and reply length.
11. Deploy the frontend, backend and persistent database.
12. Test the public application in Chrome without being logged in.
13. Check remaining free-tier AI quota and preserve capacity for evaluator testing and the interview.

## 5. Operating limitations

- I keep the Gemini API key on the backend. It must not be exposed in frontend code or committed to GitHub.
- I use only the synthetic Aura Skincare sample data.
- Human handoff is simulated. The application does not connect an actual human support representative.
- Customer photo upload for damaged-item claims is not implemented.
- Free-tier AI and hosting resources have usage and availability limitations.
- I have not load-tested the application for 50 simultaneous calls.
- Public deployment has not yet been verified.

I will describe the application as submission-ready only after I complete the outstanding checks and verify the public deployment.
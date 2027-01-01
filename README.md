# Eva — Soft Skincare AI Voice Agent

I built Eva as a browser-based, real-time AI voice customer-support agent for the Soft Skincare brand.

Eva acts as a customer-support assistant for the mock skincare brand Soft Skincare. The application opens directly to the Voice Agent, where customers can start a conversation and see the live transcript. A shared left navigation provides the manager Overview, Voice Agent, Manager Dashboard, Call History and Test Orders.

**Project status:** I deployed the voice-first workspace to Render and confirmed that the public Voice Agent works. I verified interruption, silence handling, light-background-noise behaviour, customer-finish-to-first-audio response timing, active-call speed/tone changes, order lookup, cancellation, recorded human handoff, manager Reset and Call History Refresh. I also tested an incorrect registered phone suffix; Eva rejected it and stated that the digits did not match. I completed the audit of the six resolved-call records, in addition to the separate audit of all 17 follow-up records returned by the Overview API. The Gemini AI Studio Free-tier 28-day dashboard showed Gemini 4 Live peak usage of 3 RPM (Unlimited), 5.34K TPM (65K limit) and 68 RPD (Unlimited); Gemini Helium usage was zero. These are peak-usage figures, not remaining quota. Final automated checks ran against the merged application source: 38 backend tests passed (including the 17-record regression test), Python compilation passed, and the frontend TypeScript check plus Vite production build passed (2,244 modules). The one-off Actions workflow was removed after the run. The clean, echo-isolated silence check remains a refinement. Remaining implementation limitations are documented in [VALIDATION.md](VALIDATION.md).

---

## 1. Project overview

I designed Eva for two types of users:

- **Voice Agent (`/`):** The default landing page. It contains the Start Call and End Call actions, call status, live transcript, response timings, errors and handoff information. It does not display manager configuration controls.
- **Overview (`/overview`):** The Option A support-operations overview, showing calls handled, resolution share, top contact reasons and cases needing follow-up.
- **Manager Dashboard (`/manager`):** All voice configuration controls: speaking speed, tone, voice and previews, language, reply length, custom instructions and reset.
- **Call History (`/history`):** Persistent call records and full conversation details.
- **Test Orders (`/orders`):** The six assignment sample orders and the Reset demo data action.

All five sections use the same left navigation and shared backend. Customers can start with the Voice Agent without logging in; manager authentication is not included because it was not requested in the assessment. The application uses the browser microphone and speakers and does not require telephony integration. For order verification, Eva asks for the order ID and the last four digits of the registered phone number.

## 2. Features I implemented

### 2.1 Real-time voice conversations

I integrated Google's Gemini Live API through my FastAPI backend to support browser-based voice conversations.

I implemented:

- Browser microphone audio capture and streaming.
- Automatic greeting and multiple conversation turns.
- English, Hindi and Hinglish conversation support.
- Live conversation transcript and call status.
- Voice responses through the browser speakers.
- Realtime communication between the browser, backend and Gemini Live.

I tested live speech interruption in Chrome: Eva stopped speaking when I spoke over it and then listened to my follow-up. I also confirmed that a silence test produced a check-in, a polite closing and automatic call termination. I confirmed that light background noise does not interrupt the conversation unnecessarily and that customer-finish-to-first-audio response timing meets the target in my live test. The displayed response-start timings are UI diagnostics; the live timing check is a separate observed browser test.

### 2.2 Manager controls

I placed the manager control panel in the Manager Dashboard section at `/manager`, with the following configuration options:

| Control | Configuration |
|---|---|
| Speaking speed | 0.7x–1.3x |
| Conversation tones | Friendly, Formal and Empathetic |
| Voice selection | Aoede and Kore |
| Language | Auto-detect, English, Hindi and Hinglish |
| Reply length | Short and Detailed |
| Custom instructions | Manager-defined instructions |

I tested the speaking-speed control and its audible effect, the 0.7x–1.3x range with 1.0x default, tone changes, Aoede and Kore voice previews, language selection, Short and Detailed replies, and custom instructions. Manager settings persist after refresh, and I confirmed that Reset restores the defaults. I also confirmed that the Call History Refresh button reloads records and displays feedback. Voice changes that cannot apply during an active session are identified as taking effect from the next call.

I implemented policy priority so that custom manager instructions cannot override the brand's core business rules. While a customer call is active on the customer page, that page checks the persisted manager settings and forwards eligible changes to the active voice session. Speed and prompt settings apply from the next reply; voice selection is labelled as applying from the next call.

### 2.3 Order management and backend tools

I implemented three backend tools:

| Tool | Purpose |
|---|---|
| `get_order_details` | Retrieves order details after identity verification. |
| `cancel_order` | Cancels an eligible Processing order after explicit customer confirmation. |
| `transfer_to_human` | Records a simulated human handoff when human support is required. |

**Order verification:** I implemented verification using the order ID and the last four digits of the customer's registered phone number. Eva must verify the customer before disclosing order information.

**Cancellation:** I implemented cancellation restrictions in the backend rather than relying only on the AI prompt. The order must be in Processing status, and the customer must explicitly confirm the cancellation.

I tested:
- Successful cancellation of an eligible Processing order after explicit customer confirmation.
- Updated cancellation status visible in a subsequent order lookup.
- Refusal to cancel orders in both Shipped and Out for Delivery statuses, including the permitted option to refuse delivery at the door.
- Verification using an order ID and the registered phone number's last four digits; an incomplete verification request did not reveal order details.
- COD rejection above the ₹2,500 limit (₹2,799) and acceptance of a ₹2,000 order with UPI at delivery.
- Shipping charges, the 3–5 business-day delivery window, and the unopened/unused/original-packaging return restriction.

**Human handoff:** I tested handoff scenarios involving damaged products, unsupported policy questions and customers requesting a human representative.

Handoff is simulated. The application does not connect to an actual human support representative.

### 2.4 Brand knowledge and policy guardrails

I configured Eva around the mock Soft Skincare policies provided in the assignment.

| Policy | Business rule |
|---|---|
| Free shipping | Free for orders of ₹499 or more. |
| Shipping charge | ₹50 for orders below ₹499. |
| Delivery | 3–5 business days. |
| Returns | Within 7 days, provided the product is unopened, unused and in original packaging. |
| Damaged or defective products | Report within 48 hours with photos for replacement. |
| Cancellation | Only orders in Processing status can be cancelled. |
| Shipped orders | Cannot be cancelled; customers may refuse delivery at the door. |
| Cash on Delivery | Available up to ₹2,500, payable by cash or UPI at delivery. |
| Discounts | Only applicable when added by the manager through custom instructions. |
| Medical questions | Eva does not provide medical advice and should recommend consulting a doctor. |

I implemented policy-aware responses and restrictions against making unsupported claims. I live-tested the COD upper limit, one eligible COD payment method, the delivery timeframe and the opened-product return restriction. For damaged items, Eva stated the 48-hour reporting requirement, requested photos and recorded a human handoff. Actual customer photo upload is not implemented.

### 2.5 Call records and history

I implemented persistent call records and a call-history interface.

The application supports saved conversations, transcripts, timestamps, tool activity and handoff information.

The call-detail view displays the structured record fields below. I inspected the live dashboard API's 17 follow-up records field by field. All 17 contain every required top-level field, and every record includes all six manager voice-setting fields:

- `call_id`
- `customer_intent`
- `order_id`
- `customer_verified`
- `resolution_status`
- `tools_used`
- `handed_off_to_human`
- `language`
- `customer_sentiment`
- `voice_settings` — speed, tone and reply length
- `call_summary`

I verified that call history remained available after browser refresh and still contained 83 records after resetting demo orders. In the public dashboard snapshot, all 17 follow-up records had their required fields. Handoff flags matched the recorded transfer tool and handoff details; verified records had an order ID; transcript response timings matched the stored response-times array; and all follow-up statuses were HANDED_OFF or UNRESOLVED. One very short call record (`CALL-D296AFC805`) had an empty transcript, consistent with a call ending before a spoken turn was recorded. The dashboard response used for the 17-record follow-up audit does not include resolved calls. I separately completed the audit of all six resolved-call records, closing that previously outstanding check. Timestamps are displayed in Indian Standard Time.

### 2.6 Error handling and testing interface

I implemented visible microphone and voice-provider configuration errors.

I also included demo-order reset functionality to restore the original sample order data during testing.

I tested microphone permission-blocked errors and missing voice-provider configuration errors.

---

## 3. Optional feature — Option A: Manager Dashboard

I selected **Option A — Manager Dashboard** from the assignment's optional features.

I built the dashboard to help support managers understand call volume, resolution share, common customer reasons and cases requiring follow-up.

It converts saved call records into an operational overview so that managers can identify recurring support issues and prioritize unresolved cases.

In the local Manager Dashboard validation workspace on 29 December 2026, the synthetic demo dataset showed these figures (before public deployment; these are not production call metrics):

| Dashboard metric | Test result |
|---|---:|
| Calls handled | 83 |
| Resolved calls | 30 |
| Resolution share | 36.1% |
| Calls needing follow-up | 53 |
| Distinct support reasons | 10 |

---

## 4. Sample order data

I use the six synthetic Soft Skincare orders provided in the assignment.

| Order ID | Customer | Phone last four digits | Product | Amount | Status |
|---|---|---:|---|---:|---|
| ORD-101 | Priya Sharma | 4321 | Vitamin C Serum 30ml | ₹699 | Out for Delivery |
| ORD-102 | Rahul Verma | 8890 | Hydrating Sunscreen SPF50 | ₹499 | Delivered |
| ORD-103 | Ananya Patel | 1177 | Green Tea Face Wash + Toner | ₹850 | Processing |
| ORD-104 | Karan Mehta | 5602 | Night Repair Cream | ₹1,250 | Delivered |
| ORD-105 | Sneha Iyer | 7345 | Skincare Gift Box | ₹2,799 | Shipped |
| ORD-106 | Imran Khan | 2468 | Rose Toner (glass bottle) | ₹450 | Delivered |

These are fictional demonstration records, not real customer data.

---

## 5. Architecture

I designed Eva around five main components: the browser experience, FastAPI backend, Gemini Live AI, backend tools, and database.

The application opens at `/` on the Voice Agent. The shared left navigation routes to Overview (`/overview`), Manager Dashboard (`/manager`), Call History (`/history`) and Test Orders (`/orders`). The Voice Agent contains no manager configuration controls. The Manager Dashboard writes settings to the shared backend; the Voice Agent polls those persisted settings and forwards supported changes to its active voice session.

```mermaid
flowchart TB
    A["VOICE AGENT /<br/>Chrome Browser<br/>Voice Call · Transcript · Handoff"]
    G["MANAGER WORKSPACE<br/>Overview · Manager Dashboard<br/>Call History · Test Orders"]
    B["FRONTEND<br/>React + TypeScript<br/>Shared Navigation and Page Routes"]
    C["BACKEND — FASTAPI<br/>WebSocket · REST API<br/>Conversation Management · Policy Rules"]
    D["GEMINI LIVE API<br/>Realtime Voice AI<br/>English · Hindi · Hinglish"]
    E["BACKEND TOOLS<br/>Order Verification<br/>Order Cancellation<br/>Human Handoff"]
    F[("DATABASE<br/>Orders · Manager Settings<br/>Call History · Transcripts")]

    A --> B
    G --> B
    B <-->|"Voice Audio · Call Events"| C
    G <-->|"Manager Settings · Metrics · Records · Test Orders"| C
    C <-->|"Realtime Audio · AI Responses · Tool Requests"| D
    C <-->|"Execute Tools · Return Results"| E
    E <-->|"Read and Update Data"| F
    C <-->|"Save and Retrieve Records"| F

    style A fill:#eaf2ff,stroke:#4779b8,color:#18375b
    style G fill:#f4edff,stroke:#8061bd,color:#39245f
    style B fill:#eaf2ff,stroke:#4779b8,color:#18375b
    style C fill:#e5f5ef,stroke:#329477,color:#164b3c
    style D fill:#eee8ff,stroke:#8061bd,color:#39245f
    style E fill:#fff1dc,stroke:#c28a35,color:#654415
    style F fill:#f1f1f1,stroke:#777,color:#333
```

---

## 6. Technology stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Browser audio | Web Audio API, AudioWorklet |
| Backend | Python, FastAPI |
| Realtime AI | Google Gemini Live API, `google-genai` |
| API communication | REST API, WebSockets |
| Database layer | SQLAlchemy |
| Local database | SQLite |
| Deployment database support | PostgreSQL, psycopg |
| Testing | Pytest, HTTPX, TypeScript, Vite |

### Configured AI model

The backend configuration specifies `gemini-4-live` as the Gemini Live model.

---

## 7. Project structure

```text
eva-soft-skincare/
│
├── backend/
│   ├── app/
│   │   ├── services/
│   │   │   ├── call_records.py
│   │   │   ├── gemini_live.py
│   │   │   └── order_tools.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── main.py
│   │   └── policies.py
│   │
│   ├── tests/
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── .env.example
│
├── frontend/
│   ├── public/
│   │   └── pcm-capture.worklet.js
│   ├── src/
│   │   ├── hooks/
│   │   │   └── useEvaCall.ts
│   │   ├── App.tsx
│   │   ├── CustomerApp.tsx
│   │   ├── App.css
│   │   ├── main.tsx
│   │   └── types.ts
│   ├── package.json
│   └── .env.example
│
├── .env.example
├── .gitignore
├── DECISIONS.md
├── VALIDATION.md
├── README.md
└── render.yaml
```

---

## 8. Local setup

### Prerequisites

I used the following development environment:

- Python 3.14.10 for local verification.
- Node.js 22.12 or newer.
- npm.
- Google Gemini API key for voice conversations.
- Chrome or another modern browser with microphone access.

### 8.1 Set up the backend

From the project root:

```bash
cd backend

python3 -m venv .venv

source .venv/bin/activate

python -m pip install --upgrade pip

python -m pip install -r requirements-dev.txt

cp .env.example .env
```

Open `backend/.env` and configure:

```env
GEMINI_API_KEY=your_gemini_api_key
DATABASE_URL=sqlite:///./soft_skincare.db
APP_ENV=development
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

I keep the actual Gemini API key in the backend environment file. I never expose it through frontend variables or commit it to GitHub.

Start the backend from the `backend` directory:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --env-file .env
```

The backend health endpoint is:

```text
http://127.0.0.1:8000/api/health
```

### 8.2 Set up the frontend

Open a second terminal from the project root:

```bash
cd frontend

npm install

npm run dev -- --host 127.0.0.1
```

For local development, I leave `VITE_API_BASE_URL` blank because the Vite development proxy handles backend requests.

Open the application in Chrome. It starts on the Voice Agent:

```text
http://127.0.0.1:5173/
```

Use the left navigation to open:

- Overview: `http://127.0.0.1:5173/overview`
- Manager Dashboard: `http://127.0.0.1:5173/manager`
- Call History: `http://127.0.0.1:5173/history`
- Test Orders: `http://127.0.0.1:5173/orders`

Allow microphone access on the Voice Agent when prompted. No customer login is required.

---

## 9. API endpoints

The FastAPI application exposes the following routes:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend health check. |
| GET | `/api/settings` | Retrieve manager settings. |
| POST | `/api/settings/reset` | Reset manager settings. |
| GET | `/api/orders` | Retrieve demo orders. |
| POST | `/api/orders/reset` | Restore demo orders. |
| GET | `/api/calls` | Retrieve call history. |
| GET | `/api/calls/{call_id}` | Retrieve an individual call record. |
| GET | `/api/dashboard` | Retrieve dashboard metrics. |
| POST | `/api/voice-preview` | Request a voice preview. |
| WebSocket | `/ws/call` | Realtime voice conversation. |

---

## 10. Running tests

### Backend tests

From the project root:

```bash
cd backend

.venv/bin/python -m pytest tests -q
```

I recorded **38 passing backend tests**.

I also verified Python compilation:

```bash
.venv/bin/python -m compileall -q app tests
```

### Frontend checks

From the project root:

```bash
cd frontend

npm run build
```

The build command runs the TypeScript check before generating the production frontend.

I also checked the AudioWorklet JavaScript syntax:

```bash
node --check public/pcm-capture.worklet.js
```

For complete test results and outstanding functional checks, see [VALIDATION.md](VALIDATION.md).

---

## 11. Configuration and data

I use SQLite for local development. The backend also includes PostgreSQL support for a deployment environment.

I provide configuration templates at the project root and inside the backend and frontend directories.

| File | Purpose |
|---|---|
| `.env.example` | Project environment-variable reference. |
| `backend/.env.example` | Backend configuration template. |
| `frontend/.env.example` | Frontend configuration template. |
| `render.yaml` | Intended Render service configuration. |

I do not commit real API keys, local environment files, virtual environments, local databases or recovery files.

The application uses synthetic Soft Skincare sample orders rather than real customer information.

---

## 12. Deployment status

I deployed the application using the Render Blueprint in `render.yaml` and a persistent Neon PostgreSQL database in the Singapore region.

**Voice Agent:** https://eva-soft-skincare-web.onrender.com/

**Overview:** https://eva-soft-skincare-web.onrender.com/overview

**Manager Dashboard:** https://eva-soft-skincare-web.onrender.com/manager

**Call History:** https://eva-soft-skincare-web.onrender.com/history

**Test Orders:** https://eva-soft-skincare-web.onrender.com/orders

**Backend health endpoint:** https://eva-soft-skincare-api.onrender.com/api/health

**Rebrand deployment status:** I updated `render.yaml` for the intended service names `eva-soft-skincare-api` and `eva-soft-skincare-web`. The URLs above are the target hostnames, not a claim that the renamed services are already live. The existing Render services still need to be renamed and redeployed. After that, I need to verify that `VITE_API_BASE_URL` and `CORS_ORIGINS` match the new hostnames and rerun the public smoke test.

I confirmed that the voice-first workspace branch is Live on Render and that the public Voice Agent works. I also confirmed live interruption, silence handling, active-call speed/tone changes, order lookup, cancellation, recorded human handoff, manager Reset and Call History Refresh. The public dashboard response returned `needs_follow_up_count: 17` with 17 entries in `calls_needing_follow_up`, and I confirmed that all 17 are visible in the scrollable Overview panel.

The backend health endpoint returned HTTP 200 and reported that the voice provider was configured. I opened the public frontend in Chrome Incognito without signing in, started real voice calls, received the correct shipping-policy response, and confirmed that transcripts appeared. Public calls remained in Call History after refreshing the browser. I inspected a saved public shipping-policy record and checked its structured fields, transcript and voice settings. I also tested public order retrieval: the abbreviated ID `103` was not found; after supplying `ORD103` and phone suffix `1177`, Eva verified the customer and returned the Green Tea Face Wash + Toner order as Processing for ₹850. I inspected that order-lookup record and confirmed `customer_verified: true`, `order_id: ORD103`, and `get_order_details` in `tools_used`. In a separate live test, I entered an incorrect registered phone suffix; Eva responded that the digits did not match. My live test also confirmed background-noise handling and the assignment's response-time target. The interface's displayed timings remain diagnostic values, not a substitute for the separate live timing test.

The Render deployment uses a free web-service plan. Free services can spin down after inactivity, which may cause a cold-start delay. The deployment is publicly accessible, but I cannot claim uninterrupted, always-warm availability on the free plan.

The backend receives the Gemini API key and PostgreSQL connection string through Render environment variables. The Gemini key is not placed in frontend code or committed to GitHub.

I ran the final automated checks against the merged application source on GitHub Actions: 38 backend tests passed, Python compilation passed, and the frontend TypeScript/production build passed with Vite 8.4.6 (2,244 modules). [View the verification run](https://github.com/rahulkesarkar/eva-soft-skincare/actions/runs/52590374633). The temporary workflow was removed after the run; no additional CI workflow remains in the repository.

## 13. Known limitations and remaining refinement

The incorrect-phone-suffix check, the six resolved-call audit and the Gemini AI Studio usage review are complete. The clean, echo-isolated one-check-in silence sequence remains a refinement: the normal silence check-in, polite closing and automatic call termination have been confirmed, but I have not claimed a separate echo-isolated run.

For the Gemini AI Studio Free-tier dashboard, with the Default Gemini Project selected and the 28-day range applied, the displayed peak usage was:

| Model | Peak RPM | Peak TPM | Peak RPD |
|---|---:|---:|---:|
| Gemini 4 Live | 3 / Unlimited | 5.34K / 65K | 68 / Unlimited |
| Gemini Helium | 0 / 5 | 0 / 250K | 0 / 20 |

These are historical peak-usage comparisons, not a readout of remaining quota or a guarantee of future capacity.


Additional limitations:

- Human handoff is simulated rather than connected to a real representative.
- Customer photo upload for damaged-item claims is not implemented.
- The application has not been load-tested for 50 simultaneous calls.
- Free-tier AI and hosting resources have usage and availability limitations.

I maintain [VALIDATION.md](VALIDATION.md) as the detailed record of completed checks and outstanding work.

---

## 14. Engineering decisions

I documented my architectural choices, rejected alternatives, one AI-related mistake I caught and expected scaling constraints in [DECISIONS.md](DECISIONS.md).

I maintain [VALIDATION.md](VALIDATION.md) to distinguish tested behaviour from functionality that still requires verification.

These documents explain the implementation decisions and limitations behind my submission.

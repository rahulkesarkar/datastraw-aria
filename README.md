# Aria — Aura Skincare AI Voice Agent

I built Aria as a browser-based, real-time AI voice customer-support agent for the Datastraw AI + Tech Intern hiring assignment.

Aria acts as a customer-support assistant for the mock skincare brand Aura Skincare. Customers can speak naturally with Aria through their browser, ask questions about orders and company policies, and request eligible order actions. I also built a manager control panel to configure the agent and review customer calls.

**Project status:** The application runs locally and has passed its recorded automated checks. Public deployment and several final functional checks remain pending. I document the completed tests and outstanding work in [VALIDATION.md](VALIDATION.md).

---

## 1. Project overview

I designed Aria for two types of users:

- **Customers:** Speak with Aria to get help with orders, delivery, returns, cancellations and supported skincare-related questions.
- **Support managers:** Configure the voice agent, manage its instructions, review call history and monitor support activity through the Manager Dashboard.

The application uses the browser microphone and speakers. It does not require customer accounts or telephony integration. For order verification, Aria asks for the order ID and the last four digits of the registered phone number.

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

I still need to complete final validation of interruption handling, background-noise tolerance, silence handling and response latency.

### 2.2 Manager controls

I built a manager control panel with the following configuration options:

| Control | Configuration |
|---|---|
| Speaking speed | 0.7x–1.3x |
| Conversation tones | Friendly, Formal and Empathetic |
| Voice selection | Aoede and Kore |
| Language | Auto-detect, English, Hindi and Hinglish |
| Reply length | Short and Detailed |
| Custom instructions | Manager-defined instructions |

I tested a speaking-speed change from 1.0x to 1.3x, a Friendly-to-Formal tone change during an active call, Aoede and Kore voice previews, Short and Detailed replies, and custom instructions.

I also implemented policy priority so that custom manager instructions cannot override the brand's core business rules.

I still need to verify every speed setting, all three tones, language-control modes, settings persistence after refresh, Reset Settings and the complete next-call application behaviour.

### 2.3 Order management and backend tools

I implemented three backend tools:

| Tool | Purpose |
|---|---|
| `get_order_details` | Retrieves order details after identity verification. |
| `cancel_order` | Cancels an eligible Processing order after explicit customer confirmation. |
| `transfer_to_human` | Records a simulated human handoff when human support is required. |

**Order verification:** I implemented verification using the order ID and the last four digits of the customer's registered phone number. Aria must verify the customer before disclosing order information.

**Cancellation:** I implemented cancellation restrictions in the backend rather than relying only on the AI prompt. The order must be in Processing status, and the customer must explicitly confirm the cancellation.

I tested:
- Successful cancellation of an eligible Processing order.
- Customer confirmation before cancellation.
- Updated cancellation status visible in a subsequent order lookup.
- Refusal to cancel an order in Shipped status.

**Human handoff:** I tested handoff scenarios involving damaged products, unsupported policy questions and customers requesting a human representative.

Handoff is simulated. The application does not connect to an actual human support representative.

### 2.4 Brand knowledge and policy guardrails

I configured Aria around the mock Aura Skincare policies provided in the assignment.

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
| Medical questions | Aria does not provide medical advice and should recommend consulting a doctor. |

I implemented policy-aware responses and restrictions against making unsupported claims. I still need to complete the remaining policy edge-case tests, including COD limits, return eligibility, delivery information and damaged-item requirements.

Customer photo upload for damaged-item claims is not implemented.

### 2.5 Call records and history

I implemented persistent call records and a call-history interface.

The application supports saved conversations, transcripts, timestamps, tool activity and handoff information.

The call-detail view displays the structured record fields below. I still need to verify comprehensively that each field is saved correctly during real calls:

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

I tested that saved call history remains available after browser refresh and that timestamps are displayed in Indian Standard Time.

### 2.6 Error handling and testing interface

I implemented visible microphone and voice-provider configuration errors.

I also included demo-order reset functionality to restore the original sample order data during testing.

I tested microphone permission-blocked errors and missing voice-provider configuration errors.

---

## 3. Optional feature — Option A: Manager Dashboard

I selected **Option A — Manager Dashboard** from the assignment's optional features.

I built the dashboard to help support managers understand call volume, resolution share, common customer reasons and cases requiring follow-up.

It converts saved call records into an operational overview so that managers can identify recurring support issues and prioritize unresolved cases.

The following figures came from my synthetic test dataset, not actual business activity:

| Dashboard metric | Test result |
|---|---:|
| Calls handled | 60 |
| Resolved calls | 24 |
| Resolution share | 40% |
| Calls needing follow-up | 36 |
| Distinct support reasons | 8 |

---

## 4. Sample order data

I use the six synthetic Aura Skincare orders provided in the assignment.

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

I designed Aria around five main components: the browser experience, FastAPI backend, Gemini Live AI, backend tools, and database.

The customer speaks through the browser, and the frontend streams audio to the backend. The backend communicates with Gemini Live, handles AI tool requests, enforces business rules, and stores call records. The manager can also use the same interface to control the agent and review call history.

```mermaid
flowchart TB
    A["CUSTOMER & MANAGER<br/>Chrome Browser<br/>Voice Call · Settings · Dashboard"]

    B["FRONTEND<br/>React + TypeScript<br/>Microphone · Audio · Live Transcript"]

    C["BACKEND — FASTAPI<br/>WebSocket · REST API<br/>Conversation Management · Policy Rules"]

    D["GEMINI LIVE API<br/>Realtime Voice AI<br/>English · Hindi · Hinglish"]

    E["BACKEND TOOLS<br/>Order Verification<br/>Order Cancellation<br/>Human Handoff"]

    F[("DATABASE<br/>Orders · Manager Settings<br/>Call History · Transcripts")]

    A --> B
    B <-->|"Audio · Call Events · Settings"| C
    C <-->|"Realtime Audio · AI Responses · Tool Requests"| D
    C <-->|"Execute Tools · Return Results"| E
    E <-->|"Read and Update Data"| F
    C <-->|"Save and Retrieve Records"| F

    style A fill:#eaf2ff,stroke:#4779b8,color:#18375b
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
datastraw-aria/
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
│   │   │   └── useAriaCall.ts
│   │   ├── App.tsx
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
DATABASE_URL=sqlite:///./aria.db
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

Open the application in Chrome:

```text
http://127.0.0.1:5173
```

Allow microphone access when prompted.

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

The application uses synthetic Aura Skincare sample orders rather than real customer information.

---

## 12. Deployment status

I included a Render deployment blueprint in `render.yaml` for the FastAPI backend and static frontend.

**Public deployment has not yet been completed or verified.** The presence of a deployment configuration file does not mean the application is publicly accessible.

Before deployment, I still need to:

1. Configure the Gemini API key as a backend environment variable.
2. Provision a persistent PostgreSQL database and configure `DATABASE_URL`.
3. Set the permitted frontend origins in `CORS_ORIGINS`.
4. Set `VITE_API_BASE_URL` to the deployed backend address during the frontend build.
5. Deploy both services and verify realtime WebSocket communication.
6. Test the public application in Chrome without requiring a login.
7. Confirm that the application remains accessible under the selected free-tier hosting limits.

I have not claimed that the public application is live.

---

## 13. Known limitations and outstanding checks

I have not yet completed the following:

- Full interruption handling and background-noise validation.
- Silence check-in and polite call termination verification.
- End-to-end voice response latency measurement.
- Full speed, tone and language-control verification.
- Settings persistence and reset verification.
- Wrong or missing order ID and incorrect phone-digit live tests.
- Complete COD, return, delivery and damaged-item policy edge-case testing.
- Verification of every required structured call-record field.
- Public deployment and logged-out browser testing.
- Remaining free-tier AI quota verification.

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

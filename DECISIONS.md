# DECISIONS.md — Aria, Aura Skincare

## Who uses this and why

I built Aria for Aura Skincare customers who need help with order status, shipping, returns and other support questions. The support manager uses the control panel to configure Aria and review customer calls.

I selected Option A, the Manager Dashboard, because it helps support managers understand how many calls are handled, how many are resolved, the most common customer reasons and which cases need follow-up.

## Three implementation choices

1. **Gemini Live for realtime voice:** I chose Gemini Live because it supports realtime audio conversations and function calling. I preferred this over building a separate speech-to-text, LLM and text-to-speech pipeline, which would introduce more components into the conversation flow.

2. **Backend-enforced business rules:** I implemented order verification and cancellation through FastAPI. I rejected relying only on prompts or frontend checks because the backend must independently enforce identity verification, explicit cancellation confirmation and Processing status.

3. **Persistent call records and Option A:** I used React and TypeScript for the interface and database-backed records for call history, orders and manager settings. I chose the Manager Dashboard instead of the other additional options because it makes the required call records useful for support operations. I avoided browser-only storage because records must survive refreshes.

## One AI mistake I caught

During an early cancellation test, Aria told the customer that an order had been cancelled, but its saved database status was still Processing. I caught this by checking the actual database record and performing another order lookup instead of trusting the spoken response. I corrected the cancellation confirmation handling and tested that eligible cancellations update the order while Shipped orders remain ineligible.

## What would break first with 50 simultaneous calls

I expect the first constraint to be the realtime AI provider's concurrency limits and quota, followed by backend WebSocket and compute capacity. My current application is a demonstration build and has not been load-tested for 50 simultaneous calls. Before supporting that volume, I would introduce admission control, scalable backend workers, database connection pooling, monitoring and load testing. I would not claim 50-call capacity without measured results.

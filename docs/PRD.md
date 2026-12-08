# Product requirements: AI Data Analyst for Small Businesses

## Problem

Small businesses (cafes, salons, small online stores) collect sales data in
their point-of-sale or e-commerce systems but have no analyst. Owners make
decisions about stock, staffing, pricing and products on gut feel, and they
find problems late.

## Target users

| Persona | Business | Needs |
| --- | --- | --- |
| Maria, cafe owner | 1-2 locations, Square | Plain-English answers on her phone; when to staff up; what to cut |
| Dev, online store founder | Shopify, ~300 products | Early warnings on slow sellers; restock timing; repeat-customer trends |
| Lena, salon manager | 2 locations, spreadsheets | Compare locations and services; most profitable services |

## Jobs to be done

1. "When I'm deciding what to stock or drop, show me what sells and what doesn't."
2. "When something changes in my sales, tell me before I notice it myself, and why."
3. "When I have a question about my business, answer it in a minute, with numbers I can trust."

## What the product must do (MVP)

1. Load sales exports (CSV or Excel) and clean them with visible rules.
2. Answer plain-English questions with a number, a chart and the SQL used.
3. Use only metric definitions the analyst has approved.
4. Check every number a second way before showing it.
5. Say "I can't answer that" when the data doesn't support an answer.
6. Send a weekly summary, but only after the owner approves it.

## Out of scope for the MVP

Live Shopify or Square connections, forecasting, what-if questions,
multiple users, payments.

## Success metrics

| Metric | Target |
| --- | --- |
| Accuracy on the evaluation set | 85% or higher, and above a plain chatbot |
| Wrong-but-confident answers | Under 5% |
| Time to an answer | Under 1 minute |
| Planted events caught by the weekly report | 80% or more |
| LLM cost per weekly report | Under $0.50 |

## Human control

- The analyst owns the metric definitions and reviews the cleaning report.
- The owner approves the agent's plan when a question is ambiguous.
- The owner approves, edits or rejects every weekly report before it's sent.
- The AI never writes to the database and never produces a number on its own.

## Open questions

- What should "repeat customer" mean: 2+ orders in a period, or a return visit within 30 days?
- Should the weekly report go out by email, in the app, or both?

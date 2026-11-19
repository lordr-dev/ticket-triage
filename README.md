# Ticket Triage Helper

A single-file, rule-based triage tool for customer support tickets. Paste a ticket, pick the customer's plan tier, and get a category, priority, extracted entities, suggested routing, a "what to ask next" checklist, and an editable draft reply — all computed in plain JavaScript, in your browser. No AI, no build step, no external requests.

**Live demo:** https://rajprasad19.github.io/ticket-triage/

![Ticket Triage Helper screenshot](screenshot.webp)

Built by [Raj Prasad](https://github.com/rajprasad19) as a portfolio project.

## Features

- **Category detection** across 9 categories (Billing, Login / SSO, Bug / Error, Outage, Data / Export, Feature request, How-to, Account / Cancellation, Security) using weighted keyword rules; shows the runner-up when scores are close.
- **Priority P1–P4** with an explicit list of the signals that drove it: outage language, security words, money, urgency/deadlines, frustration (ALL-CAPS, "!!!", "third time", …), and plan tier (Enterprise bumps up one level; Free never reaches P1 unless it's a security issue).
- **Highlighted ticket** — matched keywords wrapped in colored marks, grouped by signal type. All user text is HTML-escaped.
- **Entity extraction** — emails, URLs, invoice/order/Stripe-style IDs (INV-12345, #48213, in_…, ch_…, pi_…), HTTP 4xx/5xx codes, error-message strings, dates and times.
- **Routing** — suggested team (including Security / Trust & Safety for account takeovers), SLA target (P1 1h · P2 4h · P3 1 business day · P4 3 business days) and suggested tags.
- **Category-specific checklist** of what to ask the customer for (IdP + HAR for SSO, repro steps for bugs, invoice ID + card last 4 for billing, …). The draft reply asks in second person and skips anything the ticket already provided (invoice IDs, dates, error codes).
- **Draft reply** built from per-category templates, personalized with the customer's first name and any extracted IDs, signed generically ("Best, [Your name]"). Editable, with one-click copy and a toast.
- **5 realistic sample tickets** (Enterprise SSO outage, Pro double charge, export 502, feature request, polite how-to). Loading a sample runs the analysis immediately; `#sample` in the URL auto-loads the first one.
- Live analysis as you type (~250ms debounce), dark theme, responsive from 1280px down to 375px.

## How the rules work

1. **Category:** each category has a keyword dictionary with weights (e.g. `saml: 4`, `login: 3`, `password: 2`). Every keyword found in the ticket adds its weight (capped at 2 occurrences). The highest score wins; if the runner-up is within 2 points, it's surfaced as a "close call". With no matches at all, it defaults to How-to and flags the weak match.
2. **Priority:** signal groups add points — outage +3, security +4, money +2, urgency +1, frustration +1. Score ≥7 → P1, ≥4 → P2, ≥2 → P3, else P4. Confirmed account-takeover or breach wording ("hacked", "logged in from", "changed my email/password", …) forces at least P1 on every tier. Then tier adjustments apply: Enterprise bumps one level, Free is capped at P2 unless a security signal fired.
3. **Entities:** regular expressions per entity type. HTTP-code detection skips numbers followed by nouns like "users" so "400 users" isn't mistaken for a 400 error.
4. **Name:** looks for introductions first ("Hi, I'm Dana", "This is Priya", "My name is …" — case-insensitive lead-in, curly apostrophes ok), then sign-offs ("Thanks, Dana", "- Dana"), including an inline sign-off at the end of the text ("… Thanks, Marcus").
5. **Reply:** per-category opener + extracted IDs + the category checklist reworded for the customer (second person), minus anything already extracted, assembled into a friendly first response you can edit before copying. Security replies also tell the customer to reset their password and enable 2FA if they still have access.

Everything is deterministic and inspectable — the signal list in the output shows exactly which words matched and what they contributed.

## Run locally

Open `index.html` in a browser. That's it — no server, no dependencies.

## Notes

- Heuristics, not truth: treat the output as a first-pass suggestion, especially the "close call" categories.
- Nothing leaves the page: no network requests, no analytics, no storage.
# Ticket Triage Helper

A single-file, keyboard-first triage inbox for customer support tickets, with rule-based sorting. Paste a ticket, pick the customer's plan tier, and get a category, priority, extracted entities, suggested routing, a "what to ask next" checklist, and an editable draft reply — all computed in plain JavaScript, in your browser. No AI and no build step. It can also turn the ticket into a Linear issue; nothing leaves the page unless you connect Linear.

**Live demo:** https://rajprasad19.github.io/ticket-triage/

![Ticket Triage Helper screenshot](screenshot.webp)

Built by [Raj Prasad](https://github.com/rajprasad19) as a portfolio project.

## Features

- **Category detection** across 9 categories (Billing, Login / SSO, Bug / Error, Outage, Data / Export, Feature request, How-to, Account / Cancellation, Security) using weighted keyword rules; shows the runner-up when scores are close.
- **Priority P1–P4** with an explicit list of the signals that drove it: outage language, security words, money, urgency/deadlines, frustration (ALL-CAPS, "!!!", "third time", …), and plan tier (Enterprise bumps up one level; Free never reaches P1 unless it's a security issue).
- **Highlighted ticket** — matched keywords underlined in color, with a key below the ticket. All user text is HTML-escaped.
- **Entity extraction** — emails, URLs, invoice/order/Stripe-style IDs (INV-12345, #48213, in_…, ch_…, pi_…), HTTP 4xx/5xx codes, error-message strings, dates and times.
- **Routing** — suggested team (including Security / Trust & Safety for account takeovers), SLA target (P1 1h · P2 4h · P3 1 business day · P4 3 business days) and suggested tags.
- **Category-specific checklist** of what to ask the customer for (IdP + HAR for SSO, repro steps for bugs, invoice ID + card last 4 for billing, …). Anything the ticket already answers (IDs, dates, error codes, card digits, identity provider, who is affected, attachments, …) is left out of the list, the draft reply and the Linear issue, and shown underneath as already given.
- **Draft reply** built from per-category templates, personalized with the customer's first name and any extracted IDs, signed generically ("Best, [Your name]"). Editable, with one-click copy and a toast.
- **Hand-off to Linear** — builds a bug or feature request with the customer's own words, the details found in the ticket and what's still unconfirmed. Searches the team for duplicates before it lets you file, and can add the report to an existing issue as a comment instead. See [Linear hand-off](#linear-hand-off).
- **5 realistic sample tickets** loaded into the queue (Enterprise SSO outage, Pro double charge, export 502, feature request, polite how-to).
- Re-sorts as you edit a ticket. Works from desktop down to phone width.

## Triage inbox

Tickets sit in a queue sorted by priority, and each one gets one of four decisions. The page suggests one and highlights it. The actions and shortcuts follow [Linear's Triage](https://linear.app/docs/triage), so the workflow is familiar to teams that use it. This project isn't affiliated with Linear.

| Key | Action | What happens |
| --- | --- | --- |
| `1` | File in Linear (Linear's Accept) | Searches Linear for duplicates, then lets you create the issue |
| `2` | Keep in support (Linear's Decline) | You answer it. Nothing is sent to Linear |
| `3` | Duplicate | Finds the existing issue and adds this report as a comment |
| `H` | Snooze | Pick 1 hour, tomorrow, next week or a set time. The ticket comes back on its own |
| `J` / `K` | Move | Next or previous ticket |
| `C` | New | Paste in a new ticket |

After a ticket is filed, the draft reply tells the customer it was passed on. The queue lives in memory, so reloading the page resets it, snoozes included. Snoozed tickets only return while the page is open.

## How the rules work

1. **Category:** each category has a keyword dictionary with weights (e.g. `saml: 4`, `login: 3`, `password: 2`). Every keyword found in the ticket adds its weight (capped at 2 occurrences). The highest score wins; if the runner-up is within 2 points, it's surfaced as a "close call". With no matches at all, it defaults to How-to and flags the weak match.
2. **Priority:** signal groups add points — outage +3, security +4, money +2, broken functionality +2, urgency +1, frustration +1. Score ≥7 → P1, ≥4 → P2, ≥2 → P3, else P4. Confirmed account-takeover or breach wording ("hacked", "logged in from", "changed my email/password", …) forces at least P1 on every tier. Then tier adjustments apply: Enterprise bumps one level, Free is capped at P2 unless a security signal fired.
3. **Entities:** regular expressions per entity type. HTTP-code detection skips numbers followed by nouns like "users" so "400 users" isn't mistaken for a 400 error.
4. **Name:** looks for introductions first ("Hi, I'm Dana", "This is Priya", "My name is …" — case-insensitive lead-in, curly apostrophes ok), then sign-offs ("Thanks, Dana", "- Dana"), including an inline sign-off at the end of the text ("… Thanks, Marcus").
5. **Reply:** per-category opener + extracted IDs + the category checklist reworded for the customer (second person), minus anything the ticket already answers, assembled into a friendly first response you can edit before copying. Security replies also tell the customer to reset their password and enable 2FA if they still have access.

Everything is deterministic and inspectable — the signal list in the output shows exactly which words matched and what they contributed.

## Linear hand-off

1. Pick a ticket and check the drafted title and description. Emails, phone numbers, card numbers and common API keys or tokens are removed. **Names and anything unusual are not**, so read it before you file.
2. Press `1`. Try the demo workspace, which uses made-up data and makes no network requests, or enter a [Linear personal API key](https://linear.app/developers/graphql) to use your own.
3. Look through the possible duplicates. Linear's search returns its closest issues even when none are close, so only those that share enough words with the ticket are shown; the rest are behind "Show weaker matches". Changing the title or team means searching again.
4. Create the issue, or mark the ticket as a duplicate of a match.

The API key is held in memory, sent only to `api.linear.app`, and gone when the page is reloaded. Use a key limited to a test team if you can. P1–P4 maps to Linear's Urgent, High, Medium and Low. A Bug or Feature label is added if the team has one.

Filing a billing, how-to, account or security ticket shows a warning, because they rarely belong in an engineering queue.

## Tests

```
pip install playwright && playwright install chromium
python tests/test_linear.py
```

The tests drive the page in a real browser with Linear's API mocked, so they need no key or account.

## Run locally

Open `index.html` in a browser. That's it — no server, no dependencies.

## Notes

- Heuristics, not truth: treat the output as a first-pass suggestion, especially the "close call" categories.
- No analytics and no storage. The only network requests are to Linear, and only after you connect a workspace.
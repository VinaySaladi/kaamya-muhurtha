# Kaamya Jyotish: setup, test site and integration (for Vinay)

Jyotish is part of this service, in `app/jyotish/`. There is nothing extra to install or host: the same server, database, keys and Claude API account serve both Muhurtham and Jyotish.

| Part | What | When |
|---|---|---|
| A | Turn on the test site in the lower environment and send the access codes to Praneeth | Now. Nothing in the Kaamya app changes |
| B | Connect Jyotish to the Kaamya app | Only after the Hyderabad launch work is done, behind a switch that is off |

## Part A: the test site

1. Deploy this service to the lower environment as for Muhurtham (Docker or `render.yaml`). One running copy only, on SQLite or Postgres: drafts and the one-minute timer run inside the process. With `KAAMYA_DATABASE_URL` set, the tables are created in the `muhurtha` schema.
2. Run `python -m app.jyotish.keys` and put its output in that environment's settings. Use fresh values per environment.
3. Set `KAAMYA_JYOTISH_TEST_MODE=true` there. Never in production.
4. `ANTHROPIC_API_KEY`: a separate development key with a low monthly spend limit, from Praneeth.
5. Logos: put the official files in `app/static/jyotish/img/` as `kaamya-logo.png` (from the Kaamya site assets) and `vaidik-group-logo.png` (the original emblem with the cows facing outward). Without them the site shows no logo. Do not use the redrawn December 2026 logo pack.
6. Check `GET /health` shows `"jyotish": true, "jyotish_test_site": true, "ai": true`. If Jyotish is false, the log line starting `Jyotish is off:` names the setting to fix. That includes the case where `KAAMYA_DATA_KEY` doesn't match the key the database was created with: put the original key back.
7. Open `https://<address>/jyotish/`, sign in with an admin code, do one reading in English and one in Telugu.
8. Send the address and codes privately to Praneeth. He sends each pandit their own code. To add or remove a tester, edit `KAAMYA_JYOTISH_ADMINS` or `KAAMYA_JYOTISH_REVIEWERS` and restart.

## Part B: connecting to Kaamya

The Kaamya **backend** calls this service. The app never calls it directly and never holds its key.

```
Kaamya app > Kaamya backend > Jyotish service > Claude API
                  ^                |
                  +--- webhook ----+
```

## Rules that must hold

1. Keep the feature behind a switch, off by default, until Praneeth turns it on.
2. `KAAMYA_JYOTISH_TEST_MODE=false` in production. This also switches off the test site and tester codes.
3. Don't copy birth details, answers or notes into Kaamya's database or logs. Store only `request_id`, `status` and your order id.
4. Never show a draft to a customer. The customer endpoints never return one.
5. Show error messages as sent. For `care_needed`, show the message on its own full screen, stop the flow and take no payment.
6. Before real customers: the Claude API account must be in the company's name, and Leegal should confirm the consent wording.

## Keys

Backend calls: header `X-API-Key: <KAAMYA_API_KEY>` (the same key as Muhurtham). Review calls also need two headers, both taken from the signed-in session on your server, never from the browser:

- `X-Reviewer-Id`: the astrologer's Kaamya user id. A reading is reserved by this id, because two astrologers can share a name.
- `X-Reviewer`: the name the customer sees, percent-encoded (`encodeURIComponent`), because headers can't carry Telugu or Hindi letters.

Without them the answer is 400 `reviewer_required`.

## Customer journey

| Step | Call |
|---|---|
| 1. Load concerns and questions | `GET /v1/jyotish/concerns` (`?for=child` for a child) |
| 2. Load birth cities | `GET /v1/jyotish/cities` |
| 3. Check the note as they leave the box | `POST /v1/jyotish/check-note` `{"text":"...","language":"te"}` |
| 4. Create the request | `POST /v1/jyotish/requests` |
| 5. Take payment in Kaamya (Cashfree) | your side |
| 6. After your server has verified the payment | `POST /v1/jyotish/requests/{id}/paid`, which starts the draft |
| 7. Follow progress | webhook, or `GET /v1/jyotish/requests/{id}` |
| 8. Answer the astrologer's question | `POST /v1/jyotish/requests/{id}/reply` `{"text":"..."}` |
| 9. Show the reading | `GET /v1/jyotish/requests/{id}` when `status` is `DELIVERED` |

Create a request:

```bash
curl -X POST $BASE/v1/jyotish/requests -H "X-API-Key: $KEY" -H "Content-Type: application/json" -d '{
  "external_ref": "order-123",
  "customer_ref": "customer-45",
  "for_whom": "me",
  "person": {"name": "A B", "dob": "1994-01-05", "tob": "22:10", "city": "Hyderabad"},
  "requester_is_adult": true,
  "consent": true,
  "save_chart": false,
  "concern": "career",
  "answers": {"now": "In a job", "seek": "Changing job", "since": "Under 3 months", "when": "This year"},
  "note": "",
  "language": "te"
}'
```

- `for_whom`: `me`, `child` (under 18, asked by a parent or guardian) or `other` (an adult who has agreed).
- `language`: `en`, `te`, `hi` or `mr`.
- Sending the same `external_ref` again returns the same request, so retries are safe. So is calling `/paid` twice.
- If `birth_time_sensitive` contains `lagna`, ask the customer to double-check the birth time before paying.

## Statuses

| Status | Meaning | What the customer sees |
|---|---|---|
| `AWAITING_PAYMENT` | Created. Deleted after 48 hours if unpaid | Payment screen |
| `DRAFTING` | AI is drafting | Being prepared |
| `PENDING_REVIEW` | Waiting for, or with, an astrologer | Being prepared |
| `NEEDS_CUSTOMER` | The astrologer asked one question, in `question` | The question |
| `DELIVERED` | Approved. Text is in `reading.sections` | The reading |
| `REFUND_DUE` | Not delivered within 48 hours. Birth details are deleted | Refund message |

The 24-hour and 48-hour clocks stop while the status is `NEEDS_CUSTOMER`; `promised_by` and `refund_after` move with them. If the customer hasn't answered after 48 hours (`KAAMYA_JYOTISH_REPLY_HOURS`), the reading goes back to the astrologer, who finishes it without the answer.

This service never moves money. On `reading.refund_due`, Kaamya makes the refund.

## Webhooks

Uses the same `KAAMYA_WEBHOOK_URL` as Muhurtham. Jyotish events carry an `event` field; Muhurtham ones carry `type`. Events: `reading.pending_review`, `reading.question`, `reading.late` (past 24 hours, alert the operations desk), `reading.delivered`, `reading.refund_due`.

```json
{"event":"reading.delivered","request_id":"jr_...","external_ref":"order-123","status":"DELIVERED","at":"2026-12-21T05:30:00.000Z"}
```

Check `X-Kaamya-Signature`: the hex HMAC-SHA256 of the raw body with `KAAMYA_WEBHOOK_SECRET`. Failed calls are tried four times over about a minute, so also poll open orders every few minutes. An event can arrive twice. Test readings send no webhooks.

## Astrologer review, for the admin portal later

`GET /v1/jyotish/review/queue`, then for one reading: `POST /v1/jyotish/review/{id}/open`, `/save`, `/ask`, `/redraft`, `/release`, `/approve`. Opening a reading reserves it for that astrologer. Only they can release it, or a Kaamya admin with `/release?force=true`. `app/static/jyotish/app.js` is a working example of every call, including the body for `/approve`.

## Errors

`{"error":{"code":"...","message":"..."}}`

| HTTP | Code | Do |
|---|---|---|
| 400 | `invalid` | Show the message beside `field` |
| 400 | `reviewer_required` | Send both reviewer headers |
| 401 | `not_signed_in` | Check the key |
| 429 | `too_many_attempts` | Test site only: ten wrong tester codes from one address. The backend key is never locked out. Behind a proxy, set `KAAMYA_JYOTISH_TRUSTED_PROXIES` so testers don't share one limit |
| 409 | `wrong_status`, `not_yours`, `already_asked`, `duplicate_ref` | Reload the request |
| 422 | `restricted_topic` | Show the message and let them edit |
| 422 | `care_needed` | Full-screen message, stop the flow |
| 422 | `checks_failed` | Show `warnings` to the astrologer |

## Deleting data

- Birth details, answers and the draft are deleted the moment a reading is delivered, unless the customer chose to save the chart.
- Readings are deleted after 90 days (`KAAMYA_JYOTISH_READING_KEEP_DAYS`).
- Customer asks for deletion: `DELETE /v1/jyotish/requests/{id}`, and `GET` then `DELETE /v1/jyotish/charts/{customer_ref}/{chart_id}`.
- Server backups keep older copies. Keep backups short-lived.

## Languages

Readings can be in English, Telugu, Hindi or Marathi, and so can the two help messages (`care_needed`). Questions, options and other error messages are in English only for now. The Telugu, Hindi and Marathi help messages need a native speaker's check before launch.

## Changing a word rule

Edit `app/jyotish/policy.py`, and add the phrase to `tests/test_jyotish_policy.py`.

## Not built yet

Marriage matching as a paid product, using a saved chart for the next reading, WhatsApp messages (Kaamya sends these from the webhooks), and the review screen inside the Kaamya admin portal.

## Swagger

All Jyotish endpoints appear under the "jyotish" tag at `/docs`.

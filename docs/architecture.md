# Architecture

## Flow

```mermaid
flowchart TD
    A["Client clicks<br/>Connect Google"] --> B["Google OAuth 2.0<br/>consent<br/>gmail.readonly +<br/>calendar.readonly"]
    B --> C[OAuth callback]
    C --> D{Any write scope?}
    D -- yes --> X["Refuse, store<br/>nothing"]
    D -- no --> E["Fernet-encrypt<br/>refresh token<br/>Supabase Postgres /<br/>SQLite"]
    E --> F["State: connected,<br/>awaiting operator"]
    F -. nothing happens until .-> G[Operator starts scan]
    G --> H["Gmail API<br/>messages.list + get<br/>format=metadata,<br/>header allow-list"]
    G --> I["Google Calendar API<br/>events.list<br/>attendee lists"]
    H --> J[Per-address evidence]
    I --> J
    J --> K["Screen, first rule<br/>wins<br/>internal / role /<br/>automated /<br/>free-mail /<br/>newsletter /<br/>drafts-only /<br/>mass-only / no<br/>reciprocity"]
    K --> L["Claude Haiku second<br/>opinion<br/>can only remove"]
    L --> M["Name-based dedupe<br/>name gate +<br/>active-month check"]
    M --> N["Relationship list<br/>first-seen vs<br/>last-touch address"]
    K --> O["Rejection counts per<br/>rule"]
```

## Modules

| Module | Job |
|---|---|
| `auth.py` | Consent URL, scope check, encrypted token store, connect -> operator-scan state machine |
| `sources.py` | `MailSource` / `CalendarSource` protocols, fixture adapters, a sketch of the Gmail adapter |
| `models.py` | Header-only types. There is no body field anywhere |
| `filters.py` | Free-mail, role mailbox, automated sender, bulk headers, per-message blast cap |
| `scanner.py` | Folds headers and attendees into per-address counts and dates |
| `screen.py` | Ordered rejection rules and the reciprocity test |
| `names.py` | Display-name cleaning, name keys, "does this address belong to this name" |
| `dedupe.py` | Groups qualifying addresses into people |
| `judge.py` | Second-opinion protocol + mock (Claude Haiku adapter used when a key is set) |
| `pipeline.py` | Wires it together, returns relationships + rejection counts |
| `report.py` | Text report |
| `adapters/google_oauth.py` | Google OAuth 2.0 code exchange + userinfo, refresh-token grant |
| `adapters/gmail_api.py` | Gmail API `users.messages.list` / `get` with `format=metadata` |
| `adapters/google_calendar.py` | Google Calendar API `events.list` on the primary calendar |
| `adapters/claude_haiku.py` | Claude Haiku address check, batches of 50 |
| `adapters/sqlite_store.py` | SQLite token store (Supabase Postgres in production) |

## Data flow detail

1. **Connect.** `ConnectionService.handle_callback` exchanges the code, checks every
   granted scope against the read-only allow-list, encrypts the refresh token with
   Fernet and stores only the ciphertext. State becomes
   `connected_awaiting_operator`. The callback has no reference to a mail source, so
   it cannot scan.
2. **Scan.** `ConnectionService.start_scan` needs a named operator and a connected
   client. It decrypts the token, hands it to the scan, and writes an audit line.
3. **Headers.** Each message is read as metadata with an explicit header allow-list.
   In production the mailbox is paged in date windows; a window that cannot be read
   is recorded as missing rather than returned short.
4. **Per message.** Drafts are skipped. A message with more than 20 To+Cc
   recipients marks everyone on it as "seen on a blast" and nothing else. Otherwise
   the sender gets "wrote", a To recipient of a client send gets "client wrote to",
   and a Cc recipient gets "copied".
5. **Per event.** Cancelled events are skipped. An event with 20 or fewer attendees
   is a small meeting; larger is a seminar and never enough on its own.
6. **Screen.** Rules run in a fixed order; the first that fires is recorded, so the
   counts add up to the addresses dropped.
7. **Dedupe.** Addresses with the same cleaned display name merge when each address
   plausibly belongs to that name and the two were not in use in the same months at
   different companies.
8. **Output.** One row per person with every address, the address the relationship
   started on, the address last used, and the counts behind the decision.

## What is stored

Counts, dates, addresses and display names. No subject lines leave the scan, no
bodies are requested, and no snippets exist in the types.

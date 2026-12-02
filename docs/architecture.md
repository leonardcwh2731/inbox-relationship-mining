# Architecture

## Flow

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart TD
    A["Client<br/>connects<br/>Google"] --> B["Google asks<br/>to read only"]
    B --> E["Lock + save<br/>the key"]
    E --> F["Wait for the<br/>operator"]
    F -.->|"nothing<br/>until"| G["Operator<br/>starts scan"]
    G --> H["Read who<br/>emailed whom<br/>(Gmail)"]
    G --> I["Read who met<br/>(Google<br/>Calendar)"]
    H --> J["Tally each<br/>address"]
    I --> J
    J --> K["Drop shared,<br/>automated,<br/>personal"]
    K --> L["Second check<br/>(Claude),<br/>remove-only"]
    L --> N["Work<br/>addresses<br/>kept"]
    N --> P["Look up<br/>LinkedIn"]
    P -->|"no<br/>profile"| Q["Two-way<br/>check on<br/>small mail"]
    P -->|"found"| M["Merge the<br/>same person"]
```

The diagram shows production. This repo runs one simplified pass instead: the scope check
refuses a grant with any write scope (production uses Google OAuth verified for restricted
scopes, requests read-only Gmail and Calendar, and does not re-check the grant), drafts and mass emails are dropped while scanning, the two-way check
runs on every address, and people are merged by cleaned display name. Production merges
after the LinkedIn lookup, using the profile's work history.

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
4. **Per message** (demo; production does this only when it reads threads for an address
   with no LinkedIn profile). Drafts are skipped. A message with more than 20 To+Cc
   recipients marks everyone on it as "seen on a blast" and nothing else. Otherwise
   the sender gets "wrote", a To recipient of a client send gets "client wrote to",
   and a Cc recipient gets "copied".
5. **Per event** (demo; same scope note). Cancelled events are skipped. An event with 20 or fewer attendees
   is a small meeting; larger is a seminar and never enough on its own.
6. **Screen.** Rules run in a fixed order; the first that fires is recorded, so the
   counts add up to the addresses dropped.
7. **Dedupe** (demo stand-in for the production name merge, which runs after the LinkedIn
   lookup and compares work history). Addresses with the same cleaned display name merge when each address
   plausibly belongs to that name and the two were not in use in the same months at
   different companies.
8. **Output.** One row per person with every address, the address the relationship
   started on, the address last used, and the counts behind the decision.

## What is stored

Counts, dates, addresses and display names. No subject lines leave the scan, no
bodies are requested, and no snippets exist in the types. The production scan also reads
the Subject header and stores addresses and display names only.

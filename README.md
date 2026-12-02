# Inbox Relationship Mining: a clean list of real relationships from Gmail and Calendar, read-only

> Part of Relationship Digest, a system I built and run in production for B2B creative agencies. See the [hub repo](https://github.com/leonardcwh2731/relationship-digest).

## The problem

An agency founder's real network lives in their Gmail and Calendar, not in their CRM. But it is buried under newsletters, automated senders, shared mailboxes like info@ and billing@, campaign blasts and 40-person invites, so a naive export turns a few hundred real relationships into tens of thousands of "contacts". Getting at it also has to be safe: read-only access, nothing read until an operator decides to start.

## What this does

- **Connects** Google through Google OAuth, verified for restricted scopes (read-only Gmail and Calendar), and stores the refresh token encrypted. Connecting never starts a scan. This demo also refuses any grant that comes back with a write scope; production only requests the read-only Gmail and Calendar scopes.
- **Scans** message headers and calendar attendee lists only. No bodies are requested or stored by the scan.
- **Filters** shared mailboxes (info@, billing@), automated senders, personal free-mail and ISP domains, and anything Claude judges is not a person.
- **Requires**, for addresses with no LinkedIn profile, a two-way relationship: the contact wrote, the client wrote to them on the To line (never just Cc), or they shared a small email or meeting. Mass emails (more than 20 recipients) and drafts count for nothing.
- **Merges** the same person across addresses. This demo merges by cleaned display name; production merges later, by name plus LinkedIn work history.

## How it works

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart LR
    A["Connect<br/>Google,<br/>read-only"] --> B["Lock the key<br/>+ wait for<br/>operator"]
    B -->|"operator<br/>starts scan"| C["Read who<br/>wrote and<br/>who met"]
    C --> D["Drop shared<br/>+ automated<br/>addresses"]
    D --> E["Set aside<br/>personal<br/>addresses"]
    E --> H["Second check<br/>(Claude),<br/>remove-only"]
    H --> F["Work<br/>addresses<br/>kept"]
    F --> L["Look up<br/>LinkedIn<br/>(next repo)"]
    L -->|"no<br/>profile"| R["Keep only<br/>two-way, small<br/>mail"]
```

The diagram shows production. Steps 1 to 6 are the onboarding scan. Step 7 runs later, only on
addresses the LinkedIn lookup could not resolve.

1. **Connect Google, read-only.** The founder signs in with Google and grants `gmail.readonly` and `calendar.readonly`, nothing that can change the mailbox.
2. **Lock the key + wait for operator.** The sign-in key is encrypted before it is stored, and nothing else happens. The account now waits for an operator.
3. **Read who wrote and who met.** An operator starts the scan. From Gmail it reads only the From, To, Cc and Subject headers, never the message itself, paging the mailbox in 3-month windows. From Google Calendar it reads who attended each event.
4. **Drop shared + automated addresses.** Shared mailboxes (info@, billing@) and automated senders (no-reply@) are skipped as they are read. They name nobody.
5. **Set aside personal addresses.** Gmail, Yahoo and other free-mail or ISP addresses are stored for the record but marked not relevant, so no later step spends a lookup on them. A personal domain names no company.
6. **Second check (Claude), remove-only.** Claude Haiku reads the remaining addresses in batches of 50 and marks anything that is not a real person at a real company (list aliases, odd automated senders). It can only remove, never add, and a failed batch removes nothing.
7. **Keep only two-way, small mail.** For an address with no LinkedIn profile, the real threads are read before anything else is spent on it. It qualifies only if the contact wrote, the client wrote to them on the To line (never just Cc), or they shared a small email. A monitoring screen (switched on for one account so far) applies the same test and also counts a small meeting. An email or event with more than 20 people counts for nothing. This is judged email by email, not thread by thread: big invite threads often carry small replies between the client's own teammates, and a whole-thread test would wave everyone on the invite through.

**Where this demo differs.** To fit in one repo, the demo runs everything in a single pass over a synthetic mailbox: it skips drafts and mass emails while scanning, applies the two-way rule to every address (not only those with no profile), and merges people by cleaned display name. In production, drafts are excluded when threads are read for evidence, the two-way rule runs only in step 7, and duplicates are merged after the LinkedIn lookup, using work history. The address the relationship started on and the one it last used are worked out later in production, when the threads are read. See [docs/architecture.md](docs/architecture.md).

## Results in production

- 138,000+ addresses scanned across client inboxes.
- In one client's unmatched address pool, about 31% of addresses were personal free-mail. Dropping them up front means no later lookup is spent on them.
- The per-message cap closed a gap where contacts who had never written or been written to were entering the pipeline from a single large invite thread.

## Run it in 2 minutes

```bash
pip install -e . && python examples/run_demo.py
```

The demo connects a mock Google account, shows the token stored encrypted and the scan not yet started, then runs the operator-started scan over a synthetic mailbox (192 messages, 3 events) built by `scripts/make_sample_data.py`. Output (demo data):

```text
== 1. Connect (mock Google OAuth consent) ==
  scopes granted: openid, email, profile, gmail.readonly, calendar.readonly
  token stored encrypted in SQLite: 120 bytes of ciphertext
  state: connected_awaiting_operator (no scan has run)

== 2. Operator starts the scan ==
  2026-12-02T05:28:12 scan started for diane.grant@harborlight.example.com by ops@example.com
  state: scanned

SCAN
  messages scanned (headers only)    191
  drafts excluded                      1
  blast messages (>20 recipients)      3
  calendar events scanned              2
  large events (>20 attendees)         1
  unique addresses seen              150

REJECTED, BY RULE (first rule that fired)
  Internal colleague (client's own domain)             1
  Role / shared mailbox (info@, billing@ ...)          3
  Automated sender (no-reply, notifications ...)       4
  Personal free-mail / ISP domain                      2
  Newsletter (bulk headers, never written to)          1
  Only ever in an unsent draft                         1
  Only on blasts (>20 recipients) or big invites     112
  No reciprocity (Cc-only or one-way)                  1
  Second-opinion check: not a person                   1
  Kept                                                24

RELATIONSHIPS: 23 people from 24 addresses (1 merged by name)
  Name                 Latest domain                  Wrote  To Mtg  First seen  Last touch
  Steven Higgins       orchard-coffee.example.com         1   2   0  2026-09-10  2026-09-18
  Elizabeth Burgess    bluepeak-foods.example.com         2   4   0  2024-04-13  2026-04-08
  Victor Sanders       acme-studio.example.com            3   6   0  2021-01-22  2025-11-02
  Andrew Diaz          redfern-games.example.com          5  10   0  2018-04-18  2025-08-26
      address moved: andrew.diaz@cobalt-labs.example.com -> andrew.diaz@redfern-games.example.com
  Johnny Gomez         meridian-health.example.com       10  10   0  2023-01-15  2025-04-15
  Johnny Gomez         orchard-coffee.example.com        10  10   0  2023-01-15  2025-04-15
  Patrick Cooper       atlas-logistics.example.com        3   6   0  2017-07-28  2025-01-27
  Jessica Carter       redfern-games.example.com          3   6   0  2019-05-29  2024-09-24
  James Chavez         bluepeak-foods.example.com         3   6   0  2019-03-20  2024-03-30
  Michele Rosario      orchard-coffee.example.com         1   2   0  2024-03-06  2024-03-13
  Amy Larson           cobalt-labs.example.com            1   2   0  2023-11-20  2023-12-01
  Jeffrey Johnson      brightwater-bank.example.com       0   4   0  2016-11-17  2023-06-05
  Blake Castaneda      silverline-travel.example.com      2   4   0  2020-12-22  2023-04-16
  Glenn Sullivan       acme-studio.example.com            2   4   0  2020-04-16  2022-06-16
  William Schultz      bluepeak-foods.example.com         2   4   0  2019-06-25  2021-04-20
  ... and 8 more

CHECK AGAINST FIXTURE LABELS (demo output)
  real relationships kept               24 / 24
  noise addresses wrongly kept          0
  rejection counts match the labels     yes
  job-changer merged into one person    yes
  same-name strangers kept apart        yes
  invite-only addresses a per-THREAD cap would keep:  28
  invite-only addresses the per-MESSAGE cap keeps:    0
```

## Design decisions

- **Connect and scan are separate events.** One extra click per client, in exchange for never reading a mailbox nobody asked to read, and an audit line for every scan. [More](docs/decisions.md#1-connecting-google-and-scanning-are-two-separate-events)
- **The blast cap is per message.** Loses a real contact who only ever appears on large threads, but stops whole invite lists leaking in through small internal replies. [More](docs/decisions.md#3-the-blast-cap-applies-per-message-not-per-thread)
- **Dedupe leans towards splitting.** A wrong split is two visible rows; a wrong merge silently gives one person a stranger's history. [More](docs/decisions.md#6-dedupe-leans-towards-splitting)

## What I'd do next

- Store per-window scan coverage alongside the result, so a partial scan is visible in the output, not only in logs.
- Learn the blast cap per mailbox from the recipient-count distribution instead of one fixed number.
- Feed a confirmed LinkedIn match back into dedupe, so same-name splits can be merged on evidence rather than names.

## Stack

- **Google OAuth 2.0**, verified for restricted scopes, `gmail.readonly` + `calendar.readonly` ([`adapters/google_oauth.py`](src/inbox_mining/adapters/google_oauth.py))
- **Gmail API** `users.messages.list` / `users.messages.get` with `format=metadata` ([`adapters/gmail_api.py`](src/inbox_mining/adapters/gmail_api.py))
- **Google Calendar API** `events.list` ([`adapters/google_calendar.py`](src/inbox_mining/adapters/google_calendar.py))
- **Claude Haiku** for the address second check ([`adapters/claude_haiku.py`](src/inbox_mining/adapters/claude_haiku.py))
- **Supabase Postgres** for token and address storage in production; **SQLite** in this repo ([`adapters/sqlite_store.py`](src/inbox_mining/adapters/sqlite_store.py))
- **Python** on **DigitalOcean** in production. Tokens are encrypted inside Postgres in production; this repo uses `cryptography` (Fernet). pytest, ruff

Every real adapter reads keys from environment variables (`.env.example`) and has a mock twin. The mocks are the default, so the demo and tests run with no keys and no network.

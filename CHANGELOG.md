# Changelog

What changed in the production version of this process, and why. Anonymised.

## 2026-06-15 — Scan only starts when an operator says so
Connecting Google used to kick off the full scan. It now only stores the encrypted
token. A separate operator action starts the scan, so a client can connect during a
call without their mailbox being read before the next step is agreed.

## 2026-06-24 — Unsent drafts are never evidence
A drafted but unsent email carries the same headers as a sent one, and was being
counted as "the client wrote to them". Drafts are now skipped everywhere.

## 2026-07-30 — Recipient cap moved from per-thread to per-message
A per-thread blast test let through every address on a large invite thread, because
the client's own teammates had replied on that thread in small messages. Several
contacts in one review had never written or been written to. The cap now applies to
each message, and the same cap applies to calendar attendees.

## 2026-07-30 — Work addresses only
Personal free-mail and ISP addresses are now rejected before any live lookup. In one
client's unmatched address pool, about 31% of addresses were personal free-mail;
dropping them up front also avoids spending lookups on addresses with no company
signal.

## 2026-09-11 — A failed page is recorded, not returned short
A transient error during paging used to end the loop and return the pages read so
far as if the window were complete. Chunk sizes that came back in exact multiples of
the page size gave it away. Failures are now retried, and a window that still cannot
be read is recorded as missing so it can be re-scanned.

## 2026-09-19 — Pace list calls instead of only retrying them
Long mailboxes hit the per-minute quota on dense date windows. A short pause before
each list call keeps the minute from saturating, so the expensive backoff rarely
runs. The retry ceiling was also raised so the densest windows are not skipped.

## 2026-11-13 — Keep the display name from the header
The name next to each address used to be dropped. It is now cleaned (full names
only; teams, companies and single words become empty) and kept, because it is the
best free identity signal for the later LinkedIn match and for name-based dedupe.

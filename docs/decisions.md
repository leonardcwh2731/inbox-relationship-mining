# Design decisions

## 1. Connecting Google and scanning are two separate events

**Decision.** The OAuth callback only stores an encrypted token. A named operator
must start the scan.

**Why.** Clients often connect during a call. Reading their mailbox before anyone
has agreed what happens next is a trust problem, and an accidental scan on a
reconnect wastes quota.

**Trade-off.** One extra manual step per client. Worth it: it also gives a clear
audit line of who started each scan.

## 2. Read-only scopes, enforced in code, not just requested

**Decision.** Request `gmail.readonly` and `calendar.readonly`, then refuse any
grant that comes back with anything else.

**Why.** The consent URL is not the only way a token gets scopes (re-used client
IDs, incremental auth). Checking the grant itself is the only check that holds.

**Trade-off.** `gmail.metadata` would be narrower, but it does not allow search
queries, and the scan pages the mailbox by date window with queries. Header-only
reading is enforced instead by requesting `format=metadata` with a header
allow-list, and by types that have no body field.

## 3. The blast cap applies per message, not per thread

**Decision.** A message with more than 20 To+Cc recipients is mass distribution.
Anyone who only appears on such messages is dropped.

**Why.** A per-thread test ("is every message in this thread a blast?") spares a
thread as soon as one small message appears. Large invite threads often carry small
replies between the client's own teammates, so a per-thread test waves through
everyone on the original invite. In the demo mailbox that is 28 addresses.

**Trade-off.** A real contact who only ever appears on large threads is lost. That
contact still shows up if they wrote once, were written to directly, or sat in a
small meeting, which is the evidence we would want anyway.

## 4. Reciprocity is required; a Cc is not reciprocity

**Decision.** Keep an address only if the contact wrote, the client wrote to them
on the real To line, or they shared a small meeting.

**Why.** Being copied is not being written to. Cc-only contacts were the most common
source of "who is this?" suggestions.

**Trade-off.** Quiet but real project members who were only ever copied are
dropped here. A later stage can recover them with project evidence if it has it.

## 5. Free-mail is dropped, not merged

**Decision.** Personal and ISP addresses are rejected as non-company addresses.

**Why.** We reconnect people at work, and a free-mail domain carries no company
signal, which is what every later step (identity, enrichment, ICP fit) starts from.
In one client's unmatched address pool, about 31% was personal free-mail.

**Trade-off.** A freelancer who only uses a personal address is lost. The list is
a parameter, so a client with many freelancers can run with a narrower one.

## 6. Dedupe leans towards splitting

**Decision.** Same cleaned name is necessary but not sufficient. Each address must
plausibly belong to the name, and two addresses at different companies used in
more than one of the same months are treated as two people.

**Why.** A wrong split shows up as two rows and is easy to fix. A wrong merge
quietly attaches one person's history to a stranger.

**Trade-off.** Some real duplicates stay split, mostly people who keep a side
address active alongside their main one. A later identity step (LinkedIn profile
match) resolves those.

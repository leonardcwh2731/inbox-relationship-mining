"""End-to-end demo on the synthetic mailbox in data/sample/. No keys, no network.

1. Connect: a mock Google consent returns a read-only grant; the token is
   encrypted and stored. Nothing is scanned yet.
2. Operator starts the scan.
3. The header-only scan, filters, reciprocity screen and dedupe run.
4. Prints the relationship list, rejection counts, and a check against the
   labels the fixture generator wrote.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from cryptography.fernet import Fernet

from inbox_mining.adapters.sqlite_store import SQLiteTokenStore
from inbox_mining.auth import (
    ConnectionService,
    FernetCipher,
    MockOAuthProvider,
)
from inbox_mining.filters import FREE_MAIL_DOMAINS, is_blast_message
from inbox_mining.judge import MockJudge
from inbox_mining.pipeline import mine_relationships
from inbox_mining.report import format_report
from inbox_mining.sources import load_fixture_sources

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"


def thread_level_leak(sample_dir: Path, client: set) -> set:
    """How many addresses a per-THREAD recipient cap would have let through.

    A thread counts as a blast only if every message in it is over the cap.
    The open-house invite has small internal replies, so that test keeps the
    whole thread and everyone on it.
    """
    mail, _ = load_fixture_sources(sample_dir)
    threads = {}
    for msg in mail.iter_headers():
        threads.setdefault(msg.thread_id, []).append(msg)
    leaked = set()
    for msgs in threads.values():
        if all(is_blast_message(m) for m in msgs):
            continue
        for m in msgs:
            if is_blast_message(m):
                leaked.update(a.email for a in m.to + m.cc if a.email not in client)
    return leaked


def main() -> None:
    config = json.loads((SAMPLE / "config.json").read_text())
    client_email = config["client_addresses"][0]

    print("== 1. Connect (mock Google OAuth consent) ==")
    service = ConnectionService(
        provider=MockOAuthProvider(client_email),
        cipher=FernetCipher(Fernet.generate_key()),
        store=SQLiteTokenStore(),  # Supabase Postgres in production
    )
    service.handle_callback(code="demo-code")
    granted = service.provider.exchange_code("demo-code").scopes
    print(f"  scopes granted: {', '.join(s.rsplit('/', 1)[-1] for s in granted)}")
    ciphertext = service.store.load(client_email) or b""
    print(f"  token stored encrypted in SQLite: {len(ciphertext)} bytes of ciphertext")
    print(f"  state: {service.state(client_email).value} (no scan has run)")

    print("\n== 2. Operator starts the scan ==")
    mail, calendar = load_fixture_sources(SAMPLE)
    free_mail = FREE_MAIL_DOMAINS | set(config["extra_free_mail_domains"])

    def scan(_refresh_token: str):
        return mine_relationships(config["client_addresses"], mail, calendar,
                                  judge=MockJudge(), free_mail_domains=free_mail)

    result = service.start_scan(client_email, operator="ops@example.com", scan=scan)
    print(f"  {service.audit[-1]}")
    print(f"  state: {service.state(client_email).value}\n")

    print(format_report(result))

    # Compare every address with the label the generator wrote.
    kept = {a for r in result.relationships for a in r.addresses}
    expected = config["expected"]
    wanted = {a for a, v in expected.items() if v == "kept"}
    expected_reasons = Counter(v for v in expected.values() if v != "kept")
    same = set(config["same_person_addresses"])
    twins = set(config["same_name_different_people"])
    merged = any(same <= set(r.addresses) for r in result.relationships)
    split = not any(twins <= set(r.addresses) for r in result.relationships)
    leaked = thread_level_leak(SAMPLE, set(config["client_addresses"]))
    client_domains = {a.rsplit("@", 1)[-1] for a in config["client_addresses"]}
    leaked_noise = {a for a in leaked
                    if expected.get(a) != "kept" and a.rsplit("@", 1)[-1] not in client_domains}

    def yn(ok: bool) -> str:
        return "yes" if ok else "NO"

    print("\nCHECK AGAINST FIXTURE LABELS (demo output)")
    print(f"  real relationships kept               {len(wanted & kept)} / {len(wanted)}")
    print(f"  noise addresses wrongly kept          {len(kept - wanted)}")
    print(f"  rejection counts match the labels     {yn(expected_reasons == result.rejections)}")
    print(f"  job-changer merged into one person    {yn(merged)}")
    print(f"  same-name strangers kept apart        {yn(split)}")
    print(f"  invite-only addresses a per-THREAD cap would keep:  {len(leaked_noise)}")
    print(f"  invite-only addresses the per-MESSAGE cap keeps:    {len(leaked_noise & kept)}")

if __name__ == "__main__":
    main()

"""Real adapters for the tools the production system uses.

- ``google_oauth``    Google OAuth 2.0 code exchange + userinfo (read-only scopes)
- ``gmail_api``       Gmail API users.messages.list / get with format=metadata
- ``google_calendar`` Google Calendar API events.list
- ``claude_haiku``    Claude Haiku second-opinion address check
- ``sqlite_store``    SQLite token store (production uses Supabase Postgres)

Every network adapter reads its keys from the environment and takes an
injectable ``fetch`` callable, so tests can check request shapes without any
network. The mocks in ``inbox_mining.auth``, ``inbox_mining.sources`` and
``inbox_mining.judge`` stay the default.
"""

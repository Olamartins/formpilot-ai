"""Scheduled maintenance jobs. Run from cron / a scheduler, e.g.:

    python -m app.jobs purge-files     # daily: enforce document retention
    python -m app.jobs expire-subs     # hourly: expire lapsed subscriptions
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone

from sqlalchemy import select

from app.api.v1.documents import purge_expired_files
from app.core.database import SessionLocal
from app.models import Subscription


def expire_subscriptions(db) -> int:
    now = datetime.now(timezone.utc)
    n = 0
    for s in db.scalars(select(Subscription).where(Subscription.status == "active", Subscription.current_period_end.is_not(None))):
        end = s.current_period_end if s.current_period_end.tzinfo else s.current_period_end.replace(tzinfo=timezone.utc)
        if end < now:
            s.status = "expired"
            n += 1
    db.commit()
    return n


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    db = SessionLocal()
    try:
        if cmd == "purge-files":
            print(f"purged {purge_expired_files(db)} stored file(s)")
        elif cmd == "expire-subs":
            print(f"expired {expire_subscriptions(db)} subscription(s)")
        else:
            print(__doc__)
            return 2
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

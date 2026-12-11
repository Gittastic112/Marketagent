"""Durable public-source queue worker. No external AI and no valuation approval."""
import argparse
import asyncio
from contextlib import contextmanager
import logging
from threading import Event, Thread
import time

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.services.market_data.source_jobs import run_next_job
from app.services.market_data.source_worker_status import HEARTBEAT_SECONDS, mark_worker_seen
from app.services.valuation_source_refresh import run_refresh_cycle
from app.services.transcript_research import poll_next_schedule

logger = logging.getLogger(__name__)


@contextmanager
def _worker_heartbeat():
    stop = Event()

    def beat():
        try:
            with SessionLocal() as db:
                mark_worker_seen(db)
        except Exception:
            logger.error("Source worker heartbeat could not reach its database")

    def pulse():
        while not stop.wait(HEARTBEAT_SECONDS):
            beat()

    beat()
    thread = Thread(target=pulse, name="source-worker-heartbeat", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=2)


def main():
    parser = argparse.ArgumentParser(description="Run queued and weekday valuation source refreshes")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    configure_logging(get_settings().log_level)
    with _worker_heartbeat():
        _run(args.once)


def _run(once: bool):
    while True:
        try:
            with SessionLocal() as db:
                result = run_refresh_cycle(db)
            if result["processed"]:
                logger.info("Valuation source refresh cycle finished", extra=result)
        except Exception:
            # Provider exception bodies may contain credential-bearing request URLs.
            logger.error("Valuation source worker cycle failed; check local database readiness")
        try:
            with SessionLocal() as db:
                if asyncio.run(run_next_job(db)):
                    logger.info("Source lookup job cycle finished")
        except Exception:
            logger.error("Source lookup worker cycle failed; check local database readiness")
        try:
            with SessionLocal() as db:
                if poll_next_schedule(db, user_agent=get_settings().sec_user_agent):
                    logger.info("Scheduled transcript poll completed")
        except Exception:
            logger.error("Transcript poll failed; check the source Processing Run")
        if once:
            return
        time.sleep(30)


if __name__ == "__main__":
    main()


from apscheduler.schedulers.background import BackgroundScheduler

from app.database.connection import SessionLocal
from app.services.reservation_service import release_expired_reservations


scheduler = BackgroundScheduler()


def start_expiry_job():
    scheduler.add_job(
        release_expired_reservations,
        trigger="interval",
        minutes=1,
        args=[SessionLocal],
        id="reservation_expiry",
        replace_existing=True,
        max_instances=1,
    )

    if not scheduler.running:
        scheduler.start()


def stop_expiry_job():
    if scheduler.running:
        scheduler.shutdown(wait=False)

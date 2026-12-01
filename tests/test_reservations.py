
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import TEST_DATABASE_URL
from app.database.connection import Base
from app.models.inventory import Inventory, Reservation
from app.services.reservation_service import (
    reserve_stock,
    release_expired_reservations,
    soft_delete_inventory,
    restore_inventory,
    ReservationError,
)


test_engine = create_engine(
    TEST_DATABASE_URL,
    pool_size=15,
    max_overflow=5,
)

TestSession = sessionmaker(
    bind=test_engine,
    autoflush=False,
    expire_on_commit=False,
)


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


def create_stock(quantity):
    with TestSession() as db:
        inventory = Inventory(
            fabric_name="Cotton Fabric",
            total_quantity=quantity,
            reserved_quantity=0,
        )
        db.add(inventory)
        db.commit()
        db.refresh(inventory)
        return inventory.id


def place_order(inventory_id, order_id, quantity):
    with TestSession() as db:
        try:
            reserve_stock(db, inventory_id, order_id, quantity)
            return True
        except ReservationError:
            return False


def test_successful_reservation():
    inventory_id = create_stock(100)

    assert place_order(inventory_id, "ORDER-001", 30)

    with TestSession() as db:
        inventory = db.get(Inventory, inventory_id)
        assert inventory.reserved_quantity == 30


def test_insufficient_stock():
    inventory_id = create_stock(10)

    assert place_order(inventory_id, "ORDER-002", 15) is False

    with TestSession() as db:
        inventory = db.get(Inventory, inventory_id)
        assert inventory.reserved_quantity == 0


def test_parallel_orders_do_not_oversell():
    inventory_id = create_stock(100)

    orders = [
        (inventory_id, f"ORDER-{number}", 20)
        for number in range(10)
    ]

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(
            executor.map(
                lambda order: place_order(*order),
                orders,
            )
        )

    assert sum(results) == 5

    with TestSession() as db:
        inventory = db.get(Inventory, inventory_id)

        assert inventory.reserved_quantity == 100
        assert inventory.reserved_quantity <= inventory.total_quantity


def test_duplicate_order_does_not_reserve_twice():
    inventory_id = create_stock(100)

    assert place_order(inventory_id, "ORDER-DUP", 30)
    assert place_order(inventory_id, "ORDER-DUP", 30)

    with TestSession() as db:
        inventory = db.get(Inventory, inventory_id)
        assert inventory.reserved_quantity == 30

        assert db.query(Reservation).filter_by(
            order_id="ORDER-DUP"
        ).count() == 1


def test_expired_reservation_releases_stock():
    inventory_id = create_stock(100)

    assert place_order(inventory_id, "ORDER-EXP", 40)

    with TestSession() as db:
        reservation = db.query(Reservation).filter_by(
            order_id="ORDER-EXP"
        ).one()

        reservation.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=5)
        )
        db.commit()

    released = release_expired_reservations(TestSession)

    assert released == 1

    with TestSession() as db:
        inventory = db.get(Inventory, inventory_id)
        reservation = db.query(Reservation).filter_by(
            order_id="ORDER-EXP"
        ).one()

        assert inventory.reserved_quantity == 0
        assert reservation.status == "EXPIRED"


def test_expiry_job_is_idempotent():
    inventory_id = create_stock(100)

    assert place_order(inventory_id, "ORDER-IDEM", 20)

    with TestSession() as db:
        reservation = db.query(Reservation).filter_by(
            order_id="ORDER-IDEM"
        ).one()

        reservation.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=5)
        )
        db.commit()

    assert release_expired_reservations(TestSession) == 1
    assert release_expired_reservations(TestSession) == 0


def test_soft_delete_and_restore():
    inventory_id = create_stock(100)

    with TestSession() as db:
        assert soft_delete_inventory(db, inventory_id) is True

    with TestSession() as db:
        inventory = db.get(Inventory, inventory_id)
        assert inventory.deleted_at is not None

    with TestSession() as db:
        restored = restore_inventory(db, inventory_id)
        assert restored.deleted_at is None

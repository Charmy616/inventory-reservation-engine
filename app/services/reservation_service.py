
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import Inventory, Reservation


class ReservationError(Exception):
    pass


def reserve_stock(
    db: Session,
    inventory_id: int,
    order_id: str,
    quantity: int,
    duration_minutes: int = 30,
):
    if not order_id or not order_id.strip():
        raise ReservationError("Order ID is required.")

    if quantity <= 0:
        raise ReservationError("Quantity must be greater than zero.")

    if duration_minutes <= 0:
        raise ReservationError("Reservation duration must be positive.")

    try:
        with db.begin():
            inventory = db.scalar(
                select(Inventory)
                .where(
                    Inventory.id == inventory_id,
                    Inventory.deleted_at.is_(None),
                )
                .with_for_update()
            )

            if inventory is None:
                raise ReservationError("Inventory not found.")

            existing = db.scalar(
                select(Reservation).where(
                    Reservation.order_id == order_id
                )
            )

            if existing:
                if (
                    existing.inventory_id == inventory_id
                    and existing.quantity == quantity
                ):
                    return existing
                raise ReservationError(
                    "Order ID already exists with different reservation details."
                )

            available = (
                inventory.total_quantity - inventory.reserved_quantity
            )

            if quantity > available:
                raise ReservationError(
                    f"Insufficient stock. Available quantity: {available}"
                )

            inventory.reserved_quantity += quantity
            inventory.version += 1

            reservation = Reservation(
                order_id=order_id,
                inventory_id=inventory_id,
                quantity=quantity,
                status="ACTIVE",
                expires_at=datetime.now(timezone.utc)
                + timedelta(minutes=duration_minutes),
            )

            db.add(reservation)
            db.flush()

        return reservation

    except ReservationError:
        raise



def release_expired_reservations(session_factory):
    now = datetime.now(timezone.utc)

    with session_factory() as db:
        expired_ids = db.scalars(
            select(Reservation.id).where(
                Reservation.status == "ACTIVE",
                Reservation.deleted_at.is_(None),
                Reservation.expires_at <= now,
            )
        ).all()

    released = 0

    for reservation_id in expired_ids:
        with session_factory() as db:
            reservation_info = db.execute(
                select(Reservation.inventory_id).where(
                    Reservation.id == reservation_id
                )
            ).first()

        if reservation_info is None:
            continue

        with session_factory() as db:
            with db.begin():
                inventory = db.scalar(
                    select(Inventory)
                    .where(Inventory.id == reservation_info.inventory_id)
                    .with_for_update()
                )

                reservation = db.scalar(
                    select(Reservation)
                    .where(Reservation.id == reservation_id)
                    .with_for_update()
                )

                if (
                    inventory is None
                    or reservation is None
                    or reservation.status != "ACTIVE"
                    or reservation.deleted_at is not None
                    or reservation.expires_at > now
                ):
                    continue

                inventory.reserved_quantity -= reservation.quantity
                inventory.version += 1
                reservation.status = "EXPIRED"
                released += 1

    return released



def soft_delete_inventory(db: Session, inventory_id: int):
    with db.begin():
        inventory = db.scalar(
            select(Inventory)
            .where(Inventory.id == inventory_id)
            .with_for_update()
        )

        if inventory is None:
            raise ReservationError("Inventory not found.")

        if inventory.deleted_at is not None:
            raise ReservationError("Inventory is already deleted.")

        if inventory.reserved_quantity > 0:
            raise ReservationError(
                "Cannot delete inventory with active reserved stock."
            )

        inventory.deleted_at = datetime.now(timezone.utc)
        inventory.version += 1

    return True


def restore_inventory(db: Session, inventory_id: int):
    with db.begin():
        inventory = db.scalar(
            select(Inventory)
            .where(Inventory.id == inventory_id)
            .with_for_update()
        )

        if inventory is None:
            raise ReservationError("Inventory not found.")

        if inventory.deleted_at is None:
            raise ReservationError("Inventory is not deleted.")

        inventory.deleted_at = None
        inventory.version += 1

    return inventory

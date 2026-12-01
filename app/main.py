
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import Base, engine, get_db
from app.models import Inventory, Reservation
from app.services.reservation_service import (
    ReservationError,
    reserve_stock,
    soft_delete_inventory,
    restore_inventory,
)
from app.jobs.expiry_job import start_expiry_job, stop_expiry_job


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    start_expiry_job()
    yield
    stop_expiry_job()


app = FastAPI(
    title="Inventory Reservation Engine",
    description="Concurrency-safe textile inventory reservation system",
    version="1.0.0",
    lifespan=lifespan,
)


class InventoryCreate(BaseModel):
    fabric_name: str = Field(min_length=1, max_length=150)
    total_quantity: int = Field(gt=0)


class ReservationCreate(BaseModel):
    inventory_id: int
    order_id: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0)
    duration_minutes: int = Field(default=30, gt=0)


@app.get("/")
def home():
    return {"message": "Inventory Reservation Engine is running"}


@app.post("/inventory")
def create_inventory(data: InventoryCreate, db: Session = Depends(get_db)):
    inventory = Inventory(
        fabric_name=data.fabric_name,
        total_quantity=data.total_quantity,
        reserved_quantity=0,
    )

    db.add(inventory)
    db.commit()
    db.refresh(inventory)

    return {
        "id": inventory.id,
        "fabric_name": inventory.fabric_name,
        "total_quantity": inventory.total_quantity,
        "reserved_quantity": inventory.reserved_quantity,
    }


@app.get("/inventory/{inventory_id}")
def get_inventory(inventory_id: int, db: Session = Depends(get_db)):
    inventory = db.get(Inventory, inventory_id)

    if inventory is None or inventory.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Inventory not found")

    return {
        "id": inventory.id,
        "fabric_name": inventory.fabric_name,
        "total_quantity": inventory.total_quantity,
        "reserved_quantity": inventory.reserved_quantity,
        "available_quantity": (
            inventory.total_quantity - inventory.reserved_quantity
        ),
        "version": inventory.version,
    }


@app.post("/reservations")
def create_reservation(
    data: ReservationCreate,
    db: Session = Depends(get_db),
):
    try:
        reservation = reserve_stock(
            db,
            data.inventory_id,
            data.order_id,
            data.quantity,
            data.duration_minutes,
        )

        return {
            "reservation_id": reservation.id,
            "order_id": reservation.order_id,
            "inventory_id": reservation.inventory_id,
            "quantity": reservation.quantity,
            "status": reservation.status,
            "expires_at": reservation.expires_at,
        }

    except ReservationError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.delete("/inventory/{inventory_id}")
def delete_inventory(inventory_id: int, db: Session = Depends(get_db)):
    try:
        soft_delete_inventory(db, inventory_id)
        return {"message": "Inventory soft-deleted successfully"}
    except ReservationError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/inventory/{inventory_id}/restore")
def restore_inventory_endpoint(
    inventory_id: int,
    db: Session = Depends(get_db),
):
    try:
        inventory = restore_inventory(db, inventory_id)
        return {
            "message": "Inventory restored successfully",
            "id": inventory.id,
            "fabric_name": inventory.fabric_name,
        }
    except ReservationError as error:
        raise HTTPException(status_code=400, detail=str(error))

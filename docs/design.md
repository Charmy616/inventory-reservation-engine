
# Inventory Reservation Engine — Design Note

## 1. Objective

Build a concurrency-safe inventory reservation module for a textile manufacturing unit in Surat. The system prevents overselling and automatically releases expired reservations.

## 2. Data Model

### Inventory
- id: Primary key
- fabric_name: Name of fabric
- total_quantity: Total available stock
- reserved_quantity: Quantity currently reserved
- version: Version counter
- created_at, updated_at: Audit timestamps
- deleted_at: Soft-delete timestamp

### Reservation
- id: Primary key
- order_id: Unique order reference
- inventory_id: Foreign key to inventory
- quantity: Reserved quantity
- status: ACTIVE, EXPIRED, or CANCELLED
- expires_at: Reservation expiry
- created_at, updated_at: Audit timestamps
- deleted_at: Soft-delete timestamp

## 3. Reservation Algorithm

1. Start a database transaction.
2. Lock the inventory row using PostgreSQL SELECT FOR UPDATE.
3. Check whether the order already has a reservation.
4. Calculate available stock as total quantity minus reserved quantity.
5. Reject the request if stock is insufficient.
6. Increase reserved quantity.
7. Create the reservation record.
8. Commit the transaction.

## 4. Expiry Algorithm

1. Identify active reservations whose expiry time has passed.
2. Lock the associated inventory and reservation rows.
3. Recheck reservation status and expiry.
4. Mark the reservation as EXPIRED.
5. Decrease reserved quantity.
6. Commit the transaction.

## 5. Concurrency Control

PostgreSQL row-level locking with SELECT FOR UPDATE ensures that simultaneous orders cannot reserve the same stock.

## 6. Edge Cases

- Insufficient stock
- Simultaneous reservation requests
- Duplicate order requests
- Zero or negative quantities
- Expired reservations
- Repeated expiry job execution
- Soft deletion and restoration
- Database failures

## 7. Data Retention

All records must be retained for at least seven years. The application uses soft deletion through deleted_at. No application operation physically deletes records. Restoration is supported by clearing deleted_at after validation.

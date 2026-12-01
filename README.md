
# Inventory Reservation Engine

A concurrency-safe inventory reservation system for a textile manufacturing unit in Surat.

## Features

- PostgreSQL-backed inventory management
- Concurrency-safe reservations using SELECT FOR UPDATE
- Prevention of inventory overselling
- Automatic release of expired reservations
- REST API built with FastAPI
- Soft deletion and record restoration
- Seven-year data retention policy
- Automated tests for parallel reservation requests

## Technology Stack

- Python 3.11
- FastAPI
- PostgreSQL
- SQLAlchemy
- APScheduler
- Pytest

## Setup

1. Clone the repository.
2. Create a virtual environment:

   `py -3.11 -m venv venv`

3. Activate it:

   `venv\Scripts\activate`

4. Install dependencies:

   `pip install -r requirements.txt`

5. Create a `.env` file using `.env.example` as a template.

6. Configure the PostgreSQL database URLs.

## Run the application

`uvicorn app.main:app --reload`

Open `http://127.0.0.1:8000/docs` for API documentation.

## Run automated tests

`pytest -v`

The tests include concurrent orders attempting to reserve more stock than is available.

## Data Retention

Application-level deletion is implemented using soft deletion. Records are not physically deleted by application operations. The retention policy requires records to remain available for at least seven years, supported by appropriate database backup and archival procedures.

## Concurrency

Inventory rows are locked with PostgreSQL SELECT FOR UPDATE during reservation transactions. This ensures concurrent requests for the same inventory item are serialized and cannot oversell available stock.
# Udatracker: Order Tracking Service

A small order tracking service built test-first (Red, Green, Refactor). The business
logic lives in `backend/order_tracker.py`, a Flask REST API in `backend/app.py` exposes
it, and the provided frontend consumes the API. Orders are kept in memory, so data
resets when the server restarts.

## Reflection

- **Design decision:** `OrderTracker` raises `DuplicateOrderError` and `OrderNotFoundError`,
  both subclasses of `ValueError`. The API maps them to 409 and 404 in one place (error
  handlers), so the routes stay thin, and code that catches `ValueError` still works.
- **Testing insight:** my boolean-quantity test failed against my first, simpler
  implementation: `True` was accepted as a valid quantity because `bool` is a subclass of
  `int`. Fixing it was a one-line change guided by the failing test.
- **Next step:** add `DELETE /api/orders/<id>` and persistent storage (for example SQLite)
  behind the same storage interface, since data currently disappears on restart.

## Run the app

From this folder (the one containing `backend/`):

```bash
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r backend/requirements.txt
python -m backend.app
```

Open http://127.0.0.1:5000. Flask runs in debug mode on `0.0.0.0` so the Udacity
Workspace "Flask App" link works. If port 5000 is busy, change the port in
`backend/app.py`.

## Run the tests

Always run pytest from this folder:

```bash
pytest                                   # everything (83 tests)
pytest backend/tests/test_order_tracker.py   # unit tests with a mock storage
pytest backend/tests/test_api.py             # provided integration tests
pytest backend/tests/test_api_extras.py      # extra integration tests
```

PEP 8 check (`flake8` is a development tool, not in `requirements.txt`):
`pip install flake8 && flake8 .`

## API reference

| Method | Path | Body | Success | Errors |
| --- | --- | --- | --- | --- |
| POST | `/api/orders` | `order_id`, `item_name`, `quantity`, `customer_id`, optional `status` | 201 + order | 400 invalid input, 409 duplicate ID |
| GET | `/api/orders/<order_id>` | | 200 + order | 404 not found |
| PUT | `/api/orders/<order_id>/status` | `{"new_status": "shipped"}` | 200 + updated order | 400 invalid status, 404 not found |
| GET | `/api/orders` | | 200 + list | |
| GET | `/api/orders?status=<status>` | | 200 + filtered list | 400 empty or invalid status |
| GET | `/api/orders?customer_id=<id>` | | 200 + filtered list (can be combined with `status`) | 400 empty customer_id |

Valid statuses: `pending` (default), `processing`, `shipped`, `delivered`, `cancelled`.
Errors are always JSON: `{"error": "message"}`.

```bash
curl -X POST http://127.0.0.1:5000/api/orders -H "Content-Type: application/json" \
     -d '{"order_id": "CURL001", "item_name": "Headphones", "quantity": 1, "customer_id": "CUST123"}'
curl http://127.0.0.1:5000/api/orders/CURL001
curl -X PUT http://127.0.0.1:5000/api/orders/CURL001/status -H "Content-Type: application/json" \
     -d '{"new_status": "shipped"}'
curl "http://127.0.0.1:5000/api/orders?status=shipped&customer_id=CUST123"
```

## How it was built (TDD)

The git history follows the cycle: failing unit tests first (45 failing against the
stubs), then the implementation, then a refactor that introduced the specific error types
(driven by new failing tests), then the API routes against the provided integration tests,
and finally the `customer_id` filter (9 failing tests first). The provided
`backend/tests/test_api.py` is unchanged. The extra error-handling tests in
`test_api_extras.py` were written after the handlers, to pin the behaviour down.

## Project structure

```
.
├── .flake8
├── backend
│   ├── __init__.py
│   ├── app.py
│   ├── in_memory_storage.py
│   ├── order_tracker.py
│   ├── requirements.txt
│   └── tests
│       ├── __init__.py
│       ├── test_api.py
│       ├── test_api_extras.py
│       └── test_order_tracker.py
├── frontend
│   ├── css
│   │   └── style.css
│   ├── index.html
│   └── js
│       └── script.js
├── pytest.ini
└── README.md
```

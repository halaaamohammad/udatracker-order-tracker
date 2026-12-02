"""Extra integration tests beyond the provided ones in test_api.py.

The error-handling tests were written after the handlers existed (they pin the
behaviour down); the customer_id filter tests were written first (Red) and
drove the implementation.
"""
import pytest
from backend.app import app, in_memory_storage


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['DEBUG'] = False
    in_memory_storage.clear()
    with app.test_client() as client:
        yield client


def add(client, order_id, customer_id="C1", status=None):
    payload = {"order_id": order_id, "item_name": "Item", "quantity": 1,
               "customer_id": customer_id}
    if status is not None:
        payload["status"] = status
    return client.post('/api/orders', json=payload)


# --- Create: defaults and validation errors ---

def test_new_order_defaults_to_pending(client):
    response = add(client, "D1")

    assert response.status_code == 201
    assert response.json == {"order_id": "D1", "item_name": "Item", "quantity": 1,
                             "customer_id": "C1", "status": "pending"}


def test_duplicate_order_returns_409_with_error_message(client):
    add(client, "DUP1")

    response = add(client, "DUP1")

    assert response.status_code == 409
    assert response.json == {"error": "Order with ID 'DUP1' already exists."}


@pytest.mark.parametrize("payload", [
    {"item_name": "Item", "quantity": 1, "customer_id": "C1"},
    {"order_id": "X", "item_name": "Item", "quantity": 0, "customer_id": "C1"},
    {"order_id": "X", "item_name": "Item", "quantity": "2", "customer_id": "C1"},
    {"order_id": "X", "item_name": "Item", "quantity": 1, "customer_id": "C1",
     "status": "lost"},
])
def test_invalid_order_payload_returns_400(client, payload):
    response = client.post('/api/orders', json=payload)

    assert response.status_code == 400
    assert "error" in response.json


@pytest.mark.parametrize("body", ["not json", "[1, 2]"])
def test_non_object_body_returns_400(client, body):
    response = client.post('/api/orders', data=body, content_type='application/json')

    assert response.status_code == 400
    assert response.json == {"error": "Request body must be a JSON object."}


# --- Update status ---

def test_update_status_of_missing_order_returns_404(client):
    response = client.put('/api/orders/NOPE/status', json={"new_status": "shipped"})

    assert response.status_code == 404
    assert response.json == {"error": "Order with ID 'NOPE' not found."}


@pytest.mark.parametrize("body", [{"new_status": "lost"}, {}])
def test_update_with_invalid_status_returns_400(client, body):
    add(client, "U1")

    response = client.put('/api/orders/U1/status', json=body)

    assert response.status_code == 400
    assert "error" in response.json


def test_update_persists_the_new_status(client):
    add(client, "U2")
    client.put('/api/orders/U2/status', json={"new_status": "delivered"})

    assert client.get('/api/orders/U2').json["status"] == "delivered"


# --- Listing and filtering ---

def test_list_all_orders_is_empty_list_when_no_orders(client):
    response = client.get('/api/orders')

    assert response.status_code == 200
    assert response.json == []


@pytest.mark.parametrize("query", ["status=", "status=lost"])
def test_list_with_empty_or_invalid_status_returns_400(client, query):
    response = client.get(f'/api/orders?{query}')

    assert response.status_code == 400
    assert "error" in response.json


def test_unknown_api_path_returns_json_404(client):
    response = client.get('/api/does-not-exist')

    assert response.status_code == 404
    assert response.json == {"error": "Resource not found."}


def test_frontend_index_is_served(client):
    response = client.get('/')

    assert response.status_code == 200
    response.close()


# --- customer_id filter (written test-first) ---

def test_filter_by_customer_id(client):
    add(client, "A1", customer_id="ALICE")
    add(client, "B1", customer_id="BOB")
    add(client, "A2", customer_id="ALICE")

    response = client.get('/api/orders?customer_id=ALICE')

    assert response.status_code == 200
    assert sorted(order["order_id"] for order in response.json) == ["A1", "A2"]


def test_filter_by_customer_id_and_status(client):
    add(client, "A1", customer_id="ALICE", status="pending")
    add(client, "A2", customer_id="ALICE", status="shipped")
    add(client, "B1", customer_id="BOB", status="shipped")

    response = client.get('/api/orders?customer_id=ALICE&status=shipped')

    assert [order["order_id"] for order in response.json] == ["A2"]


def test_filter_by_unknown_customer_returns_empty_list(client):
    add(client, "A1", customer_id="ALICE")

    response = client.get('/api/orders?customer_id=NOBODY')

    assert response.status_code == 200
    assert response.json == []


def test_filter_by_empty_customer_id_returns_400(client):
    response = client.get('/api/orders?customer_id=')

    assert response.status_code == 400
    assert "error" in response.json

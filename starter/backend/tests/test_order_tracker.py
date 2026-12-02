import pytest
from unittest.mock import Mock
from ..order_tracker import DuplicateOrderError, OrderNotFoundError, OrderTracker

# --- Fixtures for Unit Tests ---


@pytest.fixture
def mock_storage():
    """
    Provides a mock storage object for tests.
    This mock will be configured to simulate various storage behaviors.
    """
    mock = Mock()
    # By default, mock get_order to return None (no order found)
    mock.get_order.return_value = None
    # By default, mock get_all_orders to return an empty dict
    mock.get_all_orders.return_value = {}
    return mock


@pytest.fixture
def order_tracker(mock_storage):
    """
    Provides an OrderTracker instance initialized with the mock_storage.
    """
    return OrderTracker(mock_storage)


def make_order(order_id="ORD001", status="pending", **overrides):
    """Builds an order dictionary shaped like the ones kept in storage."""
    order = {
        "order_id": order_id,
        "item_name": "Laptop",
        "quantity": 1,
        "customer_id": "CUST001",
        "status": status,
    }
    order.update(overrides)
    return order


#
# --- Construction ---
#

def test_constructor_rejects_storage_missing_required_methods():
    with pytest.raises(TypeError, match="save_order"):
        OrderTracker(object())


#
# --- add_order ---
#

def test_add_order_successfully(order_tracker, mock_storage):
    """Tests adding a new order with default 'pending' status."""
    order_tracker.add_order("ORD001", "Laptop", 1, "CUST001")

    # We expect save_order to be called once
    mock_storage.save_order.assert_called_once()


def test_add_order_raises_error_if_exists(order_tracker, mock_storage):
    """Tests that adding an order with a duplicate ID raises a ValueError."""
    # Simulate that the storage finds an existing order
    mock_storage.get_order.return_value = {"order_id": "ORD_EXISTING"}

    with pytest.raises(ValueError, match="Order with ID 'ORD_EXISTING' already exists."):
        order_tracker.add_order("ORD_EXISTING", "New Item", 1, "CUST001")


def test_add_order_stores_details_and_defaults_status_to_pending(order_tracker, mock_storage):
    order_tracker.add_order("ORD001", "Laptop", 2, "CUST001")

    mock_storage.save_order.assert_called_once_with(
        "ORD001",
        {
            "order_id": "ORD001",
            "item_name": "Laptop",
            "quantity": 2,
            "customer_id": "CUST001",
            "status": "pending",
        },
    )


def test_add_order_returns_the_created_order(order_tracker):
    order = order_tracker.add_order("ORD001", "Laptop", 1, "CUST001")

    assert order == make_order("ORD001")


def test_add_order_accepts_explicit_status(order_tracker, mock_storage):
    order = order_tracker.add_order("ORD001", "Laptop", 1, "CUST001", status="shipped")

    assert order["status"] == "shipped"
    saved_order = mock_storage.save_order.call_args.args[1]
    assert saved_order["status"] == "shipped"


def test_add_order_does_not_save_a_duplicate(order_tracker, mock_storage):
    mock_storage.get_order.return_value = make_order("ORD_EXISTING")

    with pytest.raises(ValueError):
        order_tracker.add_order("ORD_EXISTING", "New Item", 1, "CUST001")

    mock_storage.save_order.assert_not_called()


@pytest.mark.parametrize("quantity", [0, -3, 1.5, "2", None])
def test_add_order_rejects_invalid_quantity(order_tracker, mock_storage, quantity):
    with pytest.raises(ValueError, match="quantity must be a positive integer"):
        order_tracker.add_order("ORD001", "Laptop", quantity, "CUST001")

    mock_storage.save_order.assert_not_called()


def test_add_order_rejects_boolean_quantity(order_tracker):
    # bool is a subclass of int in Python, so True would otherwise pass as 1.
    with pytest.raises(ValueError, match="quantity must be a positive integer"):
        order_tracker.add_order("ORD001", "Laptop", True, "CUST001")


@pytest.mark.parametrize("field", ["order_id", "item_name", "customer_id"])
@pytest.mark.parametrize("bad_value", ["", "   ", None, 123])
def test_add_order_rejects_missing_or_blank_text_fields(
    order_tracker, mock_storage, field, bad_value
):
    arguments = {"order_id": "ORD001", "item_name": "Laptop", "customer_id": "CUST001"}
    arguments[field] = bad_value

    with pytest.raises(ValueError, match=f"{field} must be a non-empty string"):
        order_tracker.add_order(quantity=1, **arguments)

    mock_storage.save_order.assert_not_called()


def test_add_order_rejects_invalid_initial_status(order_tracker, mock_storage):
    with pytest.raises(ValueError, match="Invalid status 'lost'"):
        order_tracker.add_order("ORD001", "Laptop", 1, "CUST001", status="lost")

    mock_storage.save_order.assert_not_called()


def test_add_order_checks_input_before_reading_storage(order_tracker, mock_storage):
    with pytest.raises(ValueError):
        order_tracker.add_order("ORD001", "Laptop", 0, "CUST001")

    mock_storage.get_order.assert_not_called()


#
# --- Specific error types (lets the API map errors to 409 / 404 / 400) ---
#

def test_duplicate_order_raises_duplicate_order_error(order_tracker, mock_storage):
    mock_storage.get_order.return_value = make_order("ORD001")

    with pytest.raises(DuplicateOrderError):
        order_tracker.add_order("ORD001", "Laptop", 1, "CUST001")


def test_updating_missing_order_raises_order_not_found_error(order_tracker):
    with pytest.raises(OrderNotFoundError):
        order_tracker.update_order_status("MISSING", "shipped")


def test_specific_errors_are_still_value_errors():
    assert issubclass(DuplicateOrderError, ValueError)
    assert issubclass(OrderNotFoundError, ValueError)


#
# --- get_order_by_id ---
#

def test_get_order_by_id_returns_existing_order(order_tracker, mock_storage):
    stored_order = make_order("ORD001")
    mock_storage.get_order.return_value = stored_order

    assert order_tracker.get_order_by_id("ORD001") == stored_order
    mock_storage.get_order.assert_called_once_with("ORD001")


def test_get_order_by_id_returns_none_for_unknown_order(order_tracker):
    assert order_tracker.get_order_by_id("MISSING") is None


@pytest.mark.parametrize("bad_id", ["", "   ", None])
def test_get_order_by_id_rejects_empty_id(order_tracker, mock_storage, bad_id):
    with pytest.raises(ValueError, match="order_id must be a non-empty string"):
        order_tracker.get_order_by_id(bad_id)

    mock_storage.get_order.assert_not_called()


#
# --- update_order_status ---
#

def test_update_order_status_changes_status_and_saves(order_tracker, mock_storage):
    mock_storage.get_order.return_value = make_order("ORD001", status="pending")

    updated = order_tracker.update_order_status("ORD001", "shipped")

    assert updated == make_order("ORD001", status="shipped")
    mock_storage.save_order.assert_called_once_with(
        "ORD001", make_order("ORD001", status="shipped")
    )


def test_update_order_status_does_not_mutate_the_stored_dict(order_tracker, mock_storage):
    stored_order = make_order("ORD001", status="pending")
    mock_storage.get_order.return_value = stored_order

    order_tracker.update_order_status("ORD001", "shipped")

    assert stored_order["status"] == "pending"


def test_update_order_status_rejects_invalid_status_without_reading_storage(
    order_tracker, mock_storage
):
    with pytest.raises(ValueError, match="Invalid status 'lost'"):
        order_tracker.update_order_status("ORD001", "lost")

    mock_storage.get_order.assert_not_called()
    mock_storage.save_order.assert_not_called()


def test_update_order_status_raises_for_nonexistent_order(order_tracker, mock_storage):
    with pytest.raises(ValueError, match="Order with ID 'MISSING' not found."):
        order_tracker.update_order_status("MISSING", "shipped")

    mock_storage.save_order.assert_not_called()


@pytest.mark.parametrize("bad_id", ["", "   ", None])
def test_update_order_status_rejects_empty_id(order_tracker, mock_storage, bad_id):
    with pytest.raises(ValueError, match="order_id must be a non-empty string"):
        order_tracker.update_order_status(bad_id, "shipped")

    mock_storage.save_order.assert_not_called()


#
# --- list_all_orders ---
#

def test_list_all_orders_returns_empty_list_for_empty_storage(order_tracker):
    assert order_tracker.list_all_orders() == []


def test_list_all_orders_returns_every_order_as_a_list(order_tracker, mock_storage):
    first, second = make_order("ORD001"), make_order("ORD002", status="shipped")
    mock_storage.get_all_orders.return_value = {"ORD001": first, "ORD002": second}

    orders = order_tracker.list_all_orders()

    assert isinstance(orders, list)
    assert sorted(orders, key=lambda order: order["order_id"]) == [first, second]


#
# --- list_orders_by_status ---
#

def test_list_orders_by_status_returns_only_matching_orders(order_tracker, mock_storage):
    pending = make_order("ORD001", status="pending")
    shipped = make_order("ORD002", status="shipped")
    mock_storage.get_all_orders.return_value = {"ORD001": pending, "ORD002": shipped}

    assert order_tracker.list_orders_by_status("shipped") == [shipped]


def test_list_orders_by_status_returns_empty_list_when_none_match(order_tracker, mock_storage):
    mock_storage.get_all_orders.return_value = {"ORD001": make_order("ORD001", status="pending")}

    assert order_tracker.list_orders_by_status("delivered") == []


def test_list_orders_by_status_returns_empty_list_for_empty_storage(order_tracker):
    assert order_tracker.list_orders_by_status("pending") == []


@pytest.mark.parametrize("bad_status", ["", "   ", None, "lost"])
def test_list_orders_by_status_rejects_empty_or_invalid_status(
    order_tracker, mock_storage, bad_status
):
    with pytest.raises(ValueError, match="status"):
        order_tracker.list_orders_by_status(bad_status)

    mock_storage.get_all_orders.assert_not_called()


#
# --- list_orders_by_customer (extra feature, written test-first) ---
#

def test_list_orders_by_customer_returns_only_that_customers_orders(order_tracker, mock_storage):
    alice = make_order("ORD001", customer_id="ALICE")
    bob = make_order("ORD002", customer_id="BOB")
    mock_storage.get_all_orders.return_value = {"ORD001": alice, "ORD002": bob}

    assert order_tracker.list_orders_by_customer("ALICE") == [alice]


def test_list_orders_by_customer_returns_empty_list_when_none_match(order_tracker):
    assert order_tracker.list_orders_by_customer("NOBODY") == []


@pytest.mark.parametrize("bad_customer_id", ["", "   ", None])
def test_list_orders_by_customer_rejects_empty_customer_id(
    order_tracker, mock_storage, bad_customer_id
):
    with pytest.raises(ValueError, match="customer_id must be a non-empty string"):
        order_tracker.list_orders_by_customer(bad_customer_id)

    mock_storage.get_all_orders.assert_not_called()

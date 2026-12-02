# This module contains the OrderTracker class, which encapsulates the core
# business logic for managing orders.

VALID_STATUSES = ("pending", "processing", "shipped", "delivered", "cancelled")


class DuplicateOrderError(ValueError):
    """Raised when adding an order whose ID already exists."""


class OrderNotFoundError(ValueError):
    """Raised when an operation refers to an order that does not exist."""


def _require_text(field_name: str, value) -> None:
    """Raise ValueError unless ``value`` is a non-blank string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")


def _require_valid_status(status) -> None:
    """Raise ValueError unless ``status`` is one of VALID_STATUSES."""
    if status not in VALID_STATUSES:
        raise ValueError(
            f"Invalid status '{status}'. Must be one of: {', '.join(VALID_STATUSES)}."
        )


class OrderTracker:
    """
    Manages customer orders, providing functionalities to add, update,
    and retrieve order information.
    """

    def __init__(self, storage):
        required_methods = ['save_order', 'get_order', 'get_all_orders']
        for method in required_methods:
            if not hasattr(storage, method) or not callable(getattr(storage, method)):
                raise TypeError(f"Storage object must implement a callable '{method}' method.")
        self.storage = storage

    def add_order(self, order_id: str, item_name: str, quantity: int,
                  customer_id: str, status: str = "pending"):
        """Create and store a new order, returning it.

        Raises:
            ValueError: if any field is missing or invalid.
            DuplicateOrderError: if ``order_id`` already exists.
        """
        # Validate input first so bad requests never touch storage.
        _require_text("order_id", order_id)
        _require_text("item_name", item_name)
        _require_text("customer_id", customer_id)
        # bool is a subclass of int, so it has to be excluded explicitly.
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("quantity must be a positive integer.")
        _require_valid_status(status)

        if self.storage.get_order(order_id):
            raise DuplicateOrderError(f"Order with ID '{order_id}' already exists.")

        order = {
            "order_id": order_id,
            "item_name": item_name,
            "quantity": quantity,
            "customer_id": customer_id,
            "status": status,
        }
        self.storage.save_order(order_id, order)
        return order

    def get_order_by_id(self, order_id: str):
        """Return the order with ``order_id``, or None if it does not exist."""
        _require_text("order_id", order_id)
        return self.storage.get_order(order_id)

    def update_order_status(self, order_id: str, new_status: str):
        """Set an order's status and return the updated order.

        Raises:
            ValueError: if ``order_id`` is blank or ``new_status`` is invalid.
            OrderNotFoundError: if the order does not exist.
        """
        # Validate everything we can before touching storage (fail fast).
        _require_text("order_id", order_id)
        _require_valid_status(new_status)

        order = self.storage.get_order(order_id)
        if not order:
            raise OrderNotFoundError(f"Order with ID '{order_id}' not found.")

        # Copy, update, save: never mutate the dict that came from storage.
        updated_order = {**order, "status": new_status}
        self.storage.save_order(order_id, updated_order)
        return updated_order

    def list_all_orders(self):
        """Return every stored order as a list of dictionaries."""
        return list(self.storage.get_all_orders().values())

    def list_orders_by_status(self, status: str):
        """Return only the orders whose status equals ``status``.

        Raises:
            ValueError: if ``status`` is empty or not a valid status.
        """
        _require_text("status", status)
        _require_valid_status(status)
        return [order for order in self.list_all_orders() if order["status"] == status]

    def list_orders_by_customer(self, customer_id: str):
        """Return only the orders placed by ``customer_id``.

        Raises:
            ValueError: if ``customer_id`` is empty.
        """
        _require_text("customer_id", customer_id)
        return [
            order for order in self.list_all_orders()
            if order["customer_id"] == customer_id
        ]

from flask import Flask, request, jsonify, send_from_directory
from backend.order_tracker import DuplicateOrderError, OrderNotFoundError, OrderTracker
from backend.in_memory_storage import InMemoryStorage

app = Flask(__name__, static_folder='../frontend')
in_memory_storage = InMemoryStorage()
order_tracker = OrderTracker(in_memory_storage)


def error_response(message, status_code):
    """Build the consistent JSON error body used by every API route."""
    return jsonify({"error": message}), status_code


def json_body_or_none():
    """Return the request's JSON object, or None if the body is not a JSON object."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


# --- Error handlers: map OrderTracker errors to HTTP status codes ---

@app.errorhandler(DuplicateOrderError)
def handle_duplicate_order(error):
    return error_response(str(error), 409)


@app.errorhandler(OrderNotFoundError)
def handle_order_not_found(error):
    return error_response(str(error), 404)


@app.errorhandler(ValueError)
def handle_invalid_input(error):
    return error_response(str(error), 400)


@app.errorhandler(404)
def handle_not_found(error):
    # Unknown API paths get JSON; everything else keeps Flask's default page.
    if request.path.startswith('/api/'):
        return error_response("Resource not found.", 404)
    return error


# --- Frontend ---

@app.route('/')
def serve_index():
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/<path:filename>')
def serve_static(filename):
    return send_from_directory(app.static_folder, filename)


# --- API ---

@app.route('/api/orders', methods=['POST'])
def add_order_api():
    data = json_body_or_none()
    if data is None:
        return error_response("Request body must be a JSON object.", 400)

    order = order_tracker.add_order(
        data.get("order_id"),
        data.get("item_name"),
        data.get("quantity"),
        data.get("customer_id"),
        data.get("status", "pending"),
    )
    return jsonify(order), 201


@app.route('/api/orders/<string:order_id>', methods=['GET'])
def get_order_api(order_id):
    order = order_tracker.get_order_by_id(order_id)
    if order is None:
        return error_response(f"Order with ID '{order_id}' not found.", 404)
    return jsonify(order), 200


@app.route('/api/orders/<string:order_id>/status', methods=['PUT'])
def update_order_status_api(order_id):
    data = json_body_or_none()
    if data is None:
        return error_response("Request body must be a JSON object.", 400)

    order = order_tracker.update_order_status(order_id, data.get("new_status"))
    return jsonify(order), 200


@app.route('/api/orders', methods=['GET'])
def list_orders_api():
    status = request.args.get('status')
    customer_id = request.args.get('customer_id')

    if status is None:
        orders = order_tracker.list_all_orders()
    else:
        orders = order_tracker.list_orders_by_status(status)

    if customer_id is not None:
        # Both filters may be combined: keep orders present in both lists.
        customer_order_ids = {
            order["order_id"]
            for order in order_tracker.list_orders_by_customer(customer_id)
        }
        orders = [order for order in orders if order["order_id"] in customer_order_ids]

    return jsonify(orders), 200


if __name__ == '__main__':
    app.run(host="0.0.0.0", debug=True)

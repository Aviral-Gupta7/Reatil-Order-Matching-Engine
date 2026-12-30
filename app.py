from flask import Flask, request, jsonify
from matcher import MatchingEngine, Order, SUPPORTED_SYMBOLS
import db

app = Flask(__name__)
engine = MatchingEngine()


def bootstrap_engine():
    conn = db.get_connection()
    try:
        for row in db.load_open_orders(conn):
            order = Order(
                id=row["id"],
                symbol=row["symbol"],
                side=row["side"],
                price=float(row["price"]),
                original_quantity=row["original_quantity"],
                remaining_quantity=row["remaining_quantity"],
                status=row["status"],
                sequence=row["id"],
                created_at=row["created_at"],
            )
            engine.load_resting(order)
    finally:
        conn.close()


@app.route("/api/orders", methods=["POST"])
def create_order():
    payload = request.get_json(force=True, silent=True) or {}
    symbol = payload.get("symbol")
    side = payload.get("side")
    price = payload.get("price")
    quantity = payload.get("quantity")

    if symbol not in SUPPORTED_SYMBOLS:
        return jsonify({"error": f"symbol must be one of {sorted(SUPPORTED_SYMBOLS)}"}), 400
    if side not in ("BUY", "SELL"):
        return jsonify({"error": "side must be BUY or SELL"}), 400
    try:
        price = float(price)
        quantity = int(quantity)
        if price <= 0 or quantity <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "price and quantity must be positive numbers"}), 400

    conn = db.get_connection()
    try:
        order = Order(
            id=None,
            symbol=symbol,
            side=side,
            price=price,
            original_quantity=quantity,
            remaining_quantity=quantity,
        )
        db.insert_order(conn, order)
        order.sequence = order.id

        trades = engine.submit(order)

        touched_ids = set()
        for trade in trades:
            touched_ids.add(trade.buy_order_id)
            touched_ids.add(trade.sell_order_id)
        touched_ids.discard(order.id)
        resting_orders = [engine.registry[oid] for oid in touched_ids]

        db.persist_match_result(conn, order, resting_orders, trades)

        return jsonify({
            "order_id": order.id,
            "status": order.status,
            "remaining_quantity": order.remaining_quantity,
            "trades": [
                {
                    "buy_order_id": t.buy_order_id,
                    "sell_order_id": t.sell_order_id,
                    "price": float(t.price),
                    "quantity": t.quantity,
                }
                for t in trades
            ],
        }), 201
    finally:
        conn.close()


@app.route("/api/orders/<int:order_id>", methods=["GET"])
def get_order(order_id):
    conn = db.get_connection()
    try:
        row = db.fetch_order(conn, order_id)
        if row is None:
            return jsonify({"error": "order not found"}), 404
        row["price"] = float(row["price"])
        row["created_at"] = row["created_at"].isoformat()
        return jsonify(row)
    finally:
        conn.close()


@app.route("/api/stats", methods=["GET"])
def get_stats():
    conn = db.get_connection()
    try:
        return jsonify(db.fetch_stats(conn))
    finally:
        conn.close()


bootstrap_engine()

if __name__ == "__main__":
    app.run(debug=True, port=5000)

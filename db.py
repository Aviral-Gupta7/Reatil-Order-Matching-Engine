import os
import psycopg2
import psycopg2.extras

DATABASE_URL = os.environ.get("postgresql://postgres:aviral05@localhost:5432/reail_matching_engine", "dbname=reail_matching_engine user=postgres password=aviral05 host=localhost")



def get_connection():
    return psycopg2.connect(DATABASE_URL)


def insert_order(conn, order):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO orders (symbol, side, price, original_quantity, remaining_quantity, status)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, created_at
            """,
            (order.symbol, order.side, order.price, order.original_quantity, order.remaining_quantity, "OPEN"),
        )
        order_id, created_at = cur.fetchone()
        order.id = order_id
        order.created_at = created_at
    return order


def persist_match_result(conn, incoming_order, resting_orders, trades):
    with conn:
        with conn.cursor() as cur:
            for order in [incoming_order] + resting_orders:
                cur.execute(
                    """
                    UPDATE orders
                    SET remaining_quantity = %s, status = %s
                    WHERE id = %s
                    """,
                    (order.remaining_quantity, order.status, order.id),
                )
            for trade in trades:
                cur.execute(
                    """
                    INSERT INTO trades (symbol, buy_order_id, sell_order_id, price, quantity)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (trade.symbol, trade.buy_order_id, trade.sell_order_id, trade.price, trade.quantity),
                )


def fetch_order(conn, order_id):
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
        return cur.fetchone()


def fetch_stats(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*), COALESCE(SUM(quantity), 0) FROM trades")
        trade_count, total_volume = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM orders WHERE status IN ('OPEN', 'PARTIAL')")
        open_order_count = cur.fetchone()[0]
    return {
        "trade_count": trade_count,
        "total_volume": int(total_volume),
        "open_order_count": open_order_count,
    }


def load_open_orders(conn):
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM orders WHERE status IN ('OPEN', 'PARTIAL') ORDER BY created_at ASC, id ASC"
        )
        return cur.fetchall()

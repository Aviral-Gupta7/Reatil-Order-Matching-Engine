import unittest
from matcher import MatchingEngine, Order


class TestMatchingEngine(unittest.TestCase):
    def setUp(self):
        self.engine = MatchingEngine()

    def make_order(self, symbol, side, price, qty):
        seq = self.engine.next_sequence()
        return Order(
            id=seq,
            symbol=symbol,
            side=side,
            price=price,
            original_quantity=qty,
            remaining_quantity=qty,
            sequence=seq,
        )

    def test_no_match_when_book_empty(self):
        order = self.make_order("WHEAT", "BUY", 100, 10)
        trades = self.engine.submit(order)
        self.assertEqual(trades, [])
        self.assertEqual(order.status, "OPEN")

    def test_exact_full_match(self):
        sell = self.make_order("WHEAT", "SELL", 100, 10)
        self.engine.submit(sell)
        buy = self.make_order("WHEAT", "BUY", 100, 10)
        trades = self.engine.submit(buy)

        self.assertEqual(len(trades), 1)
        self.assertEqual(trades[0].quantity, 10)
        self.assertEqual(trades[0].price, 100)
        self.assertEqual(buy.status, "FILLED")
        self.assertEqual(sell.status, "FILLED")

    def test_partial_fill_leaves_remainder_on_book(self):
        sell = self.make_order("RICE", "SELL", 50, 20)
        self.engine.submit(sell)
        buy = self.make_order("RICE", "BUY", 50, 8)
        trades = self.engine.submit(buy)

        self.assertEqual(len(trades), 1)
        self.assertEqual(trades[0].quantity, 8)
        self.assertEqual(buy.status, "FILLED")
        self.assertEqual(sell.status, "PARTIAL")
        self.assertEqual(sell.remaining_quantity, 12)

    def test_price_time_priority_older_order_matched_first(self):
        sell1 = self.make_order("SUGAR", "SELL", 40, 5)
        self.engine.submit(sell1)
        sell2 = self.make_order("SUGAR", "SELL", 40, 5)
        self.engine.submit(sell2)

        buy = self.make_order("SUGAR", "BUY", 40, 5)
        trades = self.engine.submit(buy)

        self.assertEqual(trades[0].sell_order_id, sell1.id)
        self.assertEqual(sell1.status, "FILLED")
        self.assertEqual(sell2.status, "OPEN")

    def test_better_price_matched_before_older_worse_price(self):
        sell_expensive = self.make_order("COTTON", "SELL", 60, 5)
        self.engine.submit(sell_expensive)
        sell_cheap = self.make_order("COTTON", "SELL", 55, 5)
        self.engine.submit(sell_cheap)

        buy = self.make_order("COTTON", "BUY", 60, 5)
        trades = self.engine.submit(buy)

        self.assertEqual(trades[0].sell_order_id, sell_cheap.id)

    def test_resting_order_sets_trade_price(self):
        sell = self.make_order("PULSES", "SELL", 90, 10)
        self.engine.submit(sell)
        buy = self.make_order("PULSES", "BUY", 95, 10)
        trades = self.engine.submit(buy)

        self.assertEqual(trades[0].price, 90)

    def test_order_sweeps_multiple_price_levels(self):
        self.engine.submit(self.make_order("WHEAT", "SELL", 100, 5))
        self.engine.submit(self.make_order("WHEAT", "SELL", 102, 5))
        buy = self.make_order("WHEAT", "BUY", 105, 10)
        trades = self.engine.submit(buy)

        self.assertEqual(len(trades), 2)
        self.assertEqual(trades[0].price, 100)
        self.assertEqual(trades[1].price, 102)
        self.assertEqual(buy.status, "FILLED")

    def test_no_cross_when_prices_dont_overlap(self):
        self.engine.submit(self.make_order("RICE", "SELL", 60, 10))
        buy = self.make_order("RICE", "BUY", 55, 10)
        trades = self.engine.submit(buy)

        self.assertEqual(trades, [])
        self.assertEqual(buy.status, "OPEN")

    def test_unsupported_symbol_raises(self):
        order = self.make_order("GOLD", "BUY", 100, 1)
        with self.assertRaises(ValueError):
            self.engine.submit(order)

    def test_stats_open_order_count(self):
        self.engine.submit(self.make_order("WHEAT", "SELL", 100, 10))
        self.engine.submit(self.make_order("RICE", "BUY", 50, 5))
        self.assertEqual(self.engine.stats()["open_order_count"], 2)


if __name__ == "__main__":
    unittest.main()

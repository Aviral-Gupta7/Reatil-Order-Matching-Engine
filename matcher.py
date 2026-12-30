import heapq
import itertools
from dataclasses import dataclass, field
from datetime import datetime, timezone

SUPPORTED_SYMBOLS = {"WHEAT", "RICE", "SUGAR", "COTTON", "PULSES"}


@dataclass
class Order:
    id: int
    symbol: str
    side: str
    price: float
    original_quantity: int
    remaining_quantity: int
    status: str = "OPEN"
    sequence: int = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Trade:
    symbol: str
    buy_order_id: int
    sell_order_id: int
    price: float
    quantity: int


class SymbolBook:
    def __init__(self):
        self.bids = []
        self.asks = []

    def push(self, order):
        if order.side == "BUY":
            heapq.heappush(self.bids, (-order.price, order.sequence, order))
        else:
            heapq.heappush(self.asks, (order.price, order.sequence, order))

    def best_bid(self):
        while self.bids and self.bids[0][2].remaining_quantity == 0:
            heapq.heappop(self.bids)
        return self.bids[0][2] if self.bids else None

    def best_ask(self):
        while self.asks and self.asks[0][2].remaining_quantity == 0:
            heapq.heappop(self.asks)
        return self.asks[0][2] if self.asks else None

    def open_order_count(self):
        live_bids = sum(1 for _, _, o in self.bids if o.remaining_quantity > 0)
        live_asks = sum(1 for _, _, o in self.asks if o.remaining_quantity > 0)
        return live_bids + live_asks


class MatchingEngine:
    def __init__(self, symbols=SUPPORTED_SYMBOLS):
        self.books = {symbol: SymbolBook() for symbol in symbols}
        self._sequence_counter = itertools.count(1)
        self.registry = {}

    def next_sequence(self):
        return next(self._sequence_counter)

    def load_resting(self, order):
        self.books[order.symbol].push(order)
        self.registry[order.id] = order

    def submit(self, order):
        if order.symbol not in self.books:
            raise ValueError(f"unsupported symbol: {order.symbol}")

        book = self.books[order.symbol]
        trades = []

        if order.side == "BUY":
            while order.remaining_quantity > 0:
                resting = book.best_ask()
                if resting is None or resting.price > order.price:
                    break
                trades.append(self._execute(order, resting))
        else:
            while order.remaining_quantity > 0:
                resting = book.best_bid()
                if resting is None or resting.price < order.price:
                    break
                trades.append(self._execute(resting, order))

        if order.remaining_quantity > 0:
            order.status = "PARTIAL" if order.remaining_quantity < order.original_quantity else "OPEN"
            book.push(order)
        else:
            order.status = "FILLED"

        if order.id is not None:
            self.registry[order.id] = order

        return trades

    def _execute(self, buy_order, sell_order):
        fill_quantity = min(buy_order.remaining_quantity, sell_order.remaining_quantity)
        fill_price = sell_order.price if sell_order.sequence < buy_order.sequence else buy_order.price

        buy_order.remaining_quantity -= fill_quantity
        sell_order.remaining_quantity -= fill_quantity

        if sell_order.remaining_quantity == 0:
            sell_order.status = "FILLED"
        elif sell_order.remaining_quantity < sell_order.original_quantity:
            sell_order.status = "PARTIAL"

        if buy_order.remaining_quantity == 0:
            buy_order.status = "FILLED"
        elif buy_order.remaining_quantity < buy_order.original_quantity:
            buy_order.status = "PARTIAL"

        return Trade(
            symbol=buy_order.symbol,
            buy_order_id=buy_order.id,
            sell_order_id=sell_order.id,
            price=fill_price,
            quantity=fill_quantity,
        )

    def stats(self):
        open_orders = sum(book.open_order_count() for book in self.books.values())
        return {"open_order_count": open_orders}

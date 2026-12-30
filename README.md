# Retail Order Matching Engine

## Setup

1. `pip install -r requirements.txt`
2. Create a PostgreSQL database and set `DATABASE_URL`, e.g.
   `export DATABASE_URL="postgresql://user:password@localhost:5432/dbname"`
3. Load the schema: `psql $DATABASE_URL -f schema.sql`
4. Run the tests: `python3 -m unittest test_matcher.py -v`
5. Start the API: `python3 app.py`

## Endpoints

- `POST /api/orders` — body: `{"symbol": "WHEAT", "side": "BUY", "price": 25.5, "quantity": 40}`
- `GET /api/orders/<id>`
- `GET /api/stats`

"""Stock and prices of the days since the last weekly load (D146). Made-up products, no Azure needed."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from extract import stock_history  # noqa: E402


def product(id, type="simple", status="publish", stock=5, cost="4.00", price="10.00"):
    cogs = {"total_value": cost}
    return {
        "id": id, "type": type, "status": status, "stock_quantity": stock,
        "cost_of_goods_sold": cogs, "price": price,
    }  # fmt: skip


def variant(id, parent, name, **values):
    return {**product(id, **values), "parent_id": parent, "attributes": [{"option": name}]}


def test_rows_follow_the_rules_of_the_mart():
    products = [
        product(1),
        product(2, status="draft"),
        product(3, cost="0", price=""),
        product(4, type="variable", stock=7),  # the variants share one stock number
        product(5, type="variable", stock=None),  # each variant has its own
    ]
    variations = [
        variant(41, 4, "red", stock=None, cost="2.00"),
        variant(42, 4, "blue", stock=None, cost="4.00"),
        variant(51, 5, "S", stock=1),
        variant(52, 5, "M", stock=0),
        variant(53, 5, "L", stock=9, status="private"),
    ]
    rows = stock_history.rows_of(products, variations, "2027-01-02")
    assert {r["stock_date"] for r in rows} == {"2027-01-02"}
    assert [tuple(r.values())[1:] for r in rows] == [
        (1, 0, None, 5, 4.0, 10.0),
        (3, 0, None, 5, None, None),
        (4, 0, None, 7, 3.0, 10.0),
        (5, 51, "S", 1, 4.0, 10.0),
        (5, 52, "M", 0, 4.0, 10.0),
    ]


def test_a_day_without_files_stays_empty(monkeypatch):
    def read(path):
        if "2027-01-01" in path:
            return None
        return [product(1)] if "products" in path else []

    saved = {}
    monkeypatch.setattr(stock_history, "read_json", read)
    monkeypatch.setattr(stock_history, "save_text", lambda text, path: saved.update({path: text}))
    stock_history.main("2027-01-03", days_back=3)
    rows = json.loads(saved["woocommerce/stock_history/stock_history.json"])
    # The day of the load itself comes from its own files
    assert [r["stock_date"] for r in rows] == ["2026-12-31", "2027-01-02"]

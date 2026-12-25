import pandas as pd
import pytest

from metrics import Period, Shop, between


@pytest.fixture
def shop(mart):
    return Shop(mart)


@pytest.fixture
def year(shop):
    return Period(shop.as_of, 2026)


def test_net_sales_and_margin(shop, year):
    t = shop.totals(year)
    assert t["gross_sales"] == 230  # the failed order does not count
    assert t["returns"] == 50  # the shipping refund does not count
    assert t["net_sales"] == 180
    assert t["gross_margin"] == 40 + 20 - 10 - (50 - 30)
    assert t["margin_pct"] == pytest.approx(30 / 180)
    assert t["return_rate"] == pytest.approx(1 / 4)


def test_refund_counts_in_the_month_of_the_refund(shop):
    assert shop.totals(Period(shop.as_of, 2026, month=11))["net_sales"] == 50
    assert shop.totals(Period(shop.as_of, 2026, month=12))["net_sales"] == 30


def test_contribution_counts_charged_fees_and_names_missing_invoices(shop, year):
    c = shop.contribution(year)
    assert c["fees"] == 7.5  # not the fee of the failed order
    assert c["contribution"] == pytest.approx(30 - 7.5 - 11 - 20)
    assert [d.month for d in c["no_invoice"]] == [12]


def test_running_month_is_compared_with_the_same_days(shop, year):
    now, before, name, previous = year.month_vs_previous()
    assert (name, previous) == ("Dec", "1-19 Nov")
    assert shop.totals(before)["net_sales"] == 50
    assert Period(shop.as_of, 2026, month=11).month_vs_previous()[3] == "Oct"


def test_customer_groups_add_up(shop):
    s = shop.customer_status(shop.as_of)
    assert s == {"New": 0, "Returning": 1, "Other active": 1, "Inactive": 0, "Total": 2}
    assert shop.repeat_rate() == (1, 2)


def test_ads_leave_out_refunded_orders(shop, year):
    ads = shop.ad_result(year)
    assert (ads["orders"], ads["sales"], ads["roas"]) == (1, 80, 4)


def test_google_position_is_weighted_and_web_only(shop, year):
    g = shop.google(year)
    assert (g["clicks"], g["impressions"], g["position"]) == (3, 40, 12.5)


def test_no_data_gives_zero_not_an_error(shop):
    t = shop.totals(between("2025-01-01", "2025-01-31"))
    assert t["net_sales"] == 0 and t["orders"] == 0


def test_stock_value_reorder_and_slow_products(shop):
    df = shop.stock_today().set_index("product_key")
    assert df["sold"].to_dict() == {10: 1, 11: 0, 12: 0}  # the returned unit is no demand
    assert df["reorder"].to_dict() == {10: True, 11: False, 12: False}
    assert (df.loc[10, "order_units"], df.loc[10, "order_value"]) == (1, 60)
    assert df.loc[10, "margin_pct"] == pytest.approx(0.4)
    assert df["idle"].to_dict() == {10: False, 11: False, 12: True}  # 11 just came back
    s = shop.stock_totals()
    assert (s["value"], s["units"], s["sold_out"], s["idle_value"]) == (90, 4, 1, 60)
    assert s["months"] == pytest.approx(90 / (90 / 3))


def test_stock_history_uses_the_first_known_cost(shop):
    assert shop.stock.groupby("date")["value"].sum().tolist() == [140, 90]
    added = shop.stock_added()
    assert added[["product_key", "units", "value"]].values.tolist() == [[11, 1, 30]]


def test_products_below_cost_are_not_ordered(mart):
    mart["fact_stock_daily"]["price"] = 50.0
    s = Shop(mart).stock_totals()
    assert (s["low"], s["order_products"], s["order_value"]) == (1, 0, 0)


@pytest.fixture
def with_variants(mart):
    """Product 12 comes in two sizes, recorded from the second day on; one S was sold."""
    stock = mart["fact_stock_daily"]
    last = stock["date"].max()
    stock = stock[stock["product_key"] != 12]
    sizes = [(last, 12, 121, "S", 0, 20.0, 47.6), (last, 12, 122, "M", 3, 20.0, 47.6)]
    columns = [
        "date", "product_key", "variation_key", "variant", "stock_quantity", "unit_cost", "price",
    ]  # fmt: skip
    mart["fact_stock_daily"] = pd.concat([stock, pd.DataFrame(sizes, columns=columns)])
    items = mart["fact_order_items"]
    items.loc[items["order_id"] == 3, ["product_key", "variation_key"]] = [12, 121]
    return Shop(mart)


def test_variants_have_their_own_stock_and_sales(with_variants):
    df = with_variants.stock_today().set_index("product_name")
    assert df["sold"].to_dict() == {"Pot <b>": 0, "Candle": 0, "Umbrella (S)": 1, "Umbrella (M)": 0}
    assert df["reorder"].to_dict()["Umbrella (S)"] and df["idle"].to_dict()["Umbrella (M)"]
    assert with_variants.stock_totals()["value"] == 30 + 60


def test_first_day_of_variants_is_no_delivery(with_variants):
    assert with_variants.stock_added()["product_name"].tolist() == ["Candle"]


def test_shared_stock_counts_the_sales_of_all_variants(mart):
    items = mart["fact_order_items"]
    items.loc[items["order_id"] == 3, "variation_key"] = 101
    df = Shop(mart).stock_today().set_index("product_key")
    assert df.loc[10, "sold"] == 1

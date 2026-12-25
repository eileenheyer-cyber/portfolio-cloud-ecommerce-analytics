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

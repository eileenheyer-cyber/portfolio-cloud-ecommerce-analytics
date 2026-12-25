"""A tiny made-up shop, so the tests run without the database (and without real figures)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
D = pd.Timestamp


@pytest.fixture
def mart():
    loaded = D("2026-12-19 03:10")
    orders = pd.DataFrame(
        [
            # id, date, customer, channel, status, sale, valid, order no., net, fee
            (1, "2026-03-10", 1, 1, "completed", True, True, 1, 100.0, 3.0),
            (2, "2026-11-05", 2, 3, "refunded", True, True, 1, 50.0, 2.0),
            (3, "2026-12-01", 1, 3, "completed", True, True, 2, 80.0, 2.5),
            (4, "2026-12-02", 3, 1, "failed", False, False, None, 40.0, 1.0),
        ],
        columns=[
            "order_id", "order_date", "customer_key", "channel_key", "status", "is_sale",
            "is_valid_order", "customer_order_number", "net_revenue", "payment_fee",
        ],
    )  # fmt: skip
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    orders["loaded_at"] = loaded
    items = orders[
        ["order_id", "order_date", "customer_key", "channel_key", "is_sale", "net_revenue"]
    ].copy()
    items["product_key"] = [10, 11, 10, 11]
    items["variation_key"] = 0
    items["quantity"] = [2, 1, 1, 1]
    items["is_shipped"] = items["is_sale"]
    items["cogs_net"] = [60.0, 30.0, 90.0, 20.0]
    items["gross_margin"] = items["net_revenue"] - items["cogs_net"]
    refund = {
        "order_id": 2, "refund_date": D("2026-12-03"), "customer_key": 2, "channel_key": 3,
        "product_key": 11, "variation_key": 0, "line_type": "product", "is_revenue_deduction": True, "is_return": True,
        "quantity": 1, "net_refund": 50.0, "cogs_net": 30.0,
    }  # fmt: skip
    shipping = {
        **refund,
        "line_type": "shipping",
        "product_key": -1,
        "quantity": 0,
        "net_refund": 4.0,
        "cogs_net": None,
    }
    days = pd.to_datetime(["2026-03-10", "2026-11-05", "2026-12-01"])
    return {
        "fact_orders": orders,
        "fact_order_items": items,
        "fact_refunds": pd.DataFrame([refund, shipping]),
        "dim_channel": pd.DataFrame(
            {
                "channel_key": [-1, 1, 3],
                "channel": ["Unassigned", "Direct", "Paid Search"],
                "is_paid": [False, False, True],
            }
        ),
        "dim_product": pd.DataFrame(
            {
                "product_key": [10, 11, 12],
                "product_name": ["Pot <b>", "Candle", "Umbrella"],
                "brand": ["A", None, "C"],
                "main_category": ["Kitchen", "Scents", "Scents"],
                "is_in_shop": True,
                "created_date": D("2026-01-01").date(),
            }
        ),
        "dim_campaign": pd.DataFrame({"campaign_key": [7], "campaign_name": ["Test"]}),
        "fact_ad_spend_daily": pd.DataFrame(
            {
                "date": [D("2026-12-01")],
                "campaign_key": 7,
                "ad_cost": 20.0,
                "ad_clicks": 10,
                "ad_impressions": 500,
            }
        ),
        "fact_shipping_monthly": pd.DataFrame(
            {
                "month": pd.to_datetime(["2026-03-01", "2026-11-01", "2026-12-01"]),
                "shop_paid_shipping_net": [5.0, 6.0, None],
            }
        ),
        "fact_web_daily": pd.DataFrame(
            {
                "date": days,
                "channel_key": [1, 3, 3],
                "sessions": [10, 20, 30],
                "engaged_sessions": 5,
                "new_users": 4,
            }
        ),
        "fact_search_daily": pd.DataFrame(
            {
                "date": days,
                "search_type": ["web", "web", "image"],
                "clicks": [1, 2, 9],
                "impressions": [10, 30, 99],
                "weighted_position": [50.0, 450.0, 9.0],
            }
        ),
        "fact_landing_page_daily": pd.DataFrame(
            {
                "date": days,
                "landing_page": ["/", "/a", "/wp-login"],
                "is_shop_page": [True, True, False],
                "sessions": [5, 6, 7],
                "sales_orders": [1, 0, 0],
            }
        ),
        "fact_funnel_daily": pd.DataFrame(
            {
                "date": D("2026-12-01"),
                "channel_key": 3,
                "funnel_step_key": [1, 2, 3, 4],
                "step_count": [30, 6, 3, 1],
            }
        ),
        # 10: sold out after its sale; 11: only sold and returned, back in stock; 12: slow, cost entered late
        "fact_stock_daily": pd.DataFrame(
            [
                ("2026-11-30", 10, 1, 60.0, 119.0),
                ("2026-11-30", 11, 0, 30.0, 59.5),
                ("2026-11-30", 12, 4, None, 35.7),
                ("2026-12-19", 10, 0, 60.0, 119.0),
                ("2026-12-19", 11, 1, 30.0, 59.5),
                ("2026-12-19", 12, 3, 20.0, 35.7),
            ],
            columns=["date", "product_key", "stock_quantity", "unit_cost", "price"],
        ).assign(date=lambda d: pd.to_datetime(d["date"]), variation_key=0, variant=None),
        "fact_email_campaigns": pd.DataFrame(
            {
                "campaign": ["x-mas"],
                "send_date": [D("2026-12-05")],
                "sent": [20.0],
                "tracked": [10.0],
                "clicked": [2.0],
                "sessions": [3],
                "sales_orders": [1],
                "net_revenue": [80.0],
            }
        ),
    }

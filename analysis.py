"""Clean a KAMP order export and summarize one livestream."""

from decimal import Decimal

import pandas as pd

ZONE = "America/New_York"
ORDER_FIELDS = (
    "order_id", "timestamp", "buyer_id", "product_id", "product_name",
    "qty", "unit_price", "discount", "status",
)


def read_orders(source):
    rows = pd.read_csv(source, dtype="string", keep_default_na=False, encoding="utf-8-sig")
    rows.columns = rows.columns.str.strip()
    missing = [column for column in ORDER_FIELDS if column not in rows]
    if missing:
        raise ValueError("Missing CSV columns: " + ", ".join(missing))
    return rows.loc[:, list(ORDER_FIELDS)].copy()


def money_cents(values):
    numbers = values.str.removeprefix("$").str.strip()
    numbers = numbers.where(numbers.str.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?"))
    return numbers.map(lambda value: int(Decimal(value) * 100), na_action="ignore").astype("Int64")


def clean_orders(rows):
    exclusions = {}

    def exclude(reason, mask):
        nonlocal rows
        mask = mask.fillna(False)
        exclusions[reason] = int(mask.sum())
        rows = rows.loc[~mask].copy()

    exclude("Exact duplicate", rows.duplicated())
    rows = rows.apply(lambda column: column.str.strip())
    rows["status"] = rows["status"].str.lower()
    exclude("Duplicate after trimming and normalizing status", rows.duplicated())
    exclude("Test order", rows["order_id"].str.fullmatch(r"(?i)(?:ko-)?test.*")
            | rows["product_name"].str.match(r"(?i)^test order\b"))
    exclude("Missing order ID", rows["order_id"].eq(""))
    # A repeated order ID with differing fields has no reliable canonical record.
    exclude("Conflicting order ID", rows["order_id"].duplicated(keep=False))
    exclude("Cancelled", rows["status"].isin(["cancelled", "canceled"]))
    exclude("Refunded", rows["status"].eq("refunded"))
    exclude("Other or missing status", rows["status"].ne("completed"))
    exclude("Missing product ID or name", rows["product_id"].eq("") | rows["product_name"].eq(""))

    timestamp = rows["timestamp"]
    has_offset = timestamp.str.contains(r"(?:Z|[+-][0-9]{2}:?[0-9]{2})$")
    iso_time = pd.to_datetime(timestamp.where(has_offset), format="ISO8601", utc=True, errors="coerce")
    local_time = pd.to_datetime(timestamp.where(~has_offset), format="%m/%d/%Y %I:%M %p", errors="coerce")
    local_time = local_time.dt.tz_localize(ZONE, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    rows["ordered_at"] = iso_time.fillna(local_time)
    exclude("Invalid or ambiguous timestamp", rows["ordered_at"].isna())

    quantity = rows["qty"].where(rows["qty"].str.fullmatch(r"[0-9]{1,6}"))
    rows["units"] = pd.to_numeric(quantity).astype("Int64")
    exclude("Missing or invalid quantity", rows["units"].isna() | rows["units"].le(0))
    price = money_cents(rows["unit_price"])
    discount = money_cents(rows["discount"])
    rows["gmv_cents"] = price * rows["units"] - discount
    exclude("Invalid price or discount", rows["gmv_cents"].isna() | rows["gmv_cents"].lt(0))
    return rows, exclusions


def summarize(orders, start, blocks):
    """Use [start, end) windows and include every 10-minute block."""
    start = start.tz_convert("UTC")
    end = start + pd.Timedelta(minutes=10 * blocks)
    selected = orders.loc[orders["ordered_at"].ge(start) & orders["ordered_at"].lt(end)].copy()
    selected["block"] = (selected["ordered_at"] - start) // pd.Timedelta(minutes=10)

    intervals = (
        selected.groupby("block")
        .agg(orders=("order_id", "size"), units=("units", "sum"), gmv_cents=("gmv_cents", "sum"))
        .reindex(range(blocks), fill_value=0)
    )
    products = (
        selected.sort_values("ordered_at", kind="stable").groupby("product_id", as_index=False)
        .agg(product=("product_name", "last"), orders=("order_id", "size"),
             units=("units", "sum"), gmv_cents=("gmv_cents", "sum"))
        .sort_values(["gmv_cents", "product_id"], ascending=[False, True], ignore_index=True)
    )
    return selected, intervals, products

from pathlib import Path

import pandas as pd
import streamlit as st

from analysis import ZONE, clean_orders, read_orders, summarize


SAMPLE = Path(__file__).with_name("kamp-live-orders-sample.csv")
STYLES = Path(__file__).with_name("dashboard.css")
STREAM_START = pd.Timestamp("2026-11-14 19:00", tz=ZONE)
STREAM_BLOCKS = 18


def show_cleaning(total, exclusions, included, outside_window=0):
    with st.expander(f"Data cleaning · {included:,} of {total:,} rows included"):
        counts = {**exclusions, "Outside stream window": outside_window}
        report = pd.DataFrame(
            [(reason, count) for reason, count in counts.items() if count],
            columns=["Reason", "Rows"],
        )
        if report.empty:
            st.write("All rows were included.")
        else:
            st.table(report, hide_index=True, border="horizontal")
        st.caption(
            "Each excluded row is counted once. The app trims whitespace, matches status "
            "regardless of capitalization, accepts a leading dollar sign, and reads "
            "timestamps like 11/14/2026 08:47 PM as Eastern time."
        )


def show_next_stream(selected, intervals, products):
    leaders = products.head(3).set_index("product_id", drop=False)
    slowest = int(intervals["gmv_cents"].idxmin())
    blocks = list(intervals.index)

    with st.container(key="next-stream"):
        st.header(":material/bolt: Try this next stream")
        recommendation = st.container()
        product_control, window_control = st.columns(2)
        product_id = product_control.selectbox(
            "Product to demo", list(leaders.index),
            format_func=lambda value: leaders.at[value, "product"],
        )
        block = window_control.selectbox(
            "Demo window", blocks, index=blocks.index(slowest),
            format_func=lambda value: f"Minutes {value * 10}–{(value + 1) * 10}",
        )
        product = leaders.loc[product_id]
        product_name = product["product"]
        minutes = f"{block * 10}–{(block + 1) * 10}"
        stream_gmv = f"${product['gmv_cents'] / 100:,.2f}"
        block_gmv = f"${intervals.at[block, 'gmv_cents'] / 100:,.2f}"
        product_orders = int((selected["block"].eq(block) & selected["product_id"].eq(product_id)).sum())
        action = f"Demo the {product_name} during minutes {minutes}."

        if product_id == leaders.index[0] and block == slowest:
            reason = f"It led the stream with {stream_gmv} in GMV. This was the lowest-GMV block at {block_gmv}."
        else:
            reason = f"{product_name} earned {stream_gmv} across the stream. This block brought in {block_gmv} overall."

        recommendation.subheader(action)
        recommendation.write(reason)

        st.caption("Sample baseline for this window")
        block_metric, product_metric = st.columns(2)
        block_metric.metric("Total block GMV", block_gmv)
        product_metric.metric("Orders for this product", f"{product_orders:,}")

        cue_card = (
            f"KAMP Live Recap | Next-stream cue\n\n{action}\n{reason}\n\n"
            f"Sample baseline\nTotal block GMV: {block_gmv}\n"
            f"Orders for {product_name}: {product_orders:,}\n\n"
            "After the stream, compare those two figures for the same 10-minute window.\n"
        )
        st.download_button(
            "Download host cue card", cue_card, file_name="kamp-host-cue.txt",
            mime="text/plain", icon=":material/download:", on_click="ignore",
        )


def main():
    st.set_page_config(page_title="KAMP Live Recap", layout="wide")
    st.html(STYLES)
    try:
        raw = read_orders(SAMPLE)
    except (ValueError, OSError) as error:
        st.error(f"Could not read the orders CSV. {error}")
        return

    orders, exclusions = clean_orders(raw)
    if orders.empty:
        st.warning("This file has no completed orders with usable sales data.")
        show_cleaning(len(raw), exclusions, 0)
        return

    selected, intervals, products = summarize(orders, STREAM_START, STREAM_BLOCKS)
    gmv_cents = int(intervals["gmv_cents"].sum())
    gmv, count, aov = st.container(key="summary").columns(3)
    gmv.metric("Total GMV", f"${gmv_cents / 100:,.2f}")
    count.metric("Valid orders", f"{len(selected):,}")
    aov.metric("Average order value", f"${gmv_cents / 100 / len(selected):,.2f}" if len(selected) else "—")
    st.caption("GMV is quantity × unit price minus the discount applied once per order.")

    st.subheader(":material/schedule: GMV by 10-minute interval")
    interval_display = pd.DataFrame({
        "Stream minute": [f"{i * 10}–{(i + 1) * 10}" for i in intervals.index],
        "Starts (ET)": [
            (STREAM_START + pd.Timedelta(minutes=i * 10)).strftime("%H:%M") for i in intervals.index
        ],
        "Valid orders": intervals["orders"],
        "Units sold": intervals["units"],
        "GMV": intervals["gmv_cents"].map(lambda cents: f"${cents / 100:,.2f}"),
    })
    st.container(key="interval-table").table(interval_display, hide_index=True, border="horizontal", height="content")

    if selected.empty:
        st.info("No valid orders fall inside the sample stream window.")
    else:
        st.subheader(":material/bar_chart: Top 3 products by GMV")
        leaders = products.head(3)
        st.container(key="product-table").table(
            pd.DataFrame({
                "Rank": leaders.index + 1,
                "Product": leaders["product"],
                "Orders": leaders["orders"],
                "Units": leaders["units"],
                "GMV": leaders["gmv_cents"].map(lambda cents: f"${cents / 100:,.2f}"),
            }),
            hide_index=True, border="horizontal",
        )

    show_cleaning(len(raw), exclusions, len(selected), len(orders) - len(selected))

    if not products.empty:
        show_next_stream(selected, intervals, products)


if __name__ == "__main__":
    main()

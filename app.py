"""Streamlit interface for Pocket Money Manager.  Run:  streamlit run app.py"""
from datetime import date

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

import core

st.set_page_config(page_title="Pocket Money Manager", page_icon="💰", layout="wide")

if "records" not in st.session_state:
    st.session_state.records = core.load_records()
records = st.session_state.records


def persist():
    core.save_records(st.session_state.records)


st.title("💰 Pocket Money Manager")
st.caption("DataSpark Challenge · Project #14")

# ---- Sidebar: quick balance + navigation ----
rec, spent, bal = core.balance(records)
with st.sidebar:
    st.header("Balance")
    st.metric("Current balance", f"₹{bal:,.2f}")
    st.metric("Received", f"₹{rec:,.2f}")
    st.metric("Spent", f"₹{spent:,.2f}")
    page = st.radio("Menu", ["Add Entry", "Records & Search", "Summary & Charts", "Import / Export"])
    if bal < 0:
        st.error("⚠️ You have overspent!")
    elif rec and spent > 0.8 * rec:
        st.warning("⚠️ Spending is above 80% of income.")

# ---- Add Entry ----
if page == "Add Entry":
    st.subheader("Log money received or spent")
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))
    with st.form("add_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        entry_date = c1.date_input("Date", value=date.today(), max_value=date.today())
        entry_type = c2.radio("Type", core.TYPES, horizontal=True)
        c3, c4 = st.columns(2)
        category = c3.selectbox("Category", core.CATEGORIES)
        amount = c4.number_input("Amount (₹)", min_value=0.0, max_value=float(core.MAX_AMOUNT),
                                 step=10.0, format="%.2f")
        note = st.text_input("Note (optional)", max_chars=100)
        submitted = st.form_submit_button("Add entry")
    if submitted:
        ok, msg = core.add_record(records, entry_date.isoformat(), entry_type, category, amount, note)
        if ok:
            persist()
            st.session_state.flash = msg
            st.rerun()
        else:
            st.error(msg)

# ---- Records & Search ----
elif page == "Records & Search":
    st.subheader("Browse and search records")
    c1, c2, c3 = st.columns([2, 1, 1])
    kw = c1.text_input("Keyword (category or note)")
    cat = c2.selectbox("Category", ["All"] + core.CATEGORIES)
    typ = c3.selectbox("Type", ["All"] + core.TYPES)
    results = core.search(records, kw, cat, typ)
    st.write(f"{len(results)} record(s) found")
    if results:
        df = pd.DataFrame(results).sort_values("date", ascending=False).reset_index(drop=True)
        st.dataframe(df, use_container_width=True, hide_index=True)
        with st.expander("Delete an entry"):
            idx = st.number_input("Row number to delete (from table above, starting at 0)",
                                  min_value=0, max_value=len(df) - 1, step=1)
            if st.button("Delete selected row"):
                target = df.iloc[int(idx)].to_dict()
                for i, r in enumerate(records):
                    if all(r.get(k) == target.get(k) for k in ("date", "type", "category", "amount", "note")):
                        records.pop(i)
                        persist()
                        break
                st.success("Entry deleted. Switch tabs or search again to refresh.")

# ---- Summary & Charts ----
elif page == "Summary & Charts":
    st.subheader("Executive summary")
    if not records:
        st.info("No data yet. Add entries first.")
    else:
        s = core.summary(records)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Entries", s["entries"])
        c2.metric("Avg. spend", f"₹{s['avg_spent']:,.2f}")
        c3.metric("Top category", s["top_category"])
        c4.metric("Status", s["status"].split(":")[0])

        left, right = st.columns(2)
        with left:
            if s["by_category"]:
                fig, ax = plt.subplots()
                ax.pie(s["by_category"].values(), labels=s["by_category"].keys(), autopct="%1.0f%%")
                ax.set_title("Spending by category")
                st.pyplot(fig)
        with right:
            trend = core.monthly_trend(records)
            fig2, ax2 = plt.subplots()
            months = list(trend.keys())
            ax2.plot(months, [trend[m]["Received"] for m in months], marker="o", label="Received")
            ax2.plot(months, [trend[m]["Spent"] for m in months], marker="o", label="Spent")
            ax2.set_title("Monthly trend")
            ax2.legend()
            plt.setp(ax2.get_xticklabels(), rotation=45)
            st.pyplot(fig2)

# ---- Import / Export ----
else:
    st.subheader("Bulk import")
    up = st.file_uploader("Upload CSV (date,type,category,amount,note)", type="csv")
    if up and st.button("Import file"):
        added, errors = core.import_csv(records, up)
        persist()
        st.success(f"Imported {added} row(s).")
        if errors:
            st.error(f"{len(errors)} row(s) skipped:")
            st.code("\n".join(errors))
    st.subheader("Export")
    c1, c2 = st.columns(2)
    c1.download_button("Download CSV", core.export_csv_text(records), "pocket_money.csv", "text/csv")
    c2.download_button("Download Markdown report", core.export_markdown(records),
                       "report.md", "text/markdown")

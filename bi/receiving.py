"""Local Streamlit client for the native Monday receiving dashboard."""
import os
import subprocess
import streamlit as st
from cube import read, reconcile, rank, BY_SHORT, BY_RATE

st.set_page_config(page_title="CrunchCo · Receiving", layout="wide")
container = os.environ.get("IRIS_CONTAINER", "").strip()
heading, controls = st.columns([4, 1])
heading.title("Monday receiving")
refresh = controls.button("Refresh pivots" if container else "Reload capture", width="stretch")

if refresh or st.session_state.get("source") != container:
    st.session_state.pop("source", None)
    try:
        result = read(container)
        records, observations = reconcile(result)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
        st.error("Cannot verify the receiving pivots. Check the SC installation, the container "
                 "name and the cube refresh. No supplier ranking is shown.")
        st.stop()
    st.session_state.update(source=container, records=records, observations=observations,
                            cutoff=result["asOf"])

rows = st.session_state.records
weather = st.session_state.observations
source = "Live IRIS BI · SC" if container else "Recorded IRIS BI run"
heading.caption(f"{source}　/　Orders due through {st.session_state.cutoff}　/　LOC-WARE-001")
due = sum(row["Due"] for row in rows)
timely = sum(row["On time"] for row in rows)
late = sum(row["Late"] for row in rows)
short = sum(row["Short"] for row in rows)
for slot, label, number in zip(st.columns(4),
        ["Orders due", "On time in full", "Late, now complete", "Still short"],
        [f"{due:,}", f"{timely:,} · {100 * timely / due:.2f}%", f"{late:,}", f"{short:,}"]):
    slot.metric(label, number, border=True)

left, right = st.columns([1.9, 1], gap="large")
with left:
    st.subheader("Supplier call list")
    mode = st.radio("Sort suppliers by", [BY_SHORT, BY_RATE], horizontal=True)
    ordered = rank(rows, mode)
    top = ordered[0]
    if mode == BY_SHORT:
        if top["Short"]:
            same = [r for r in ordered if r["Short"] == top["Short"]]
            if len(same) > 1:
                st.write(f"{len(same)} suppliers have {top['Short']} incomplete orders each. "
                         f"Start with {top['Supplier']} ({top['OTIF %']:.2f}% OTIF), "
                         f"then {same[1]['Supplier']} ({same[1]['OTIF %']:.2f}%).")
            else:
                st.write(f"Start with {top['Supplier']}. Ask for delivery dates for "
                         f"{top['Short']} incomplete orders.")
        else:
            st.write("No open shortages. Review on-time performance instead.")
    else:
        st.write(f"{top['Supplier']} met {top['On time']} of {top['Due']} deadlines in full. "
                 f"Review the causes of its {top['Late']} late deliveries and follow up on "
                 f"{top['Short']} open orders separately.")
    priority = ["Short", "OTIF %"] if mode == BY_SHORT else ["OTIF %", "Short"]
    st.dataframe(ordered, hide_index=True,
                 column_order=["Supplier", *priority, "Late", "On time", "Due"],
                 column_config={"OTIF %": st.column_config.ProgressColumn(
        "OTIF", format="%.2f%%", min_value=0, max_value=100, width="small")})
    st.caption("OTIF means delivered on time in full. Ties on open shortages are sorted "
               "by lower OTIF first, then by supplier name.")

with right:
    st.subheader("Supplier breakdown")
    name = st.selectbox("Inspect a supplier", [r["Supplier"] for r in ordered], key=mode)
    supplier = next(r for r in rows if r["Supplier"] == name)
    st.write(f"{supplier['Due']} orders due · {supplier['OTIF %']:.2f}% on time in full")
    for key, caption in (("On time", "On time in full"), ("Late", "Completed late"),
                         ("Short", "Still short")):
        st.progress(supplier[key] / supplier["Due"], text=f"{caption}　{supplier[key]:,}")
    st.subheader("Outdoor humidity")
    if weather:
        stamp, rh = weather[-1]
        st.write(f"**{rh:g}% RH** · {stamp[:10]} {stamp[11:16]} UTC")
        if rh >= 85:
            st.warning("Check the humidity incident before releasing stock.")
        elif rh > 75:
            st.write("Between the alert and recovery limits. Check the previous incident state.")
        else:
            st.write("At or below the 75% recovery threshold.")
        st.caption("Separate weather observation. Check the timestamp before acting.")
    else:
        st.write("No observation in the weather pivot.")

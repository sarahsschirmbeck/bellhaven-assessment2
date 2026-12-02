import streamlit as st
import json
import requests
from datetime import datetime

API_BASE = "https://analyst-assessment-production.up.railway.app/api/v1"
TOKEN = "bh_fjiH0NosNeunhXbUgsbsaw"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
BELLHAVEN_PARENT_ID = "0015QAPLGS3FVYEEEM"

st.set_page_config(page_title="Bellhaven Review", layout="wide")
st.title("Bellhaven CRM Review")

try:
    with open("matches.json") as f:
        matches = json.load(f)
except FileNotFoundError:
    st.error("matches.json not found. Run match.py first.")
    st.stop()

try:
    with open("decisions.json") as f:
        decisions = json.load(f)
except FileNotFoundError:
    decisions = {}

def save_decisions():
    with open("decisions.json", "w") as f:
        json.dump(decisions, f, indent=2)

def update_account(account_id, payload):
    return requests.patch(f"{API_BASE}/accounts/{account_id}", headers=HEADERS, json=payload)

def create_account(payload):
    return requests.post(f"{API_BASE}/accounts", headers=HEADERS, json=payload)

def today_note(prefix):
    return f"{prefix} | {datetime.now().strftime('%Y-%m-%d')} | source: website scraper"

approved = sum(1 for v in decisions.values() if "Rejected" not in v)
rejected = sum(1 for v in decisions.values() if "Rejected" in v)
pending_count = len([m for m in matches if m["community"]["name"] not in decisions])

col1, col2, col3 = st.columns(3)
col1.metric("Pending", pending_count)
col2.metric("Approved", approved)
col3.metric("Rejected", rejected)
st.divider()

tab_pending, tab_reviewed = st.tabs(["Pending Review", "Already Reviewed"])

def render_item(m, i, is_pending=True):
    comm = m["community"]
    acc = m.get("match")
    key = comm["name"]
    already_decided = key in decisions

    if m["status"] == "NO MATCH" or not acc:
        proposed = "Create new account under Bellhaven"
    else:
        needs_parent = acc.get("parent_id") != BELLHAVEN_PARENT_ID
        rev = acc.get("lifetime_revenue", 0) or 0
        ar = acc.get("outstanding_ar", 0) or 0
        if needs_parent and rev > 0 and ar > 0:
            proposed = "CHOW: create new account + link old account"
        elif needs_parent:
            proposed = "Update fields + re-parent to Bellhaven"
        else:
            proposed = "Update differing fields"

    with st.expander(
        f"{comm['name']}  —  {m['status']}  (score {m['score']})" + (" ✓" if already_decided else ""),
        expanded=is_pending and m["status"] != "CONFIDENT"
    ):
        st.info(f"**Proposed action:** {proposed}")

        st.subheader("Field Comparison")

        def highlight(label, website_val, crm_val, will_change):
            if will_change:
                st.markdown(
                    f"**{label}:** <span style='background-color:#3d3416; color:#ffe082; padding:2px 6px; border-radius:3px; border:1px solid #c9a227;'>{website_val}</span> ← will update (was: {crm_val or 'empty'})",
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f"**{label}:** {website_val or crm_val or '—'} <span style='color:#6c757d;'>(no change)</span>",
                    unsafe_allow_html=True
                )

        city = comm.get("city_state", "").split(",")[0].strip()
        state = comm.get("city_state", "").split(",")[-1].strip()[:2] if "," in comm.get("city_state", "") else ""

        highlight("Name", comm.get("name"), acc.get("name") if acc else None, bool(acc and comm.get("name") != acc.get("name")))
        highlight("Street", comm.get("street"), acc.get("billing_street") if acc else None, bool(acc and comm.get("street") and comm.get("street") != acc.get("billing_street")))
        highlight("City", city, acc.get("billing_city") if acc else None, bool(acc and city != acc.get("billing_city")))
        highlight("State", state, acc.get("billing_state") if acc else None, bool(acc and state != acc.get("billing_state")))
        highlight("Zip", comm.get("zip"), acc.get("billing_zip") if acc else None, bool(acc and comm.get("zip") and comm.get("zip") != acc.get("billing_zip")))
        highlight("Care Type", comm.get("care_offerings"), acc.get("care_type") if acc else None, bool(acc and comm.get("care_offerings") != acc.get("care_type")))

        if acc:
            parent_change = acc.get("parent_id") != BELLHAVEN_PARENT_ID
            highlight("Parent", "Bellhaven Senior Living", acc.get("parent_name"), parent_change)
            st.write(f"**Revenue:** {acc.get('lifetime_revenue', 0)} | **AR:** {acc.get('outstanding_ar', 0)} | **Status:** {acc.get('status')}")
            if (acc.get("lifetime_revenue", 0) or 0) > 0 and (acc.get("outstanding_ar", 0) or 0) > 0:
                st.warning("Has revenue + AR → CHOW rule applies if parent changes")
        else:
            st.write("**No existing CRM account** — will create new")

        if already_decided:
            st.success(f"Decided: {decisions[key]}")
        elif is_pending:
            col_a, col_b, col_c = st.columns(3)
            if col_a.button("Approve", key=f"approve_{i}"):
                action = ""
                base_fields = {
                    "name": comm["name"],
                    "billing_street": comm.get("street", ""),
                    "billing_city": city,
                    "billing_state": state,
                    "billing_zip": comm.get("zip", ""),
                    "care_type": comm.get("care_offerings", ""),
                }

                if m["status"] == "NO MATCH" or not acc:
                    payload = {**base_fields, "parent_id": BELLHAVEN_PARENT_ID, "status": "Active", "note": today_note("Created from website")}
                    resp = create_account(payload)
                    if resp.status_code in (200, 201):
                        action = f"Created new account {resp.json().get('account_id')}"
                        st.success(action)
                    else:
                        st.error(f"Create failed: {resp.text}")
                        action = "Create failed"
                else:
                    needs_parent = acc.get("parent_id") != BELLHAVEN_PARENT_ID
                    rev = acc.get("lifetime_revenue", 0) or 0
                    ar = acc.get("outstanding_ar", 0) or 0
                    chow = needs_parent and rev > 0 and ar > 0

                    if chow:
                        new_payload = {**base_fields, "parent_id": BELLHAVEN_PARENT_ID, "status": "Active", "note": today_note("CHOW new account")}
                        create_resp = create_account(new_payload)
                        if create_resp.status_code in (200, 201):
                            new_id = create_resp.json().get("account_id")
                            update_account(acc["account_id"], {"chow_current_account": new_id, "note": today_note(f"CHOW linked to {new_id}")})
                            action = f"CHOW completed: new {new_id}"
                            st.success(action)
                        else:
                            st.error(f"CHOW create failed: {create_resp.text}")
                            action = "CHOW failed"
                    else:
                        payload = {**base_fields, "note": today_note("Updated from website match")}
                        if needs_parent:
                            payload["parent_id"] = BELLHAVEN_PARENT_ID
                        resp = update_account(acc["account_id"], payload)
                        if resp.status_code == 200:
                            action = "Updated fields" + (" + re-parented" if needs_parent else "")
                            st.success(action)
                        else:
                            st.error(f"Update failed: {resp.text}")
                            action = "Update failed"

                if action and "failed" not in action.lower():
                    decisions[key] = action
                    save_decisions()
                    st.rerun()

            if col_b.button("Reject", key=f"reject_{i}"):
                decisions[key] = "Rejected"
                save_decisions()
                st.rerun()

            if acc and col_c.button("Mark Inactive", key=f"inactive_{i}"):
                resp = update_account(acc["account_id"], {"status": "Inactive", "note": today_note("Marked inactive - no longer on website")})
                if resp.status_code == 200:
                    decisions[key] = "Marked Inactive"
                    save_decisions()
                    st.rerun()
                else:
                    st.error("Failed to mark inactive")

with tab_pending:
    pending = [m for m in matches if m["community"]["name"] not in decisions]
    st.write(f"{len(pending)} items waiting for review")
    for i, m in enumerate(pending):
        render_item(m, i, is_pending=True)

with tab_reviewed:
    reviewed = [m for m in matches if m["community"]["name"] in decisions]
    st.write(f"{len(reviewed)} items already decided")
    for i, m in enumerate(reviewed):
        render_item(m, i + 1000, is_pending=False)
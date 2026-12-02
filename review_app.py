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

# Summary metrics
approved = sum(1 for v in decisions.values() if "Rejected" not in v)
rejected = sum(1 for v in decisions.values() if "Rejected" in v)
pending = len(matches) - len(decisions)

col1, col2, col3 = st.columns(3)
col1.metric("Approved", approved)
col2.metric("Rejected", rejected)
col3.metric("Pending", pending)

st.divider()

status_filter = st.selectbox("Show", ["All", "CONFIDENT", "REVIEW", "NO MATCH"])
filtered = matches if status_filter == "All" else [m for m in matches if m["status"] == status_filter]
st.write(f"Showing {len(filtered)} items")

for i, m in enumerate(filtered):
    comm = m["community"]
    acc = m.get("match")
    key = comm["name"]
    already_decided = key in decisions

    # Determine proposed action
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
            proposed = "Update name, address, and care type"

    with st.expander(
        f"{comm['name']}  —  {m['status']}  (score {m['score']})" + (" ✓" if already_decided else ""),
        expanded=(m["status"] != "CONFIDENT" and not already_decided)
    ):
        st.info(f"**Proposed action:** {proposed}")

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Website")
            st.write(f"**Name:** {comm['name']}")
            st.write(f"**Location:** {comm.get('city_state', '')}")
            st.write(f"**Address:** {comm.get('address', '')}")
            st.write(f"**Care:** {comm.get('care_offerings', '')}")
        with col2:
            st.subheader("CRM Match")
            if acc:
                st.write(f"**Name:** {acc.get('name')}")
                st.write(f"**City:** {acc.get('billing_city')}, {acc.get('billing_state')}")
                st.write(f"**Parent:** {acc.get('parent_name', 'None')}")
                st.write(f"**Status:** {acc.get('status')}")
                st.write(f"**Revenue:** {acc.get('lifetime_revenue', 0)}")
                st.write(f"**AR:** {acc.get('outstanding_ar', 0)}")
                if (acc.get("lifetime_revenue", 0) or 0) > 0 and (acc.get("outstanding_ar", 0) or 0) > 0:
                    st.warning("Has revenue + AR → CHOW rule applies if parent changes")
            else:
                st.write("No CRM account found")

        if already_decided:
            st.success(f"Decided: {decisions[key]}")
        else:
            col_a, col_b, col_c = st.columns(3)
            if col_a.button("Approve", key=f"approve_{i}"):
                action = ""
                city = comm.get("city_state", "").split(",")[0].strip()
                state = comm.get("city_state", "").split(",")[-1].strip()[:2] if "," in comm.get("city_state", "") else ""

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
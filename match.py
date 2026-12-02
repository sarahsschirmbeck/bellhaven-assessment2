import json
import requests
from difflib import SequenceMatcher
import re

API_BASE = "https://analyst-assessment-production.up.railway.app/api/v1"
TOKEN = "bh_fjiH0NosNeunhXbUgsbsaw"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}

def load_communities():
    with open("communities.json") as f:
        return json.load(f)

def fetch_all_accounts():
    accounts = []
    page = 1
    while True:
        print(f"Fetching CRM page {page}...")
        resp = requests.get(
            f"{API_BASE}/accounts",
            headers=HEADERS,
            params={"page": page, "page_size": 50}
        )
        resp.raise_for_status()
        data = resp.json()
        batch = data.get("data", [])
        if not batch:
            break
        accounts.extend(batch)
        if len(batch) < 50:
            break
        page += 1
    return accounts

def normalize_name(name):
    name = name.lower().strip()
    for prefix in ["bellhaven of ", "bellhaven ", "the arbors at bellhaven - ", "bellhaven "]:
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    name = re.sub(r"\s+(senior living|care|center|centre|rehabilitation|nursing|manor|woods|shores|gardens|terrace|crossings|willow creek)", "", name)
    return name.strip()

def similarity(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def match_communities(communities, accounts):
    results = []
    for comm in communities:
        best = None
        best_score = 0
        reason = ""
        comm_city = comm.get("city_state", "").split(",")[0].strip().lower()
        comm_unique = normalize_name(comm["name"])
        for acc in accounts:
            acc_name = acc.get("name", "")
            acc_city = acc.get("billing_city", "").lower()
            acc_unique = normalize_name(acc_name)
            score = 0
            match_reason = []
            if comm_city and acc_city and (comm_city == acc_city or comm_city in acc_city or acc_city in comm_city):
                score += 0.6
                match_reason.append("city")
            name_sim = similarity(comm_unique, acc_unique)
            score += name_sim * 0.5
            if name_sim > 0.7:
                match_reason.append("name")
            full_sim = similarity(comm["name"], acc_name)
            score += full_sim * 0.1
            if score > best_score:
                best_score = score
                best = acc
                reason = "+".join(match_reason) if match_reason else "weak"
        if best_score >= 0.75:
            status = "CONFIDENT"
        elif best_score >= 0.5:
            status = "REVIEW"
        else:
            status = "NO MATCH"
        results.append({
            "community": comm,
            "match": best,
            "score": round(best_score, 2),
            "status": status,
            "reason": reason
        })
    return results

if __name__ == "__main__":
    print("Loading communities...")
    communities = load_communities()
    print(f"Loaded {len(communities)} communities\n")
    print("Fetching CRM accounts...")
    accounts = fetch_all_accounts()
    print(f"Loaded {len(accounts)} CRM accounts\n")
    matches = match_communities(communities, accounts)
    confident = [m for m in matches if m["status"] == "CONFIDENT"]
    review = [m for m in matches if m["status"] == "REVIEW"]
    no_match = [m for m in matches if m["status"] == "NO MATCH"]
    print("=" * 60)
    print(f"CONFIDENT MATCHES ({len(confident)})")
    print("=" * 60)
    for m in sorted(confident, key=lambda x: -x["score"]):
        c = m["community"]
        a = m["match"]
        print(f"{c['name']} ({c['city_state']})")
        print(f"  → {a['name']} | {a.get('billing_city')}, {a.get('billing_state')} | score={m['score']} ({m['reason']})")
        print()
    print("=" * 60)
    print(f"NEEDS REVIEW ({len(review)})")
    print("=" * 60)
    for m in sorted(review, key=lambda x: -x["score"]):
        c = m["community"]
        a = m["match"]
        print(f"{c['name']} ({c['city_state']})")
        print(f"  → {a['name']} | {a.get('billing_city')} | score={m['score']} ({m['reason']})")
        print()
    print("=" * 60)
    print(f"NO MATCH FOUND ({len(no_match)})")
    print("=" * 60)
    for m in no_match:
        c = m["community"]
        print(f"- {c['name']} ({c['city_state']})")
    with open("matches.json", "w") as f:
        json.dump(matches, f, indent=2)
    print("\nSaved matches to matches.json")
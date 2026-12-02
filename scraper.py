import requests
from bs4 import BeautifulSoup
import time
import json
import re

BASE_URL = "https://analyst-assessment-production.up.railway.app"

def get_community_details(url):
    """Visit a single community page and extract address details."""
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")
    
    details = {}
    for dt in soup.select("dl.detail dt"):
        label = dt.get_text(strip=True)
        dd = dt.find_next_sibling("dd")
        if dd:
            text = dd.get_text(separator=" ", strip=True)
            details[label] = text
    
    return details

def get_communities():
    communities = []
    
    for page in range(1, 4):
        url = f"{BASE_URL}/communities?page={page}"
        print(f"Fetching page {page}...")
        
        response = requests.get(url)
        soup = BeautifulSoup(response.text, "html.parser")
        
        for card in soup.select("div.card"):
            heading = card.find("h3")
            if not heading or not heading.find("a"):
                continue
                
            link = heading.find("a")
            name = link.get_text(strip=True)
            slug = link["href"]
            full_url = BASE_URL + slug
            
            city_div = card.find("div", class_="city")
            city_state = city_div.get_text(strip=True) if city_div else ""
            
            badges = [b.get_text(strip=True) for b in card.select(".badge")]
            care = ", ".join(badges)
            
            print(f"  → {name}")
            details = get_community_details(full_url)
            address_full = details.get("Address", "")
            
            street = ""
            zip_code = ""
            if address_full:
                zip_match = re.search(r"\b(\d{5})\b", address_full)
                if zip_match:
                    zip_code = zip_match.group(1)
                if "," in address_full:
                    street = address_full.split(",")[0].strip()
                else:
                    street = address_full
            
            communities.append({
                "name": name,
                "url": full_url,
                "city_state": city_state,
                "care_offerings": care,
                "address": address_full,
                "street": street,
                "zip": zip_code
            })
            
            time.sleep(0.3)
    
    return communities

if __name__ == "__main__":
    results = get_communities()
    print(f"\n=== Found {len(results)} communities ===\n")
    
    for c in results:
        print(f"{c['name']}")
        print(f"  Address: {c['address']}")
        print(f"  City/State: {c['city_state']}")
        print(f"  Zip: {c['zip']}")
        print(f"  Care: {c['care_offerings']}")
        print()
    
    # Save to file
    with open("communities.json", "w") as f:
        json.dump(results, f, indent=2)
    print("Saved to communities.json")
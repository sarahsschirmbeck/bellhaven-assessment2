# Install dependencies (only needed once, or on a new machine)
python3 -m pip install requests beautifulsoup4 streamlit

# 1. Scrape the website
python3 scraper.py

# 2. Match against CRM
python3 match.py

# 3. Open the review app
python3 -m streamlit run review_app.py

## Useful API Check Commands
### List a few accounts
python3 -c "
import requests
r = requests.get('https://analyst-assessment-production.up.railway.app/api/v1/accounts?page_size=5', headers={'Authorization': 'Bearer bh_fjiH0NosNeunhXbUgsbsaw'})
for a in r.json().get('data', []):
    print(a['account_id'], '|', a['name'], '|', a.get('parent_name'))
"
### Check a specific account
python3 -c "
import requests
r = requests.get('https://analyst-assessment-production.up.railway.app/api/v1/accounts/ACCOUNT_ID_HERE', headers={'Authorization': 'Bearer bh_fjiH0NosNeunhXbUgsbsaw'})
print(r.json())
"
### Check the Marietta CHOW result
python3 -c "
import requests
r = requests.get('https://analyst-assessment-production.up.railway.app/api/v1/accounts/001A34WFSUYHCRBLFT', headers={'Authorization': 'Bearer bh_fjiH0NosNeunhXbUgsbsaw'})
print('CHOW link:', r.json().get('chow_current_account'))
print('Note:', r.json().get('note'))
"

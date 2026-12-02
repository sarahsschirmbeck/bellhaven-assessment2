# Install dependencies (only needed once, or on a new machine)
python3 -m pip install requests beautifulsoup4 streamlit

# 1. Scrape the website
python3 scraper.py

# 2. Match against CRM
python3 match.py

# 3. Open the review app
python3 -m streamlit run review_app.py


import os
import time
import logging
import json
import random  # For UA rotation
from datetime import datetime
from zenrows import ZenRowsClient  # For Akamai bypass and scraping
from .base_agent import FlightAgent
from groq import Groq  # For AI parsing

class AmericanAirlinesAgent(FlightAgent):
    """Agent for scraping American Airlines award flights using ZenRows for Akamai bypass"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.base_url = "https://www.aa.com/booking/find-flights"
        api_key = os.getenv('GROQ_API_KEY')
        if not api_key:
            raise ValueError("GROQ_API_KEY not set in environment")
        self.llm_client = Groq(api_key=api_key)
        zenrows_key = os.getenv('ZENROWS_API_KEY')
        if not zenrows_key:
            raise ValueError("ZENROWS_API_KEY not set in environment")
        self.zenrows_client = ZenRowsClient(zenrows_key)
        self.logger.info("🛫 American Airlines Scraper Agent initialized with ZenRows")

    def search(self, search_request):
        """Scrape AA award flights using ZenRows and AI parsing"""
        try:
            self.logger.info(
                f"🔍 Scraping AA awards: {search_request['departure_id']} → {search_request['arrival_id']} on {search_request['outbound_date']}"
            )

            # Format date for input
            formatted_date = datetime.strptime(search_request['outbound_date'], '%Y-%m-%d').strftime('%m/%d/%Y')

            # Random user-agent for fingerprint variation
            user_agents = [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0",
            ]
            selected_ua = random.choice(user_agents)

            # ZenRows params for enhanced bypass and JS execution
            zen_params = {
                "js_render": "true",  # Enable JS execution for form interactions and Akamai challenges
                "wait": 3000,  # Initial wait for page load before custom JS
                "premium_proxy": "true",  # Residential proxies (requires paid tier for full access)
                "proxy_country": "us",  # US IPs to match AA audience
                "antibot": "true",  # Explicit anti-bot/WAF evasion
                "custom_headers": "true",  # Enable custom headers (must be string "true")
                "block_resources": "image,media,font",  # Speed up by blocking extras
                "wait_for": ".slice-list",  # Wait for results container after submit (adjust selector if needed)
                "js_instructions": json.dumps([
                    {"fill": ["#matOriginAirport", search_request['departure_id']]},
                    {"wait": 500},
                    {"fill": ["#matDestinationAirport", search_request['arrival_id']]},
                    {"wait": 500},
                    {"fill": ["#matOneWayDatePicker", formatted_date]},
                    {"wait": 500},
                    {"click": "#redeem-miles"},
                    {"wait": 500},

                    # 1. Open dropdown
                    {"click": "#cabin"},
                    {"wait": 500},

                    # 2. Click the business option
                    # Adjust selector depending on the site’s markup
                    {"click": "text='Business'"},
                    {"wait": 500},

                    {"click": "#btn-search"}
                ]),
            }

            # Custom headers dict (passed separately)
            custom_headers = {
                "User-Agent": selected_ua,
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.google.com/",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "Upgrade-Insecure-Requests": "1",
            }

            # Fetch with ZenRows (loads base URL, runs custom JS to fill/submit, waits for results)
            response = self.zenrows_client.get(self.base_url, params=zen_params, headers=custom_headers)
            print(f"response = {response}")
            print(f"response = {response.text}")
            print(f"response = {json.dumps(response)}")
            if response.status_code != 200:
                self.logger.error(f"ZenRows failed with status {response.status_code}. Content snippet: {response.text[:200]}")
                if "403" in response.text or "Access Denied" in response.text:
                    self.logger.error("Akamai 403 detected. Check ZenRows tier (premium_proxy requires paid plan), API key, or contact support.")
                return []

            html = response.text
            self.logger.info("ZenRows fetched results HTML successfully")

            # Save for debug
            with open('debug_zenrows_html.html', 'w') as f:
                f.write(html)

            # AI Parsing: Use LLM to extract structured flights
            prompt = f"""
            Extract all business/first class award flights from this AA search results HTML.
            Focus on award options (miles + taxes).
            Output as JSON list of dicts with keys:
            - airline: str (e.g., 'American Airlines' or partner)
            - flight_type: 'award'
            - miles_cost: int
            - cash_cost: float (taxes/fees)
            - departure_time: str
            - arrival_time: str
            - duration: str
            - stops: int
            - cabin: str ('Business' or 'First')
            - availability: str ('Available' or 'Waitlist')
            - route: str (e.g., 'JFK-HND')
            Ignore cash-only flights. If no awards, return empty list.
            HTML: {html[:10000]}  # Truncate if too long; adjust as needed
            """
            response = self.llm_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are an expert flight data extractor from HTML."},
                    {"role": "user", "content": prompt}
                ],
                model="llama-3.3-70b-versatile",  # Or another available Groq model
                temperature=0.2  # Low for structured output
            )
            parsed_json = response.choices[0].message.content.strip()
            try:
                flights = json.loads(parsed_json)
                self.logger.info(f"✅ AI parsed {len(flights)} AA award flights")
            except json.JSONDecodeError:
                self.logger.error("❌ AI parsing failed to produce valid JSON")
                flights = []

            return flights

        except Exception as e:
            self.logger.error(f"❌ AA scrape failed: {e}", exc_info=True)
            return []

    # Optional: Fallback non-AI parsing with BeautifulSoup
    def _fallback_parse(self, html):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, 'html.parser')
        flights = []
        # Example: Adjust based on actual structure
        for result in soup.select('.flight-result'):
            flight = {
                "airline": result.select_one('.airline').text.strip() if result.select_one('.airline') else 'American Airlines',
                "miles_cost": int(result.select_one('.miles-cost').text.replace(',', '')) if result.select_one('.miles-cost') else 0,
                # Add more...
            }
            flights.append(flight)
        return flights
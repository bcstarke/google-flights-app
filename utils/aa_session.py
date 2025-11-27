class SmartAAAgent:
    def __init__(self):
        self.session = None
        self.tokens_expire_at = None

    def get_tokens_with_selenium(self):
        """Use Selenium ONCE to get tokens"""
        driver = webdriver.Chrome()
        driver.get('https://www.aa.com/')
        time.sleep(3)

        # Extract everything you need
        cookies = driver.get_cookies()
        xsrf = None
        session_id = None

        for cookie in cookies:
            if cookie['name'] == 'XSRF-TOKEN':
                xsrf = cookie['value']
            elif cookie['name'] == 'spa_session_id':
                session_id = cookie['value']

        driver.quit()

        # Setup requests session with these tokens
        self.session = requests.Session()
        for cookie in cookies:
            self.session.cookies.set(cookie['name'], cookie['value'])

        self.session.headers.update({
            'x-xsrf-token': xsrf,
            'x-cid': session_id,
            # ... other headers
        })

        self.tokens_expire_at = datetime.now() + timedelta(minutes=30)

    def search_awards(self, origin, dest, date):
        """Use API calls (fast!) with Selenium-acquired tokens"""

        # Refresh tokens if expired
        if not self.tokens_expire_at or datetime.now() >= self.tokens_expire_at:
            self.get_tokens_with_selenium()

        # Make fast API call
        payload = {...}
        response = self.session.post(
            'https://www.aa.com/booking/api/search/itinerary',
            json=payload
        )

        return response.json()  # Easy to parse!
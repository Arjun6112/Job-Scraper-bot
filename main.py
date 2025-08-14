import tweepy
import requests
import json
import time
import schedule
from datetime import datetime, timedelta
import os
import re
import hashlib
from typing import List, Dict, Optional, Set
from urllib.parse import urljoin, urlparse
import random
from dataclasses import dataclass
import praw  # Reddit API
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup
import feedparser  # For RSS feeds
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

@dataclass
class Job:
    title: str
    company: str
    location: str
    url: str
    source: str
    description: str = ""
    salary: str = ""
    posted_date: str = ""
    job_type: str = ""  # full-time, part-time, contract, etc.
    
    def get_id(self) -> str:
        """Generate unique ID for the job"""
        content = f"{self.title}{self.company}{self.location}{self.url}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def get_salary_value(self) -> float:
        """Extract numeric salary value for sorting. Returns 0 if no salary or can't parse."""
        if not self.salary:
            return 0.0
        
        # Remove common currency symbols and normalize
        salary_text = self.salary.lower().replace('$', '').replace('€', '').replace('£', '').replace(',', '')
        
        # Extract numbers (handles ranges by taking the higher number)
        import re
        numbers = re.findall(r'\d+(?:\.\d+)?', salary_text)
        if not numbers:
            return 0.0
        
        # Convert to float and handle k/m suffixes
        try:
            max_num = max(float(n) for n in numbers)
            if 'k' in salary_text or 'thousand' in salary_text:
                max_num *= 1000
            elif 'm' in salary_text or 'million' in salary_text:
                max_num *= 1000000
            
            # If it's likely an annual salary (> 1000), use as is
            # If it's likely hourly (< 1000), convert to annual estimate
            if max_num < 1000:
                max_num *= 2080  # 40 hours/week * 52 weeks
            
            return max_num
        except:
            return 0.0
    
    def get_posted_timestamp(self) -> float:
        """Convert posted_date to timestamp for sorting. Returns current time if no date or can't parse."""
        if not self.posted_date:
            return time.time()  # Current time for jobs without dates (most recent)
        
        try:
            # Try to parse the date string using basic datetime parsing
            from datetime import datetime, timedelta
            import re
            
            # Handle ISO format dates first
            if 'T' in self.posted_date and ('Z' in self.posted_date or '+' in self.posted_date):
                try:
                    # Remove timezone info for basic parsing
                    clean_date = self.posted_date.replace('Z', '').split('+')[0].split('T')
                    if len(clean_date) == 2:
                        date_part = clean_date[0]
                        parsed_date = datetime.strptime(date_part, '%Y-%m-%d')
                        return parsed_date.timestamp()
                except:
                    pass
            
            # Handle relative dates like "2 days ago", "1 week ago", etc.
            now = datetime.now()
            date_text = self.posted_date.lower()
            
            if 'ago' in date_text:
                if 'minute' in date_text or 'min' in date_text:
                    minutes = re.findall(r'(\d+)', date_text)
                    if minutes:
                        return (now - timedelta(minutes=int(minutes[0]))).timestamp()
                elif 'hour' in date_text:
                    hours = re.findall(r'(\d+)', date_text)
                    if hours:
                        return (now - timedelta(hours=int(hours[0]))).timestamp()
                elif 'day' in date_text:
                    days = re.findall(r'(\d+)', date_text)
                    if days:
                        return (now - timedelta(days=int(days[0]))).timestamp()
                elif 'week' in date_text:
                    weeks = re.findall(r'(\d+)', date_text)
                    if weeks:
                        return (now - timedelta(weeks=int(weeks[0]))).timestamp()
                elif 'month' in date_text:
                    months = re.findall(r'(\d+)', date_text)
                    if months:
                        return (now - timedelta(days=int(months[0]) * 30)).timestamp()
            
            # Try common date formats
            date_formats = [
                '%Y-%m-%d',
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%dT%H:%M:%S',
                '%m/%d/%Y',
                '%d/%m/%Y',
                '%B %d, %Y',
                '%b %d, %Y',
                '%Y'
            ]
            
            for fmt in date_formats:
                try:
                    parsed_date = datetime.strptime(self.posted_date.strip(), fmt)
                    return parsed_date.timestamp()
                except:
                    continue
            
            # If all parsing fails, return current time (treat as most recent)
            return time.time()
            
        except Exception:
            # If all parsing fails, return current time
            return time.time()

class FlutterJobsScraper:
    def __init__(self):
        # Twitter API credentials
        self.twitter_api_key = os.getenv('TWITTER_API_KEY')
        self.twitter_api_secret = os.getenv('TWITTER_API_SECRET')
        self.twitter_access_token = os.getenv('TWITTER_ACCESS_TOKEN')
        self.twitter_access_token_secret = os.getenv('TWITTER_ACCESS_TOKEN_SECRET')
        self.twitter_bearer_token = os.getenv('TWITTER_BEARER_TOKEN')
        
        # Initialize Twitter API
        self.twitter_enabled = self.setup_twitter_api()
        if self.twitter_enabled:
            print("� Twitter API enabled - jobs will be posted to Twitter")
        else:
            print("📢 Twitter API not configured - jobs will be printed to terminal")
        
        # Reddit API credentials (disabled for now)
        self.reddit = None
        print("⚠️ Reddit scraping disabled - no API keys available")
        
        # Selenium WebDriver setup
        self.setup_selenium()
        
        # File to store posted job IDs
        self.posted_jobs_file = 'posted_jobs.json'
        self.posted_jobs = self.load_posted_jobs()
        
        # User agents for rotation
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        ]
    
    def setup_twitter_api(self):
        """Setup Twitter API client"""
        try:
            # Check if all required credentials are available
            if not all([self.twitter_api_key, self.twitter_api_secret, 
                       self.twitter_access_token, self.twitter_access_token_secret]):
                print("⚠️ Twitter API credentials not found in environment variables")
                print("💡 Set TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET")
                return False
            
            # Initialize Twitter API v2 client
            self.twitter_client = tweepy.Client(
                bearer_token=self.twitter_bearer_token,
                consumer_key=self.twitter_api_key,
                consumer_secret=self.twitter_api_secret,
                access_token=self.twitter_access_token,
                access_token_secret=self.twitter_access_token_secret,
                wait_on_rate_limit=False  # Don't wait on rate limits, let us handle it
            )
            
            # Test the connection
            try:
                self.twitter_client.get_me()
                return True
            except Exception as e:
                print(f"❌ Twitter API test failed: {e}")
                return False
                
        except Exception as e:
            print(f"❌ Failed to setup Twitter API: {e}")
            return False
    
    def setup_selenium(self):
        """Setup Selenium WebDriver with options for cloud deployment"""
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920x1080')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-plugins')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.set_page_load_timeout(30)
            print("✅ Selenium WebDriver initialized successfully")
        except Exception as e:
            print(f"⚠️ Selenium WebDriver setup failed: {e}")
            print("🔄 Will continue without Selenium-dependent scrapers")
            self.driver = None
    
    def get_session(self) -> requests.Session:
        """Get requests session with random user agent"""
        session = requests.Session()
        session.headers.update({
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
        return session
    
    def load_posted_jobs(self) -> Set[str]:
        """Load previously posted job IDs from file"""
        try:
            if os.path.exists(self.posted_jobs_file):
                with open(self.posted_jobs_file, 'r') as f:
                    return set(json.load(f))
        except Exception as e:
            print(f"Error loading posted jobs: {e}")
        return set()
    
    def save_posted_jobs(self):
        """Save posted job IDs to file"""
        try:
            with open(self.posted_jobs_file, 'w') as f:
                json.dump(list(self.posted_jobs), f)
        except Exception as e:
            print(f"Error saving posted jobs: {e}")
    
    def scrape_linkedin_jobs(self) -> List[Job]:
        """Scrape Flutter jobs from LinkedIn"""
        jobs: List[Job] = []
        try:
            search_urls = [
                "https://www.linkedin.com/jobs/search/?keywords=flutter%20developer&location=Worldwide&locationId=92000000",
                "https://www.linkedin.com/jobs/search/?keywords=flutter%20engineer&location=Worldwide&locationId=92000000",
                "https://www.linkedin.com/jobs/search/?keywords=dart%20developer&location=Worldwide&locationId=92000000"
            ]
            session = self.get_session()
            for url in search_urls:
                time.sleep(random.uniform(2, 5))  # Random delay
                response = session.get(url)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    job_cards = soup.find_all('div', class_='base-card')
                    for card in job_cards:
                        try:
                            title_elem = card.find('h3', class_='base-search-card__title')
                            company_elem = card.find('h4', class_='base-search-card__subtitle')
                            location_elem = card.find('span', class_='job-search-card__location')
                            link_elem = card.find('a', class_='base-card__full-link')
                            
                            # Try to extract salary information
                            salary = ""
                            salary_elem = card.find('span', class_='job-search-card__salary-info')
                            if salary_elem:
                                salary = salary_elem.text.strip()
                            
                            # Try to extract posting date
                            posted_date = ""
                            date_elem = card.find('time', class_='job-search-card__listdate')
                            if not date_elem:
                                date_elem = card.find('time')
                            if date_elem:
                                posted_date = date_elem.get('datetime', '') or date_elem.text.strip()
                            
                            if title_elem and company_elem and link_elem:
                                job = Job(
                                    title=title_elem.text.strip(),
                                    company=company_elem.text.strip(),
                                    location=location_elem.text.strip() if location_elem else "Unknown",
                                    url=link_elem.get('href', ''),
                                    source="LinkedIn",
                                    salary=salary,
                                    posted_date=posted_date
                                )
                                jobs.append(job)
                        except Exception as e:
                            print(f"Error parsing LinkedIn job card: {e}")
                if len(jobs) >= 10:  # Limit per search to avoid rate limits
                    break
        except Exception as e:
            print(f"Error scraping LinkedIn: {e}")
        return jobs[:20]  # Limit total results
    
    def scrape_wellfound_jobs(self) -> List[Job]:
        """Scrape Flutter jobs from Wellfound (AngelList)"""
        jobs = []
        try:
            if not self.driver:
                return jobs
                
            search_urls = [
                "https://wellfound.com/jobs?keywords=flutter",
                "https://wellfound.com/jobs?keywords=dart",
                "https://wellfound.com/jobs?keywords=mobile%20developer"
            ]
            
            for url in search_urls:
                self.driver.get(url)
                time.sleep(random.uniform(3, 6))
                
                # Wait for job cards to load
                try:
                    WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "[data-test='JobSearchCard']"))
                    )
                except TimeoutException:
                    continue
                
                job_cards = self.driver.find_elements(By.CSS_SELECTOR, "[data-test='JobSearchCard']")
                
                for card in job_cards:
                    try:
                        title = card.find_element(By.CSS_SELECTOR, "[data-test='job-title']").text
                        company = card.find_element(By.CSS_SELECTOR, "[data-test='startup-link']").text
                        location_elem = card.find_elements(By.CSS_SELECTOR, "[data-test='job-location']")
                        location = location_elem[0].text if location_elem else "Remote"
                        link = card.find_element(By.CSS_SELECTOR, "a").get_attribute('href')
                        
                        # Check if it's actually a Flutter job
                        if 'flutter' in title.lower() or 'dart' in title.lower():
                            job = Job(
                                title=title,
                                company=company,
                                location=location,
                                url=link,
                                source="Wellfound"
                            )
                            jobs.append(job)
                    except Exception as e:
                        continue
                
                if len(jobs) >= 10:
                    break
                    
        except Exception as e:
            print(f"Error scraping Wellfound: {e}")
        
        return jobs
    
    def scrape_indeed_jobs(self) -> List[Job]:
        """Scrape Flutter jobs from Indeed"""
        jobs = []
        try:
            search_urls = [
                "https://www.indeed.com/jobs?q=flutter+developer&l=&remotejob=032b3046-06a3-4876-8dfd-474eb5e7ed11",
                "https://www.indeed.com/jobs?q=dart+developer&l=&remotejob=032b3046-06a3-4876-8dfd-474eb5e7ed11"
            ]
            
            session = self.get_session()
            
            for url in search_urls:
                time.sleep(random.uniform(2, 5))
                response = session.get(url)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    job_cards = soup.find_all('div', class_='job_seen_beacon')
                    
                    for card in job_cards:
                        try:
                            title_elem = card.find('h2', class_='jobTitle')
                            company_elem = card.find('span', class_='companyName')
                            location_elem = card.find('div', class_='companyLocation')
                            
                            # Try to extract salary information
                            salary = ""
                            salary_elem = card.find('span', class_='salary-snippet')
                            if not salary_elem:
                                salary_elem = card.find('div', class_='salary-snippet-container')
                            if salary_elem:
                                salary = salary_elem.text.strip()
                            
                            # Try to extract posting date
                            posted_date = ""
                            date_elem = card.find('span', class_='date')
                            if date_elem:
                                posted_date = date_elem.text.strip()
                            
                            if title_elem and company_elem:
                                title_link = title_elem.find('a')
                                if title_link:
                                    job_url = urljoin('https://www.indeed.com', title_link.get('href', ''))
                                    
                                    job = Job(
                                        title=title_link.text.strip(),
                                        company=company_elem.text.strip(),
                                        location=location_elem.text.strip() if location_elem else "Unknown",
                                        url=job_url,
                                        source="Indeed",
                                        salary=salary,
                                        posted_date=posted_date
                                    )
                                    jobs.append(job)
                        except Exception as e:
                            continue
                
                if len(jobs) >= 10:
                    break
                    
        except Exception as e:
            print(f"Error scraping Indeed: {e}")
        
        return jobs
    
    def scrape_stackoverflow_jobs(self) -> List[Job]:
        """Scrape Flutter jobs from Stack Overflow Jobs RSS feed"""
        jobs = []
        try:
            rss_urls = [
                "https://stackoverflow.com/jobs/feed?q=flutter",
                "https://stackoverflow.com/jobs/feed?q=dart"
            ]
            
            for rss_url in rss_urls:
                feed = feedparser.parse(rss_url)
                
                for entry in feed.entries:
                    try:
                        # Parse the entry summary for company and location
                        summary = BeautifulSoup(entry.summary, 'html.parser')
                        
                        job = Job(
                            title=entry.title,
                            company="Unknown",  # SO Jobs doesn't always provide clean company info
                            location="Unknown",
                            url=entry.link,
                            source="Stack Overflow Jobs",
                            posted_date=entry.published if hasattr(entry, 'published') else ""
                        )
                        jobs.append(job)
                    except Exception as e:
                        continue
                        
        except Exception as e:
            print(f"Error scraping Stack Overflow Jobs: {e}")
        
        return jobs
    
    def scrape_twitter_jobs(self) -> List[Job]:
        """Scrape job postings from Twitter"""
        if not self.twitter_enabled:
            print("⚠️ Twitter scraping disabled - no API keys available")
            return []
        
        jobs = []
        try:
            print("🐦 Searching Twitter for Flutter jobs (limited to avoid rate limits)...")
            
            # Use fewer, more targeted search terms to avoid rate limits
            search_terms = [
                "#FlutterJobs",
                "Flutter developer hiring"
            ]
            
            for i, term in enumerate(search_terms):
                try:
                    print(f"   Searching: {term}")
                    tweets = self.twitter_client.search_recent_tweets(
                        query=f'{term} -is:retweet lang:en',
                        max_results=10,  # Minimum allowed value is 10
                        tweet_fields=['created_at', 'author_id', 'public_metrics']
                    )
                    
                    if tweets.data:
                        for tweet in tweets.data:
                            # Extract job information from tweet
                            job_title = self.extract_job_title_from_tweet(tweet.text)
                            if job_title:
                                job = Job(
                                    title=job_title,
                                    company="Twitter User",  # Could be enhanced to get actual company
                                    location="Remote/Various",
                                    url=f"https://twitter.com/user/status/{tweet.id}",
                                    source="Twitter",
                                    description=tweet.text[:200] + "..." if len(tweet.text) > 200 else tweet.text,
                                    posted_date=tweet.created_at.strftime('%Y-%m-%d') if tweet.created_at else ""
                                )
                                jobs.append(job)
                        print(f"   Found {len(tweets.data)} tweets")
                    else:
                        print(f"   No tweets found for: {term}")
                                
                except Exception as e:
                    error_msg = str(e).lower()
                    if "rate limit" in error_msg:
                        print(f"⚠️ Twitter search rate limit reached - skipping Twitter job scraping")
                        print("💡 Will proceed with posting jobs from other sources")
                        return []  # Return empty list immediately on rate limit
                    elif "bad request" in error_msg and "max_results" in error_msg:
                        print(f"⚠️ Twitter API parameter error: {e}")
                        print("💡 Skipping this search term")
                        continue
                    else:
                        print(f"Error searching Twitter for '{term}': {e}")
                    continue
                    
                # Longer delay between searches to respect rate limits
                if i < len(search_terms) - 1:  # Don't sleep after last search
                    time.sleep(3)
                
        except Exception as e:
            error_msg = str(e).lower()
            if "rate limit" in error_msg:
                print(f"⚠️ Twitter API rate limit exceeded - skipping Twitter job scraping")
                print("💡 Will proceed with posting jobs from other sources")
                return []
            else:
                print(f"Error scraping Twitter jobs: {e}")
        
        return jobs
    
    def extract_job_title_from_tweet(self, text: str) -> str:
        """Extract job title from tweet text"""
        # Simple extraction logic - could be enhanced
        flutter_keywords = ['flutter', 'dart']
        job_keywords = ['developer', 'engineer', 'programmer', 'architect', 'lead', 'senior', 'junior']
        
        words = text.lower().split()
        has_flutter = any(keyword in ' '.join(words) for keyword in flutter_keywords)
        has_job = any(keyword in ' '.join(words) for keyword in job_keywords)
        
        if has_flutter and has_job:
            # Try to extract a reasonable job title
            lines = text.split('\n')
            for line in lines:
                if any(keyword in line.lower() for keyword in flutter_keywords + job_keywords):
                    # Clean up the line to make it a reasonable title
                    title = line.strip('•-*#@').strip()
                    if len(title) > 10 and len(title) < 100:
                        return title
            
            return "Flutter Developer Position"
        
        return ""
    
    def scrape_reddit_jobs(self) -> List[Job]:
        """Scrape job postings from Reddit"""
        if not self.reddit:
            print("⚠️ Reddit scraping disabled - no credentials available")
            return []
            
        jobs = []
        try:
            subreddits = [
                'FlutterDev',
                'forhire',
                'jobbit',
                'remotework',
                'digitalnomadJobs'
            ]
            
            search_terms = ['flutter', 'dart', 'mobile developer']
            
            for subreddit_name in subreddits:
                try:
                    subreddit = self.reddit.subreddit(subreddit_name)
                    
                    # Search recent posts
                    for search_term in search_terms:
                        for post in subreddit.search(search_term, time_filter='week', limit=5):
                            if any(keyword in post.title.lower() for keyword in ['hiring', 'job', 'position', 'looking for']):
                                job = Job(
                                    title=post.title,
                                    company=f"Reddit - r/{subreddit_name}",
                                    location="Various",
                                    url=f"https://reddit.com{post.permalink}",
                                    source="Reddit",
                                    description=post.selftext[:200] + "..." if len(post.selftext) > 200 else post.selftext,
                                    posted_date=str(datetime.fromtimestamp(post.created_utc))
                                )
                                jobs.append(job)
                        
                        time.sleep(1)  # Rate limiting
                        
                except Exception as e:
                    print(f"Error searching subreddit {subreddit_name}: {e}")
                    continue
                    
        except Exception as e:
            print(f"Error scraping Reddit: {e}")
        
        return jobs

    def scrape_reddit_jobs_html(self) -> List[Job]:
        """Scrape job postings from Reddit via HTML (no API key). Uses old.reddit.com for static HTML."""
        jobs: List[Job] = []
        try:
            session = self.get_session()
            subreddits = [
                'FlutterDev',
                'forhire',
                'jobbit',
                'remotework',
                'RemoteJobs'
            ]
            query = 'flutter'
            for sub in subreddits:
                url = (
                    f"https://old.reddit.com/r/{sub}/search/?q={requests.utils.quote(query)}"
                    "&restrict_sr=on&sort=new&t=month"
                )
                try:
                    time.sleep(random.uniform(1.0, 2.0))
                    resp = session.get(url, timeout=15)
                    if resp.status_code != 200:
                        continue
                    soup = BeautifulSoup(resp.content, 'html.parser')
                    for post in soup.select('div.thing'):
                        try:
                            title_a = post.select_one('p.title a.title')
                            if not title_a:
                                continue
                            title = title_a.get_text(strip=True)
                            title_lc = title.lower()
                            # Heuristic filter for openings
                            if not any(k in title_lc for k in ['hiring', 'job', 'position', 'role', 'opening', 'contract', 'freelance']):
                                continue
                            link = title_a.get('href', '')
                            if link and link.startswith('/'):
                                link = urljoin('https://old.reddit.com', link)
                            time_el = post.find('time')
                            posted = time_el.get('datetime') if time_el else ''
                            job = Job(
                                title=title,
                                company=f"Reddit - r/{sub}",
                                location="Various",
                                url=link,
                                source="Reddit (HTML)",
                                posted_date=posted
                            )
                            jobs.append(job)
                        except Exception:
                            continue
                except Exception:
                    continue
        except Exception as e:
            print(f"Error scraping Reddit (HTML): {e}")
        return jobs
    
    def scrape_remote_ok_jobs(self) -> List[Job]:
        """Scrape jobs from Remote OK"""
        jobs = []
        try:
            session = self.get_session()
            url = "https://remoteok.io/remote-flutter-jobs"
            
            response = session.get(url)
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                job_rows = soup.find_all('tr', class_='job')
                
                for row in job_rows:
                    try:
                        title_elem = row.find('h2', itemprop='title')
                        company_elem = row.find('h3', itemprop='name')
                        location_elem = row.find('div', class_='location')
                        link_elem = row.find('a', itemprop='url')
                        
                        if title_elem and company_elem and link_elem:
                            job = Job(
                                title=title_elem.text.strip(),
                                company=company_elem.text.strip(),
                                location=location_elem.text.strip() if location_elem else "Remote",
                                url=urljoin('https://remoteok.io', link_elem.get('href', '')),
                                source="Remote OK"
                            )
                            jobs.append(job)
                    except Exception as e:
                        continue
                        
        except Exception as e:
            print(f"Error scraping Remote OK: {e}")
        
        return jobs

    def scrape_remotive_jobs(self) -> List[Job]:
        """Scrape Flutter jobs from Remotive API (no API key required)"""
        jobs: List[Job] = []
        try:
            url = "https://remotive.com/api/remote-jobs?search=flutter"
            session = self.get_session()
            resp = session.get(url, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("jobs", [])[:20]:  # limit to first 20
                    try:
                        job = Job(
                            title=item.get("title", "Flutter Developer"),
                            company=item.get("company_name", "Unknown"),
                            location=item.get("candidate_required_location", "Remote"),
                            url=item.get("url", ""),
                            source="Remotive",
                            salary=item.get("salary", ""),
                            posted_date=item.get("publication_date", ""),
                            job_type=item.get("job_type", "")
                        )
                        # Remotive has many generic mobile roles; filter to flutter-ish
                        if "flutter" in job.title.lower() or "flutter" in item.get("description", "").lower():
                            jobs.append(job)
                    except Exception:
                        continue
        except Exception as e:
            print(f"Error scraping Remotive: {e}")
        return jobs

    def scrape_weworkremotely_jobs(self) -> List[Job]:
        """Scrape Flutter jobs from We Work Remotely"""
        jobs: List[Job] = []
        try:
            session = self.get_session()
            # Search programming jobs for 'flutter'
            search_url = "https://weworkremotely.com/remote-jobs/search?term=flutter"
            resp = session.get(search_url, timeout=15)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.content, 'html.parser')
                # Listings are inside section.jobs > article > ul > li with class 'feature' or standard
                for section in soup.select('section.jobs'):  # multiple sections per page
                    for li in section.select('li'):  # includes 'view-all' and 'feature'
                        try:
                            if 'view-all' in li.get('class', []):
                                continue
                            anchor = li.find('a', href=True)
                            if not anchor:
                                continue
                            # Title and company appear in span.title and span.company
                            title_el = li.select_one('span.title')
                            company_el = li.select_one('span.company')
                            if not title_el or not company_el:
                                continue
                            job = Job(
                                title=title_el.get_text(strip=True),
                                company=company_el.get_text(strip=True),
                                location="Remote",
                                url=urljoin('https://weworkremotely.com', anchor['href']),
                                source="We Work Remotely"
                            )
                            if 'flutter' in job.title.lower():
                                jobs.append(job)
                        except Exception:
                            continue
        except Exception as e:
            print(f"Error scraping We Work Remotely: {e}")
        return jobs

    def scrape_yc_was_jobs(self) -> List[Job]:
        """Scrape Flutter jobs from YC Work at a Startup search page"""
        jobs: List[Job] = []
        try:
            session = self.get_session()
            url = "https://www.workatastartup.com/jobs?query=flutter"
            resp = session.get(url, timeout=15)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.content, 'html.parser')
                # Job cards are links inside divs; selectors may change, keep robust
                for a in soup.select('a[href^="/jobs/"]'):
                    try:
                        title_el = a.find(['h3','h2']) or a.find('div', class_='job-title')
                        company_el = a.find('div', class_='company') or a.find('span', class_='company')
                        if not title_el:
                            # try aria-label fallback
                            title_text = a.get('aria-label', '').strip()
                        else:
                            title_text = title_el.get_text(strip=True)
                        company_text = company_el.get_text(strip=True) if company_el else "Work at a Startup"
                        if not title_text:
                            continue
                        if 'flutter' not in title_text.lower():
                            continue
                        job = Job(
                            title=title_text,
                            company=company_text,
                            location="Remote/Various",
                            url=urljoin('https://www.workatastartup.com', a['href']),
                            source="YC Work at a Startup"
                        )
                        jobs.append(job)
                    except Exception:
                        continue
        except Exception as e:
            print(f"Error scraping YC Work at a Startup: {e}")
        return jobs

    def scrape_hn_whoishiring(self) -> List[Job]:
        """Scrape Hacker News 'Who is hiring?' thread via Algolia API and filter for Flutter"""
        jobs: List[Job] = []
        try:
            session = self.get_session()
            # Find latest 'Ask HN: Who is hiring?'
            search_url = (
                "https://hn.algolia.com/api/v1/search?"
                "query=Who%20is%20hiring%3F&tags=story,author:whoishiring&hitsPerPage=1"
            )
            sresp = session.get(search_url, timeout=15)
            if sresp.status_code != 200:
                return jobs
            hits = sresp.json().get('hits', [])
            if not hits:
                return jobs
            story = hits[0]
            story_id = story.get('objectID')
            if not story_id:
                return jobs
            # Fetch comments for the thread
            item_url = f"https://hn.algolia.com/api/v1/items/{story_id}"
            iresp = session.get(item_url, timeout=20)
            if iresp.status_code != 200:
                return jobs
            item = iresp.json()
            def walk_comments(children):
                for c in children or []:
                    text = (c.get('text') or '')
                    if text and ('flutter' in text.lower() or 'dart' in text.lower()):
                        title_preview = re.sub('<[^<]+?>', '', text)  # strip HTML
                        title_preview = title_preview.replace('&nbsp;', ' ').strip()
                        title_preview = (title_preview[:80] + '...') if len(title_preview) > 80 else title_preview
                        jobs.append(Job(
                            title=title_preview or 'Flutter/Dart role (HN whoishiring)',
                            company=f"HN user {c.get('author') or ''}",
                            location="Various",
                            url=f"https://news.ycombinator.com/item?id={c.get('id')}",
                            source="HN Who is hiring",
                            posted_date=c.get('created_at', '')
                        ))
                    walk_comments(c.get('children'))
            walk_comments(item.get('children', []))
        except Exception as e:
            print(f"Error scraping HN Who is hiring: {e}")
        return jobs
    
    def scrape_reddit_jobs_rss(self) -> List[Job]:
        """Scrape subreddit search RSS feeds for Flutter jobs (no API key)."""
        jobs: List[Job] = []
        try:
            subreddits = ['FlutterDev', 'forhire', 'jobbit', 'RemoteJobs', 'remotework']
            keywords = ['hiring', 'job', 'position', 'opening', 'contract', 'freelance', 'remote']
            for sub in subreddits:
                rss_url = f"https://old.reddit.com/r/{sub}/search.rss?q=flutter&restrict_sr=on&sort=new&t=month"
                feed = feedparser.parse(rss_url)
                for entry in getattr(feed, 'entries', []):
                    try:
                        title = getattr(entry, 'title', '')
                        if not title or not any(k in title.lower() for k in keywords):
                            continue
                        link = getattr(entry, 'link', '')
                        published = getattr(entry, 'published', '')
                        jobs.append(Job(
                            title=title,
                            company=f"Reddit - r/{sub}",
                            location="Various",
                            url=link,
                            source="Reddit (RSS)",
                            posted_date=published
                        ))
                    except Exception:
                        continue
        except Exception as e:
            print(f"Error scraping Reddit (RSS): {e}")
        return jobs
    
    def scrape_all_sources(self) -> List[Job]:
        """Scrape jobs from all sources"""
        all_jobs: List[Job] = []
        print("Scraping LinkedIn...")
        all_jobs.extend(self.scrape_linkedin_jobs())
        time.sleep(2)
        print("Scraping Wellfound...")
        all_jobs.extend(self.scrape_wellfound_jobs())
        time.sleep(2)
        print("Scraping Indeed...")
        all_jobs.extend(self.scrape_indeed_jobs())
        time.sleep(2)
        print("Scraping Stack Overflow Jobs...")
        all_jobs.extend(self.scrape_stackoverflow_jobs())
        time.sleep(2)
        print("Scraping Remotive...")
        all_jobs.extend(self.scrape_remotive_jobs())
        time.sleep(2)
        print("Scraping We Work Remotely...")
        all_jobs.extend(self.scrape_weworkremotely_jobs())
        time.sleep(2)
        print("Scraping YC Work at a Startup...")
        all_jobs.extend(self.scrape_yc_was_jobs())
        time.sleep(2)
        print("Scraping HN Who is hiring...")
        all_jobs.extend(self.scrape_hn_whoishiring())
        time.sleep(2)
        
        # Only scrape Twitter if enabled and not rate limited
        if self.twitter_enabled:
            print("Scraping Twitter...")
            try:
                twitter_jobs = self.scrape_twitter_jobs()
                if twitter_jobs:
                    all_jobs.extend(twitter_jobs)
                    print(f"Found {len(twitter_jobs)} jobs from Twitter")
                else:
                    print("No jobs found from Twitter (possibly rate limited)")
                time.sleep(2)
            except Exception as e:
                print(f"⚠️ Twitter scraping failed: {e} - continuing with other sources")
        else:
            print("Skipping Twitter (disabled)...")
            
        print("Scraping Reddit (RSS)...")
        all_jobs.extend(self.scrape_reddit_jobs_rss())
        time.sleep(2)
        print("Scraping Reddit (HTML)...")
        all_jobs.extend(self.scrape_reddit_jobs_html())
        time.sleep(2)
        print("Scraping Remote OK...")
        all_jobs.extend(self.scrape_remote_ok_jobs())
        # Remove duplicates based on job ID
        unique_jobs: List[Job] = []
        seen_ids: Set[str] = set()
        for job in all_jobs:
            job_id = job.get_id()
            if job_id not in seen_ids:
                unique_jobs.append(job)
                seen_ids.add(job_id)
        print(f"Found {len(all_jobs)} total jobs, {len(unique_jobs)} unique jobs")
        return unique_jobs
    
    def filter_new_jobs(self, jobs: List[Job]) -> List[Job]:
        """Filter out jobs that have already been posted and jobs older than 3 months"""
        new_jobs = []
        cutoff_date = datetime.now() - timedelta(days=90)  # 3 months ago
        cutoff_timestamp = cutoff_date.timestamp()
        
        for job in jobs:
            job_id = job.get_id()
            
            # Skip if already posted
            if job_id in self.posted_jobs:
                continue
            
            # Skip if too old (older than 3 months)
            job_timestamp = job.get_posted_timestamp()
            if job_timestamp > 0 and job_timestamp < cutoff_timestamp:
                print(f"⏰ Skipping old job: {job.title} at {job.company} (posted {job.posted_date})")
                continue
            
            new_jobs.append(job)
        return new_jobs
    
    def format_tweet(self, job: Job) -> str:
        """Format job information into a tweet"""
        # Create base tweet
        emojis = ["🚀", "💼", "🔥", "⭐", "🎯"]
        emoji = random.choice(emojis)
        
        base_tweet = f"{emoji} Flutter Job Alert!\n\n"
        base_tweet += f"💼 {job.title}\n"
        base_tweet += f"🏢 {job.company}\n"
        base_tweet += f"📍 {job.location}\n"
        
        if job.salary:
            base_tweet += f"💰 {job.salary}\n"
        
        hashtags = "\n#FlutterJobs #FlutterDev #MobileDev #DartLang #RemoteWork"
        
        # Calculate available space for URL
        available_space = 280 - len(base_tweet) - len(hashtags) - 25  # 25 chars for URL shortening
        
        if available_space > 0:
            tweet = base_tweet + hashtags + f"\n\n🔗 {job.url}"
        else:
            # Truncate title if needed
            max_title_length = len(job.title) - (280 - available_space) - 3
            if max_title_length > 10:
                job.title = job.title[:max_title_length] + "..."
                base_tweet = f"{emoji} Flutter Job Alert!\n\n💼 {job.title}\n🏢 {job.company}\n📍 {job.location}\n"
                tweet = base_tweet + hashtags + f"\n\n🔗 {job.url}"
            else:
                tweet = base_tweet + hashtags
        
        return tweet
    
    def print_job_to_terminal(self, job: Job) -> bool:
        """Print a single job to terminal in a formatted way"""
        try:
            print("\n" + "="*80)
            print(f"🚀 NEW FLUTTER JOB FOUND!")
            print("="*80)
            print(f"💼 Title: {job.title}")
            print(f"🏢 Company: {job.company}")
            print(f"📍 Location: {job.location}")
            print(f"🌐 Source: {job.source}")
            if job.salary:
                print(f"💰 Salary: {job.salary}")
            if job.job_type:
                print(f"📋 Type: {job.job_type}")
            if job.posted_date:
                print(f"📅 Posted: {job.posted_date}")
            if job.description:
                print(f"📝 Description: {job.description}")
            print(f"🔗 URL: {job.url}")
            print("="*80)
            
            # Mark as posted
            self.posted_jobs.add(job.get_id())
            self.save_posted_jobs()
            return True
                
        except Exception as e:
            print(f"Error printing job: {e}")
            return False
    
    def post_to_twitter(self, job: Job) -> bool:
        """Post a job to Twitter"""
        if not self.twitter_enabled:
            return False
            
        try:
            # Create Twitter post
            tweet_text = f"🚀 NEW FLUTTER JOB!\n\n"
            tweet_text += f"💼 {job.title}\n"
            tweet_text += f"🏢 {job.company}\n"
            tweet_text += f"📍 {job.location}\n"
            
            if job.salary:
                tweet_text += f"💰 {job.salary}\n"
            
            if job.job_type:
                tweet_text += f"📋 {job.job_type}\n"
            
            tweet_text += f"\n🔗 {job.url}\n\n"
            tweet_text += "#FlutterJobs #Flutter #MobileDev #RemoteWork #TechJobs"
            
            # Ensure tweet is under 280 characters
            if len(tweet_text) > 280:
                # Truncate description and add ellipsis
                max_length = 250  # Leave room for hashtags
                if len(f"🚀 NEW FLUTTER JOB!\n\n💼 {job.title}\n🏢 {job.company}\n📍 {job.location}\n\n🔗 {job.url}\n\n#FlutterJobs #Flutter #MobileDev #RemoteWork #TechJobs") > 280:
                    # Further truncate if needed
                    tweet_text = f"🚀 NEW FLUTTER JOB!\n\n💼 {job.title[:50]}...\n🏢 {job.company[:30]}\n📍 {job.location[:30]}\n\n🔗 {job.url}\n\n#FlutterJobs #Flutter"
            
            # Post to Twitter
            response = self.twitter_client.create_tweet(text=tweet_text)
            
            if response.data:
                print(f"✅ Posted to Twitter: Tweet ID {response.data['id']}")
                return True
            else:
                print("❌ Failed to post to Twitter")
                return False
                
        except Exception as e:
            print(f"❌ Error posting to Twitter: {e}")
            return False
    
    def post_jobs_thread_to_twitter(self, jobs: List[Job]) -> bool:
        """Post multiple jobs as a Twitter thread"""
        if not self.twitter_enabled or not jobs:
            return False
        
        try:
            # Limit to 10 jobs per thread to avoid spam
            jobs_to_post = jobs[:10]
            
            # Create main thread tweet
            main_tweet = f"🚀 NEW FLUTTER JOBS ALERT! 🚀\n\n"
            main_tweet += f"Found {len(jobs_to_post)} fresh Flutter opportunities today!\n\n"
            main_tweet += f"🧵 Thread below with all details ⬇️\n\n"
            main_tweet += "#FlutterJobs #Flutter #MobileDev #TechJobs #RemoteWork"
            
            # Post main tweet
            print("🐦 Posting main thread tweet...")
            response = self.twitter_client.create_tweet(text=main_tweet)
            
            if not response.data:
                print("❌ Failed to post main thread tweet")
                return False
            
            main_tweet_id = response.data['id']
            print(f"✅ Posted main tweet: {main_tweet_id}")
            
            # Post individual job tweets as replies
            last_tweet_id = main_tweet_id
            successful_posts = 0
            
            for i, job in enumerate(jobs_to_post, 1):
                try:
                    # Format job tweet
                    job_tweet = f"💼 JOB {i}/{len(jobs_to_post)}\n\n"
                    job_tweet += f"🏢 {job.title}\n"
                    job_tweet += f"🏢 {job.company}\n"
                    job_tweet += f"📍 {job.location}\n"
                    
                    if job.salary:
                        job_tweet += f"💰 {job.salary}\n"
                    
                    job_tweet += f"\n🔗 Apply: {job.url}\n\n"
                    job_tweet += f"#FlutterJobs #Job{i}"
                    
                    # Ensure tweet is under 280 characters
                    if len(job_tweet) > 280:
                        # Truncate title if needed
                        max_title_length = 50
                        truncated_title = job.title[:max_title_length] + "..." if len(job.title) > max_title_length else job.title
                        
                        job_tweet = f"💼 JOB {i}/{len(jobs_to_post)}\n\n"
                        job_tweet += f"📋 {truncated_title}\n"
                        job_tweet += f"🏢 {job.company[:30]}\n"
                        job_tweet += f"📍 {job.location[:25]}\n"
                        job_tweet += f"\n🔗 {job.url}\n\n#FlutterJobs"
                    
                    # Post as reply to previous tweet
                    print(f"🐦 Posting job {i}/{len(jobs_to_post)}...")
                    response = self.twitter_client.create_tweet(
                        text=job_tweet,
                        in_reply_to_tweet_id=last_tweet_id
                    )
                    
                    if response.data:
                        last_tweet_id = response.data['id']
                        successful_posts += 1
                        print(f"✅ Posted job {i}: Tweet ID {last_tweet_id}")
                        
                        # Mark job as posted
                        self.posted_jobs.add(job.get_id())
                        
                        # Delay between tweets to avoid rate limits
                        if i < len(jobs_to_post):
                            time.sleep(3)
                    else:
                        print(f"❌ Failed to post job {i}")
                        
                except Exception as e:
                    print(f"❌ Error posting job {i}: {e}")
                    continue
            
            # Save posted jobs
            self.save_posted_jobs()
            
            if successful_posts > 0:
                print(f"✅ Successfully posted thread with {successful_posts}/{len(jobs_to_post)} jobs")
                return True
            else:
                print("❌ Failed to post any jobs in thread")
                return False
                
        except Exception as e:
            print(f"❌ Error posting Twitter thread: {e}")
            return False
    
    def daily_job_post(self):
        """Main function to run daily"""
        print(f"\n=== Starting daily job scraping at {datetime.now()} ===")
        
        # Scrape all sources
        all_jobs = self.scrape_all_sources()
        
        # Filter for new jobs
        new_jobs = self.filter_new_jobs(all_jobs)
        print(f"Found {len(new_jobs)} new jobs to display")
        
        if new_jobs:
            # Sort by recency (most recent first), then by source priority
            priority_sources = ['LinkedIn', 'Wellfound', 'Indeed', 'Remote OK']
            new_jobs.sort(key=lambda x: (
                -x.get_posted_timestamp(),  # Negative for descending order (most recent first)
                priority_sources.index(x.source) if x.source in priority_sources else 999
            ))
            
            # Post jobs based on mode
            if self.twitter_enabled:
                # Twitter thread mode - post up to 10 jobs in a thread
                jobs_to_post = new_jobs[:10]
                
                # Count jobs by source to show user what we're posting
                source_counts = {}
                for job in jobs_to_post:
                    source_counts[job.source] = source_counts.get(job.source, 0) + 1
                
                print(f"🐦 Creating Twitter thread with {len(jobs_to_post)} jobs (max 10 per day)")
                print(f"📊 Job sources: {', '.join([f'{source}: {count}' for source, count in source_counts.items()])}")
                
                # Post as Twitter thread
                thread_success = self.post_jobs_thread_to_twitter(jobs_to_post)
                
                if thread_success:
                    print(f"✅ Successfully posted Twitter thread with {len(jobs_to_post)} jobs")
                else:
                    print("❌ Twitter thread posting failed, falling back to terminal display")
                    # Fallback: print all jobs to terminal
                    for i, job in enumerate(jobs_to_post, 1):
                        print(f"\n🔢 JOB {i} of {len(jobs_to_post)}")
                        self.print_job_to_terminal(job)
                        time.sleep(0.5)
                        
                if len(new_jobs) > 10:
                    print(f"\nℹ️ Found {len(new_jobs)} total jobs, posted first 10 to Twitter thread")
                    print("💡 Run with --terminal-only to see all jobs in terminal")
            else:
                # Terminal only mode - show all jobs
                jobs_to_show = new_jobs  # Show all jobs
                print(f"📺 Displaying all {len(jobs_to_show)} jobs in terminal")
                
                for i, job in enumerate(jobs_to_show, 1):
                    print(f"\n🔢 JOB {i} of {len(jobs_to_show)}")
                    success = self.print_job_to_terminal(job)
                    if not success:
                        print(f"❌ Failed to display job {i}")
                    time.sleep(0.5)  # Small delay between jobs for readability
            
            print("✅ Daily job scraping completed successfully!")
        else:
            print("ℹ️ No new jobs found today")
        
        print("=== Daily job scraping completed ===\n")
    
    def run_once(self):
        """Run the scraper once and display results immediately"""
        print("🔍 Running job scraper once...")
        self.daily_job_post()
    
    def run_bot(self):
        """Run the bot with scheduling"""
        print("🤖 Advanced Flutter Jobs Scraper Bot started!")
        
        if self.twitter_enabled:
            print("� Twitter API enabled - jobs will be posted to Twitter (limited to 5 per day)")
        else:
            print("📺 Twitter API not configured - jobs will be displayed in terminal only")
            
        print("📅 Bot will scrape and display jobs daily at 9:00 AM")
        print("🔍 Active sources: LinkedIn, Wellfound, Indeed, Stack Overflow, Remotive, We Work Remotely, YC Work at a Startup, HN Who is hiring, Remote OK")
        
        if not self.twitter_enabled:
            print("⚠️ Disabled sources: Twitter (no API keys configured), Reddit (no API keys)")
        else:
            print("⚠️ Disabled sources: Reddit (no API keys)")
            print("💡 Use --terminal-only flag to see all jobs in terminal instead of posting to Twitter")
        
        # Schedule daily posting
        schedule.every().day.at("09:00").do(self.daily_job_post)
        
        # Run immediately for testing
        print("\n🧪 Running initial job scrape for testing...")
        self.daily_job_post()
        
        try:
            print("\n⏰ Bot now running in background. Press Ctrl+C to stop.")
            while True:
                schedule.run_pending()
                time.sleep(60)
        except KeyboardInterrupt:
            print("\n🛑 Bot stopped by user")
        finally:
            if self.driver:
                self.driver.quit()
    
    def __del__(self):
        """Cleanup when object is destroyed"""
        if hasattr(self, 'driver') and self.driver:
            self.driver.quit()


def main():
    """Main function to run the bot"""
    import sys
    
    print("🚀 Starting Flutter Jobs Scraper")
    print("📋 Sources: LinkedIn, Wellfound, Indeed, Stack Overflow, Remote OK, Remotive, We Work Remotely, YC Work at a Startup, HN Who is hiring")
    print("⏰ Jobs sorted by recency (most recent first), filtered to last 3 months")
    print("🧵 Twitter mode: Creates thread with up to 10 jobs per day")
    
    # Create bot
    bot = FlutterJobsScraper()
    
    # Check command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == "--once":
            print("🔄 Running once and exiting...")
            bot.run_once()
        elif sys.argv[1] == "--terminal-only":
            print("📺 Terminal-only mode (even if Twitter API is configured)")
            # Temporarily disable Twitter for this run
            bot.twitter_enabled = False
            bot.run_once()
        else:
            print(f"❓ Unknown argument: {sys.argv[1]}")
            print("💡 Available options:")
            print("   --once : Run once and exit")
            print("   --terminal-only : Show all jobs in terminal (disable Twitter posting)")
            return
    else:
        print("🔄 Running continuously with scheduler...")
        bot.run_bot()


if __name__ == "__main__":
    main()
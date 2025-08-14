#!/usr/bin/env python3
"""
Deployment version of Flutter Jobs Scraper
Optimized for cloud deployment with daily scheduling
"""

import os
import sys
import time
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import our main scraper
from main import FlutterJobsScraper

def run_daily_job_scraper():
    """Run the job scraper once for daily deployment"""
    print(f"🚀 Flutter Jobs Scraper - Daily Run")
    print(f"⏰ Started at: {datetime.now()}")
    print("="*50)
    
    try:
        # Create scraper instance
        scraper = FlutterJobsScraper()
        
        # Check if Twitter is configured
        if scraper.twitter_enabled:
            print("🐦 Twitter API configured - will post jobs as thread")
        else:
            print("📺 Twitter API not configured - jobs will be logged only")
            print("💡 Set Twitter environment variables to enable posting")
        
        # Run the scraper once
        scraper.daily_job_post()
        
        print("="*50)
        print(f"✅ Daily job scraper completed successfully!")
        print(f"⏰ Finished at: {datetime.now()}")
        
    except Exception as e:
        print(f"❌ Error running daily job scraper: {e}")
        print("🔍 Check logs for more details")
        sys.exit(1)

if __name__ == "__main__":
    run_daily_job_scraper()

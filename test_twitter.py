#!/usr/bin/env python3
"""
Quick test script for Twitter thread posting functionality
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from main import FlutterJobsScraper, Job
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_twitter_thread():
    """Test Twitter thread posting with sample jobs"""
    
    # Create bot instance
    bot = FlutterJobsScraper()
    
    if not bot.twitter_enabled:
        print("❌ Twitter API not configured. Please set up your .env file.")
        return
    
    # Create sample jobs for testing
    sample_jobs = [
        Job(
            title="Senior Flutter Developer",
            company="TechCorp Inc",
            location="Remote",
            url="https://example.com/job1",
            source="Test",
            salary="$80,000 - $120,000",
            posted_date="2025-08-14"
        ),
        Job(
            title="Flutter Mobile Engineer",
            company="StartupXYZ",
            location="San Francisco, CA",
            url="https://example.com/job2",
            source="Test",
            salary="$90,000 - $130,000",
            posted_date="2025-08-14"
        ),
        Job(
            title="Junior Flutter Developer",
            company="DevStudio",
            location="London, UK",
            url="https://example.com/job3",
            source="Test",
            posted_date="2025-08-13"
        )
    ]
    
    print("🧪 Testing Twitter thread posting with sample jobs...")
    print(f"📊 Will post {len(sample_jobs)} sample jobs")
    
    # Test the thread posting
    success = bot.post_jobs_thread_to_twitter(sample_jobs)
    
    if success:
        print("✅ Twitter thread test successful!")
        print("🔗 Check your Twitter account to see the thread")
    else:
        print("❌ Twitter thread test failed")
        print("💡 This might be due to rate limits or API configuration")

if __name__ == "__main__":
    test_twitter_thread()

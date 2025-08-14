# Flutter Jobs Scraper Bot

A comprehensive job scraper that finds Flutter development opportunities across multiple platforms and can post them to Twitter or display them in the terminal.

## Features

- 🔍 **Multi-platform scraping**: LinkedIn, Wellfound, Indeed, Stack Overflow, Remote OK, Remotive, We Work Remotely, YC Work at a Startup, HN Who is hiring, and more
- 🐦 **Twitter integration**: Automatically post jobs to Twitter (optional)
- 📺 **Terminal display**: View all jobs in a formatted terminal output
- ⏰ **Smart sorting**: Jobs sorted by recency (most recent first)
- 🚫 **Duplicate prevention**: Tracks posted jobs to avoid duplicates
- 🌐 **No API keys required** for most sources (uses HTML parsing)

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Twitter API Setup (Optional)

To enable Twitter posting, you'll need to set up Twitter API credentials:

1. Go to [Twitter Developer Portal](https://developer.twitter.com/)
2. Create a new app and get your API credentials
3. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
4. Fill in your Twitter API credentials in the `.env` file:
   ```
   TWITTER_API_KEY=your_api_key_here
   TWITTER_API_SECRET=your_api_secret_here
   TWITTER_ACCESS_TOKEN=your_access_token_here
   TWITTER_ACCESS_TOKEN_SECRET=your_access_token_secret_here
   TWITTER_BEARER_TOKEN=your_bearer_token_here
   ```

## Usage

### Run Once (Terminal Display)

```bash
python main.py --once
```

### Run Once (Terminal Only, even with Twitter configured)

```bash
python main.py --terminal-only
```

### Run Continuously (Daily at 9 AM)

```bash
python main.py
```

## Modes

### Twitter Mode (when API is configured)

- Posts up to 5 jobs per day to Twitter
- Also logs all jobs to terminal for backup
- Includes rate limiting to avoid Twitter API limits

### Terminal Mode (default when no Twitter API)

- Displays all found jobs in terminal
- No limits on job count
- Perfect for personal job hunting

## Job Sources

The scraper searches these platforms:

- **LinkedIn**: Flutter developer positions
- **Wellfound (AngelList)**: Startup Flutter jobs
- **Indeed**: General Flutter job postings
- **Stack Overflow Jobs**: Developer-focused positions
- **Remote OK**: Remote Flutter opportunities
- **Remotive**: Remote work listings
- **We Work Remotely**: Remote job board
- **YC Work at a Startup**: Y Combinator startup jobs
- **HN Who is hiring**: Hacker News monthly thread
- **Reddit**: Flutter job subreddits (HTML parsing)

## Output

Each job includes:

- 💼 Job title
- 🏢 Company name
- 📍 Location
- 💰 Salary (when available)
- 📅 Posted date
- 🔗 Application URL
- 🌐 Source platform

## Configuration

- **Job sorting**: Most recent jobs first, then by source priority
- **Duplicate prevention**: Jobs are tracked by unique ID to avoid reposts
- **Rate limiting**: Built-in delays to respect website terms of service
- **Error handling**: Graceful handling of website changes and network issues

## Troubleshooting

### No Twitter API Keys

The scraper works perfectly without Twitter API - all jobs will be displayed in terminal.

### Selenium Issues

Make sure you have Chrome installed. The scraper uses headless Chrome for JavaScript-heavy sites.

### Rate Limiting

If you encounter rate limiting, the scraper includes built-in delays and retry logic.

## Development

The scraper is designed to be easily extensible. To add new job sources:

1. Create a new `scrape_[source]_jobs()` method
2. Add it to the `scrape_all_sources()` method
3. Follow the existing pattern for error handling and job formatting

## Legal Note

This scraper respects robots.txt files and includes reasonable delays between requests. It's designed for personal use in job hunting. Always check the terms of service of the websites you're scraping.

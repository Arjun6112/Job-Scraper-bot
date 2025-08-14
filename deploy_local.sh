#!/bin/bash

# Flutter Jobs Scraper - Local Deployment Script for macOS/Linux
# This script sets up the bot to run daily at 9:00 AM

set -e

echo "🚀 Flutter Jobs Scraper - Local Deployment"
echo "=========================================="

# Get the absolute path of the script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_PATH="$SCRIPT_DIR/.venv/bin/python"
MAIN_SCRIPT="$SCRIPT_DIR/main.py"

# Create logs directory
mkdir -p "$SCRIPT_DIR/logs"

# Check if virtual environment exists
if [ ! -d "$SCRIPT_DIR/.venv" ]; then
    echo "❌ Virtual environment not found!"
    echo "Please run: python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# Check if .env file exists
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    echo "⚠️ .env file not found!"
    echo "Please copy .env.example to .env and configure your Twitter API keys"
    echo "cp .env.example .env"
    echo "Then edit .env with your API credentials"
    exit 1
fi

# Test the bot first
echo "🧪 Testing the bot..."
cd "$SCRIPT_DIR"
"$PYTHON_PATH" main.py --terminal-only > logs/test.log 2>&1

if [ $? -eq 0 ]; then
    echo "✅ Bot test successful!"
else
    echo "❌ Bot test failed! Check logs/test.log for details"
    exit 1
fi

# Create the cron script
cat > "$SCRIPT_DIR/run_scraper.sh" << EOF
#!/bin/bash
cd "$SCRIPT_DIR"
"$PYTHON_PATH" main.py --once >> logs/scraper.log 2>&1
echo "\$(date): Job scraper completed" >> logs/scraper.log
EOF

chmod +x "$SCRIPT_DIR/run_scraper.sh"

# Add to crontab (daily at 9:00 AM)
CRON_JOB="0 9 * * * $SCRIPT_DIR/run_scraper.sh"

# Check if cron job already exists
if crontab -l 2>/dev/null | grep -q "$SCRIPT_DIR/run_scraper.sh"; then
    echo "⚠️ Cron job already exists, updating..."
    (crontab -l 2>/dev/null | grep -v "$SCRIPT_DIR/run_scraper.sh"; echo "$CRON_JOB") | crontab -
else
    echo "➕ Adding new cron job..."
    (crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -
fi

echo ""
echo "✅ Deployment Complete!"
echo ""
echo "📅 The bot will run daily at 9:00 AM"
echo "📝 Logs will be saved to: $SCRIPT_DIR/logs/scraper.log"
echo "🐦 Twitter threads will be posted automatically"
echo ""
echo "🔧 Management Commands:"
echo "  View logs:     tail -f logs/scraper.log"
echo "  Run manually:  $PYTHON_PATH main.py --once"
echo "  Terminal only: $PYTHON_PATH main.py --terminal-only"
echo "  Test Twitter:  $PYTHON_PATH test_twitter.py"
echo ""
echo "📋 Current cron jobs:"
crontab -l | grep -E "(flutter|scraper)" || echo "  (none found)"
echo ""
echo "🎉 Your Flutter Jobs Bot is now deployed and scheduled!"

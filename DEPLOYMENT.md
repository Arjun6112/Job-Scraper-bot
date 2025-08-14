# 🚀 Flutter Jobs Scraper - Deployment Guide

## Deploy to Render (Recommended)

Render is perfect for this project because it supports cron jobs and has a generous free tier.

### Step 1: Prepare Repository

1. Push your code to GitHub:

```bash
git init
git add .
git commit -m "Initial commit: Flutter Jobs Scraper"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/flutter-jobs-scraper.git
git push -u origin main
```

### Step 2: Deploy to Render

1. **Go to [Render.com](https://render.com)** and sign up/login
2. **Connect your GitHub account**
3. **Create New Service** → **Cron Job**
4. **Connect your repository**
5. **Configure the service:**
   - **Name**: `flutter-jobs-scraper`
   - **Environment**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python deploy.py`
   - **Schedule**: `0 9 * * *` (daily at 9 AM UTC)

## 🔧 Step 2: Twitter API Setup

### Get Twitter API Keys

1. Go to [Twitter Developer Portal](https://developer.twitter.com/)
2. Create a new app or use existing one
3. **IMPORTANT**: In your app settings, ensure:
   - **App permissions**: Set to "Read and Write"
   - **Type**: Set to "Web App, Automated App or Bot"
   - Generate API keys and tokens

### Required Twitter API Credentials

- API Key (Consumer Key)
- API Secret (Consumer Secret)
- Access Token
- Access Token Secret
- Bearer Token

### Twitter App Permissions Fix

If you get "oauth1 app permissions" error:

1. Go to your Twitter app settings
2. Navigate to "Settings" tab
3. Change "App permissions" from "Read" to "Read and Write"
4. Regenerate your Access Token and Access Token Secret
5. Update your environment variables with the new tokens

### Step 4: Deploy!

Click **Deploy** and your scraper will:

- ✅ Run automatically every day at 9 AM UTC
- ✅ Find fresh Flutter jobs (last 3 months only)
- ✅ Post up to 10 jobs as a Twitter thread
- ✅ Handle rate limits gracefully

---

## Alternative: Deploy to Railway

1. **Go to [Railway.app](https://railway.app)**
2. **Connect GitHub repository**
3. **Add environment variables** (same as above)
4. **Add Railway cron addon** for scheduling

---

## Alternative: Deploy to Heroku

1. **Install Heroku CLI**
2. **Create Heroku app:**

```bash
heroku create flutter-jobs-scraper
```

3. **Add Heroku Scheduler addon:**

```bash
heroku addons:create scheduler:standard
```

4. **Set environment variables:**

```bash
heroku config:set TWITTER_API_KEY=your_key
heroku config:set TWITTER_API_SECRET=your_secret
# ... add all Twitter variables
```

5. **Deploy:**

```bash
git push heroku main
```

6. **Schedule the job:**

```bash
heroku addons:open scheduler
```

Add job: `python deploy.py` to run daily

---

## Local Testing Before Deployment

Test the deployment script locally:

```bash
# Test with Twitter posting
python deploy.py

# Test without Twitter (terminal only)
python main.py --terminal-only
```

---

## Monitoring Your Deployment

### Render Logs

- Go to your Render service dashboard
- Click on "Logs" tab to see execution logs
- Monitor for successful runs and any errors

### Twitter Verification

- Check your Twitter account for daily job threads
- Threads will appear as: "🚀 NEW FLUTTER JOBS ALERT!" with replies

### Success Indicators

- ✅ Daily execution in logs
- ✅ "Found X new jobs" messages
- ✅ "Successfully posted thread" messages
- ✅ Twitter threads appearing on your account

---

## Troubleshooting

### Common Issues:

1. **No jobs posted**:

   - Check if jobs are filtered out due to age (>3 months)
   - Verify Twitter API keys are correct

2. **Selenium errors in cloud**:

   - Normal behavior - scraper will continue with other sources
   - Most job sources don't need Selenium

3. **Twitter rate limits**:

   - Scraper handles this gracefully
   - Will retry next day automatically

4. **Build failures**:
   - Check requirements.txt is correct
   - Verify Python version compatibility

---

## Cost Estimates

- **Render Free Tier**: ✅ Completely free for cron jobs
- **Railway**: ✅ Free tier includes 500 hours/month
- **Heroku**: ✅ Free scheduler addon available

---

## Next Steps After Deployment

1. **Monitor first few runs** to ensure everything works
2. **Adjust schedule** if needed (currently 9 AM UTC daily)
3. **Add more job sources** by modifying the code
4. **Set up alerting** if you want notifications of failures

Your Flutter Jobs Scraper is now ready for production! 🎉

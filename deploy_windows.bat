@echo off
REM Flutter Jobs Scraper - Windows Deployment Script
REM Run as Administrator

echo Flutter Jobs Scraper - Windows Deployment
echo ==========================================

set SCRIPT_DIR=%~dp0
set PYTHON_PATH=%SCRIPT_DIR%.venv\Scripts\python.exe
set MAIN_SCRIPT=%SCRIPT_DIR%main.py

REM Create logs directory
if not exist "%SCRIPT_DIR%logs" mkdir "%SCRIPT_DIR%logs"

REM Check if virtual environment exists
if not exist "%SCRIPT_DIR%.venv" (
    echo Virtual environment not found!
    echo Please run: python -m venv .venv
    echo Then: .venv\Scripts\activate
    echo Then: pip install -r requirements.txt
    pause
    exit /b 1
)

REM Check if .env file exists
if not exist "%SCRIPT_DIR%.env" (
    echo .env file not found!
    echo Please copy .env.example to .env and configure your Twitter API keys
    echo copy .env.example .env
    pause
    exit /b 1
)

REM Test the bot
echo Testing the bot...
cd /d "%SCRIPT_DIR%"
"%PYTHON_PATH%" main.py --terminal-only > logs\test.log 2>&1

if %errorlevel% neq 0 (
    echo Bot test failed! Check logs\test.log for details
    pause
    exit /b 1
)

echo Bot test successful!

REM Create batch file for scheduled task
echo @echo off > "%SCRIPT_DIR%run_scraper.bat"
echo cd /d "%SCRIPT_DIR%" >> "%SCRIPT_DIR%run_scraper.bat"
echo "%PYTHON_PATH%" main.py --once ^>^> logs\scraper.log 2^>^&1 >> "%SCRIPT_DIR%run_scraper.bat"
echo echo %date% %time%: Job scraper completed ^>^> logs\scraper.log >> "%SCRIPT_DIR%run_scraper.bat"

REM Create scheduled task (daily at 9:00 AM)
schtasks /create /tn "Flutter Jobs Scraper" /tr "%SCRIPT_DIR%run_scraper.bat" /sc daily /st 09:00 /f

if %errorlevel% eq 0 (
    echo.
    echo Deployment Complete!
    echo.
    echo The bot will run daily at 9:00 AM
    echo Logs will be saved to: %SCRIPT_DIR%logs\scraper.log
    echo Twitter threads will be posted automatically
    echo.
    echo Management Commands:
    echo   View logs:     type logs\scraper.log
    echo   Run manually:  "%PYTHON_PATH%" main.py --once
    echo   Terminal only: "%PYTHON_PATH%" main.py --terminal-only
    echo   Test Twitter:  "%PYTHON_PATH%" test_twitter.py
    echo.
    echo Your Flutter Jobs Bot is now deployed and scheduled!
) else (
    echo Failed to create scheduled task!
    echo Please run this script as Administrator
)

pause

# AI Weather Intelligence & Email Automation Agent

A terminal-based Python CLI application for Windows that fetches live meteorological and air-quality data from **Open-Meteo**, generates structured travel and outdoor intelligence using **Groq**, and delivers clean HTML + plain-text weather briefings via **Gmail SMTP** on demand or on one-time / daily recurring schedules.

## Architecture

- `src/cli.py` & `src/main.py`: Rich-based interactive terminal UI.
- `src/services/location_service.py`: Open-Meteo Geocoding & manual coordinate timezone resolution.
- `src/services/weather_service.py`: Open-Meteo Forecast API (current, daily, rolling next-12-hour local forecast).
- `src/services/air_quality_service.py`: Open-Meteo Air Quality API (US/EU AQI, PM2.5, PM10, gases).
- `src/services/recommendation_service.py`: Deterministic best-time-to-go-out engine.
- `src/services/ai_service.py`: Groq SDK integration with strict JSON schema validation.
- `src/services/report_service.py` & `src/templates/`: HTML & plain-text email rendering.
- `src/services/email_service.py`: Gmail SMTP (STARTTLS, port 587) with `keyring` credential storage.
- `src/scheduler/job_manager.py` & `src/database/db_manager.py`: APScheduler 3.x + SQLite persistence.

## Windows Installation (PowerShell)

```powershell
cd d:\intern3500\day8\weather_email_agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## Configuration

1. **Groq API Key**: Add `GROQ_API_KEY` to `.env` (or configure via Option 12 `Settings` in the CLI).
   - Configurable model via `GROQ_MODEL` (default: `openai/gpt-oss-120b`).
2. **Gmail App Password**:
   - Enable 2-Step Verification on your Google Account.
   - Generate a 16-character **App Password** for Mail.
   - Enter it securely in Option 1 (`Configure Location and Email`) — stored in Windows Credential Manager via `keyring`.

## Launch

```powershell
.\.venv\Scripts\python.exe run.py
```

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

## Limitations

- Scheduled jobs run inside the local APScheduler process; the computer and `run.py` process must remain active at the scheduled delivery time.

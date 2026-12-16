"""Rich-based interactive Terminal UI for the AI Weather Intelligence Agent."""

from __future__ import annotations

from getpass import getpass
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from src.config import AppConfig
from src.database.db_manager import DatabaseManager
from src.scheduler.job_manager import JobManager
from src.services.air_quality_service import AirQualityService
from src.services.ai_service import AIService
from src.services.email_service import EmailService
from src.services.location_service import LocationService
from src.services.recommendation_service import RecommendationEngine
from src.services.report_service import ReportService
from src.services.weather_service import WeatherService
from src.utils.security import get_gmail_password, mask_secret, store_gmail_password
from src.utils.validators import (
    validate_date_str,
    validate_email,
    validate_latitude,
    validate_longitude,
    validate_time_str,
    validate_timezone,
)

console = Console()


class WeatherAgentCLI:
    """Interactive CLI controller."""

    def __init__(self) -> None:
        self.config = AppConfig()
        self.db = DatabaseManager()
        self.location_svc = LocationService(self.config)
        self.weather_svc = WeatherService(self.config)
        self.aq_svc = AirQualityService(self.config)
        self.rec_engine = RecommendationEngine()
        self.ai_svc = AIService(self.config)
        self.report_svc = ReportService()
        self.email_svc = EmailService(self.config)
        self.job_manager = JobManager(self.db)
        self.job_manager.start()

    def run(self) -> None:
        """Run the main interactive menu loop."""
        try:
            while True:
                self._print_menu()
                choice = Prompt.ask("Select an option", default="13").strip()
                if choice == "1":
                    self.configure_location_and_email()
                elif choice == "2":
                    self.send_weather_report_now()
                elif choice == "3":
                    self.schedule_one_time_email()
                elif choice == "4":
                    self.schedule_daily_email()
                elif choice == "5":
                    self.view_scheduled_emails()
                elif choice == "6":
                    self.cancel_scheduled_email()
                elif choice == "7":
                    self.view_delivery_history()
                elif choice == "8":
                    self.test_open_meteo()
                elif choice == "9":
                    self.test_groq()
                elif choice == "10":
                    self.test_gmail()
                elif choice == "11":
                    self.view_current_weather()
                elif choice == "12":
                    self.settings_menu()
                elif choice == "13":
                    console.print("[bold cyan]Goodbye![/bold cyan]")
                    break
                else:
                    console.print("[red]Invalid option. Please choose 1-13.[/red]")
        finally:
            self.job_manager.shutdown()

    @staticmethod
    def _print_menu() -> None:
        console.print(
            "\n=========================================\n"
            "       AI WEATHER INTELLIGENCE AGENT\n"
            "=========================================\n"
            "1. Configure Location and Email\n"
            "2. Send Weather Report Now\n"
            "3. Schedule One-Time Email\n"
            "4. Schedule Daily Email\n"
            "5. View Scheduled Emails\n"
            "6. Cancel Scheduled Email\n"
            "7. View Email Delivery History\n"
            "8. Test Open-Meteo Connection\n"
            "9. Test Groq Connection\n"
            "10. Test Gmail Connection\n"
            "11. View Current Weather in Terminal\n"
            "12. Settings\n"
            "13. Exit"
        )

    def configure_location_and_email(self) -> None:
        console.print(Panel("Configure Location & Email", style="cyan"))
        mode = Prompt.ask("Location mode: [1] City/Place Name, [2] Manual Coordinates", choices=["1", "2"], default="1")
        if mode == "1":
            query = Prompt.ask("Enter city, town, or place name")
            try:
                results = self.location_svc.search_by_name(query)
            except Exception as exc:
                console.print(f"[red]Geocoding failed: {exc}[/red]")
                return
            if not results:
                console.print("[yellow]No matching locations found.[/yellow]")
                return
            table = Table(title="Matching Locations")
            table.add_column("#")
            table.add_column("Name")
            table.add_column("Region")
            table.add_column("Country")
            table.add_column("Coordinates")
            table.add_column("Timezone")
            for idx, loc in enumerate(results, start=1):
                table.add_row(
                    str(idx),
                    loc.name,
                    loc.admin1,
                    loc.country,
                    f"{loc.latitude:.4f}, {loc.longitude:.4f}",
                    loc.timezone,
                )
            console.print(table)
            sel = Prompt.ask("Select location number", default="1")
            try:
                chosen = results[int(sel) - 1]
            except (ValueError, IndexError):
                console.print("[red]Invalid selection.[/red]")
                return
            if Confirm.ask(f"Confirm {chosen.display_name} ({chosen.timezone})?", default=True):
                self.db.save_location(
                    name=chosen.name,
                    latitude=chosen.latitude,
                    longitude=chosen.longitude,
                    timezone_name=chosen.timezone,
                    country=chosen.country,
                    admin1=chosen.admin1,
                    source="geocoding",
                )
                console.print("[green]Location saved.[/green]")
        else:
            try:
                lat = validate_latitude(float(Prompt.ask("Enter latitude (-90 to 90)")))
                lon = validate_longitude(float(Prompt.ask("Enter longitude (-180 to 180)")))
                label = Prompt.ask("Optional location label", default="")
                chosen = self.location_svc.from_manual_coordinates(lat, lon, label=label)
                console.print(f"Resolved timezone: [cyan]{chosen.timezone}[/cyan]")
                self.db.save_location(
                    name=chosen.name,
                    latitude=chosen.latitude,
                    longitude=chosen.longitude,
                    timezone_name=chosen.timezone,
                    source="manual",
                )
                console.print("[green]Manual coordinates saved.[/green]")
            except ValueError as exc:
                console.print(f"[red]{exc}[/red]")

        if Confirm.ask("Configure Gmail sender/receiver now?", default=True):
            sender = Prompt.ask("Sender Gmail address", default=self.config.default_sender_gmail or "")
            receiver = Prompt.ask("Receiver email address", default=self.config.default_receiver_email or "")
            if not validate_email(sender) or not validate_email(receiver):
                console.print("[red]Invalid email address format.[/red]")
                return
            self.db.save_email_config(sender, receiver)
            if Confirm.ask("Enter/update Gmail App Password in keyring?", default=True):
                pwd = getpass("Enter Gmail App Password (hidden): ")
                if pwd:
                    store_gmail_password(sender, pwd)
                    console.print("[green]Gmail App Password stored securely in keyring.[/green]")

    def _require_location_and_email(self) -> Optional[tuple[dict, dict]]:
        loc = self.db.get_active_location()
        email_cfg = self.db.get_active_email_config()
        if not loc:
            console.print("[red]No active location configured. Use Option 1 first.[/red]")
            return None
        if not email_cfg:
            console.print("[red]No email configuration found. Use Option 1 first.[/red]")
            return None
        return loc, email_cfg

    def send_weather_report_now(self) -> None:
        ctx = self._require_location_and_email()
        if not ctx:
            return
        loc, email_cfg = ctx
        activity = Prompt.ask(
            "Activity focus",
            choices=["general", "walking", "cycling", "bike", "car", "exercise"],
            default="general",
        )
        if not Confirm.ask(
            f"Send weather report for {loc['name']} to {email_cfg['receiver_email']}?",
            default=True,
        ):
            return

        with console.status("Fetching Open-Meteo data & generating Groq briefing..."):
            weather = self.weather_svc.fetch_weather(loc["latitude"], loc["longitude"], loc["timezone"])
            aq = self.aq_svc.fetch_air_quality(loc["latitude"], loc["longitude"], loc["timezone"])
            rec = self.rec_engine.recommend_best_windows(weather["hourly_next_12"], activity=activity, air_quality=aq)
            ai_briefing = self.ai_svc.generate_briefing(loc["name"], weather, aq, rec)
            rendered = self.report_svc.render(loc, weather, aq, ai_briefing, self.config.groq_model)
            ok, msg = self.email_svc.send_email(
                sender_email=email_cfg["sender_email"],
                receiver_email=email_cfg["receiver_email"],
                subject=rendered["subject"],
                html_body=rendered["html_body"],
                text_body=rendered["text_body"],
            )

        self.db.record_delivery(
            recipient=email_cfg["receiver_email"],
            location_name=loc["name"],
            status="sent" if ok else "failed",
            subject=rendered["subject"],
            error_message=None if ok else msg,
        )
        if ok:
            console.print(f"[green]{msg}[/green]")
        else:
            console.print(f"[red]{msg}[/red]")

    def schedule_one_time_email(self) -> None:
        ctx = self._require_location_and_email()
        if not ctx:
            return
        loc, email_cfg = ctx
        try:
            date_str = validate_date_str(Prompt.ask("Date (YYYY-MM-DD)"))
            time_str = validate_time_str(Prompt.ask("Time (HH:MM 24-hour)"))
            tz_str = validate_timezone(Prompt.ask("Timezone", default=loc["timezone"]))
            activity = Prompt.ask(
                "Activity focus",
                choices=["general", "walking", "cycling", "bike", "car", "exercise"],
                default="general",
            )
            if not Confirm.ask(
                f"Schedule one-time email for {date_str} {time_str} ({tz_str})?", default=True
            ):
                return
            job_id = self.job_manager.schedule_one_time(
                location_id=loc["id"],
                sender_email=email_cfg["sender_email"],
                receiver_email=email_cfg["receiver_email"],
                run_date_str=date_str,
                run_time_str=time_str,
                timezone_name=tz_str,
                activity_type=activity,
            )
            console.print(f"[green]Scheduled one-time job: {job_id}[/green]")
            console.print("[dim]Note: This computer and agent process must remain running at delivery time.[/dim]")
        except Exception as exc:
            console.print(f"[red]Scheduling failed: {exc}[/red]")

    def schedule_daily_email(self) -> None:
        ctx = self._require_location_and_email()
        if not ctx:
            return
        loc, email_cfg = ctx
        try:
            time_str = validate_time_str(Prompt.ask("Daily time (HH:MM 24-hour)"))
            tz_str = validate_timezone(Prompt.ask("Timezone", default=loc["timezone"]))
            activity = Prompt.ask(
                "Activity focus",
                choices=["general", "walking", "cycling", "bike", "car", "exercise"],
                default="general",
            )
            if not Confirm.ask(
                f"Schedule daily email at {time_str} ({tz_str})?", default=True
            ):
                return
            job_id = self.job_manager.schedule_daily(
                location_id=loc["id"],
                sender_email=email_cfg["sender_email"],
                receiver_email=email_cfg["receiver_email"],
                run_time_str=time_str,
                timezone_name=tz_str,
                activity_type=activity,
            )
            console.print(f"[green]Scheduled daily job: {job_id}[/green]")
            console.print("[dim]Note: This computer and agent process must remain running at delivery time.[/dim]")
        except Exception as exc:
            console.print(f"[red]Scheduling failed: {exc}[/red]")

    def view_scheduled_emails(self) -> None:
        jobs = self.job_manager.list_jobs()
        if not jobs:
            console.print("[yellow]No active scheduled jobs.[/yellow]")
            return
        table = Table(title="Scheduled Weather Emails")
        table.add_column("Job ID")
        table.add_column("Type")
        table.add_column("Time")
        table.add_column("Timezone")
        table.add_column("Recipient")
        table.add_column("Next Execution")
        table.add_column("Last Status")
        for j in jobs:
            table.add_row(
                j["job_id"],
                j["schedule_type"],
                j["scheduled_time"],
                j["timezone"],
                j["recipient"],
                j.get("next_execution") or "N/A",
                j.get("last_delivery_status") or "Pending",
            )
        console.print(table)

    def cancel_scheduled_email(self) -> None:
        job_id = Prompt.ask("Enter Job ID to cancel").strip()
        if self.job_manager.cancel_job(job_id):
            console.print(f"[green]Cancelled job {job_id}.[/green]")
        else:
            console.print(f"[red]Job {job_id} not found.[/red]")

    def view_delivery_history(self) -> None:
        history = self.db.get_delivery_history(limit=20)
        if not history:
            console.print("[yellow]No delivery history recorded yet.[/yellow]")
            return
        table = Table(title="Email Delivery History")
        table.add_column("Delivered At")
        table.add_column("Location")
        table.add_column("Recipient")
        table.add_column("Status")
        table.add_column("Error")
        for h in history:
            table.add_row(
                h["delivered_at"],
                h["location_name"],
                h["recipient"],
                h["status"],
                h.get("error_message") or "",
            )
        console.print(table)

    def test_open_meteo(self) -> None:
        loc = self.db.get_active_location()
        lat = loc["latitude"] if loc else 11.0018
        lon = loc["longitude"] if loc else 76.9947
        tz = loc["timezone"] if loc else "Asia/Kolkata"
        try:
            w = self.weather_svc.fetch_weather(lat, lon, tz)
            aq = self.aq_svc.fetch_air_quality(lat, lon, tz)
            console.print(
                f"[green]Open-Meteo OK.[/green] Temp: {w['current']['temperature_c']} °C, "
                f"AQI: {aq.get('us_aqi', 'Unavailable')}"
            )
        except Exception as exc:
            console.print(f"[red]Open-Meteo test failed: {exc}[/red]")

    def test_groq(self) -> None:
        ok, msg = self.ai_svc.test_connection()
        color = "green" if ok else "red"
        console.print(f"[{color}]{msg}[/{color}]")

    def test_gmail(self) -> None:
        email_cfg = self.db.get_active_email_config()
        if not email_cfg:
            console.print("[red]No email configured. Use Option 1 first.[/red]")
            return
        ok, msg = self.email_svc.test_connection(email_cfg["sender_email"])
        color = "green" if ok else "red"
        console.print(f"[{color}]{msg}[/{color}]")

    def view_current_weather(self) -> None:
        loc = self.db.get_active_location()
        if not loc:
            console.print("[red]No active location configured. Use Option 1 first.[/red]")
            return
        w = self.weather_svc.fetch_weather(loc["latitude"], loc["longitude"], loc["timezone"])
        aq = self.aq_svc.fetch_air_quality(loc["latitude"], loc["longitude"], loc["timezone"])
        cur = w["current"]
        table = Table(title=f"Current Weather: {loc['name']}")
        table.add_column("Field", style="bold")
        table.add_column("Value")
        table.add_row("Observed", str(w["observed_at"]))
        table.add_row("Condition", str(cur["condition"]))
        table.add_row("Temperature", f"{cur['temperature_c']} °C (feels like {cur['apparent_temperature_c']} °C)")
        table.add_row("Humidity", f"{cur['humidity_pct']}%")
        table.add_row("Wind", f"{cur['wind_speed_kmh']} km/h {cur['wind_direction_compass']}, gusts {cur['wind_gusts_kmh']} km/h")
        table.add_row("Surface Pressure", f"{cur['surface_pressure_hpa']} hPa")
        table.add_row("Visibility", f"{cur['visibility_km']} km")
        aqi_str = f"US AQI {aq['us_aqi']} ({aq['us_aqi_category']})" if aq["available"] else "Unavailable"
        table.add_row("Air Quality", aqi_str)
        console.print(table)

    def settings_menu(self) -> None:
        console.print(Panel("Settings", style="cyan"))
        console.print(f"Groq API Key: {mask_secret(self.config.groq_api_key)}")
        console.print(f"Groq Model: {self.config.groq_model}")
        email_cfg = self.db.get_active_email_config()
        if email_cfg:
            pwd = get_gmail_password(email_cfg["sender_email"])
            console.print(f"Sender Gmail: {email_cfg['sender_email']} (Password: {mask_secret(pwd)})")
            console.print(f"Receiver Email: {email_cfg['receiver_email']}")

        if Confirm.ask("Update Groq API key?", default=False):
            key = getpass("Enter Groq API Key (hidden): ").strip()
            if key:
                self.config.update_env_var("GROQ_API_KEY", key)
                self.config.reload()
                console.print("[green]Groq API key updated.[/green]")

        if Confirm.ask("Update Groq Model?", default=False):
            model = Prompt.ask("Enter Groq Model ID", default=self.config.groq_model).strip()
            if model:
                self.config.update_env_var("GROQ_MODEL", model)
                self.config.reload()
                console.print("[green]Groq model updated.[/green]")

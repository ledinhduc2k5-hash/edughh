from pathlib import Path

from nicegui import app, ui

from view.pages.dashboard import (
    show_access_requests,
    show_accounts,
    show_admin_dashboard,
    show_ai_training,
    show_cameras,
    show_catalog,
    show_device_status,
    show_exam_report,
    show_incidents,
    show_monitoring,
    show_reports,
    show_schedule,
    show_security,
    show_settings,
    show_violations,
)
from view.pages.signin import show_signin
from view.pages.signup import show_signup


BASE_DIR = Path(__file__).resolve().parent
app.add_static_files("/asset", str(BASE_DIR / "view" / "asset"))


@ui.page("/")
def index():
    ui.navigate.to("/signin")


@ui.page("/signin")
def signin_page():
    show_signin()


@ui.page("/signup")
def signup_page():
    show_signup()


@ui.page("/dashboard")
def dashboard_page():
    show_monitoring()


@ui.page("/admin")
def admin_page():
    show_admin_dashboard()


@ui.page("/monitoring")
def monitoring_page():
    show_monitoring()


@ui.page("/violations")
def violations_page():
    show_violations()


@ui.page("/reports")
def reports_page():
    show_reports()


@ui.page("/settings")
def settings_page():
    show_settings()


@ui.page("/accounts")
def accounts_page():
    show_accounts()


@ui.page("/catalog")
def catalog_page():
    show_catalog()


@ui.page("/cameras")
def cameras_page():
    show_cameras()


@ui.page("/ai-training")
def ai_training_page():
    show_ai_training()


@ui.page("/access-requests")
def access_requests_page():
    show_access_requests()


@ui.page("/security")
def security_page():
    show_security()


@ui.page("/device-status")
def device_status_page():
    show_device_status()


@ui.page("/incidents")
def incidents_page():
    show_incidents()


@ui.page("/exam-report")
def exam_report_page():
    show_exam_report()


@ui.page("/schedule")
def schedule_page():
    show_schedule()


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="EduWatch VNUA", port=8081, reload=False, storage_secret="eduwatch-vnua")

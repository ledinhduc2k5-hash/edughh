import hashlib
import sqlite3
from pathlib import Path

from nicegui import app, ui

from view.pages.dashboard import default_route_for_role, ensure_schema


DB_PATH = Path(__file__).resolve().parents[2] / "data_model" / "eduwatch.db"


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def login_user(teacher_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            """
            SELECT id, ma_giang_vien, password, role, ho_ten
            FROM Users
            WHERE ma_giang_vien = ? AND status = 1
            """,
            (teacher_id,),
        ).fetchone()


def show_signin():
    ensure_schema()
    ui.add_head_html(
        """
        <link href="https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&family=Public+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
        """
    )

    ui.add_css(
        """
        :root {
            --ew-green: #58c573;
            --ew-green-dark: #309b50;
            --ew-text: #07101d;
            --ew-field: #e5e8e6;
        }
        body {
            margin: 0;
            background: #f7faf8;
            color: var(--ew-text);
            font-family: 'Public Sans', sans-serif;
        }
        .brand-font { font-family: 'Manrope', sans-serif; }
        .signin-shell {
            min-height: 100vh;
            width: 100%;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 54px 56px;
        }
        .signin-layout {
            width: min(1120px, 100%);
            display: grid;
            grid-template-columns: minmax(440px, 1.18fr) 432px;
            gap: 70px;
            align-items: center;
        }
        .brand-mark {
            width: 46px;
            height: 46px;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 8px;
            background: var(--ew-green);
            box-shadow: 0 9px 18px rgba(88, 197, 115, 0.22);
        }
        .brand-name {
            color: var(--ew-green);
            font-size: 28px;
            font-weight: 800;
        }
        .hero-title {
            margin: 30px 0 0;
            font-size: clamp(34px, 4.1vw, 48px);
            font-weight: 800;
            line-height: 1.14;
            letter-spacing: 0;
        }
        .hero-title-accent {
            display: block;
            color: var(--ew-green);
        }
        .hero-copy {
            max-width: 510px;
            margin-top: 20px;
            color: #19231f;
            font-size: 20px;
            line-height: 1.55;
            font-weight: 500;
        }
        .image-placeholder {
            width: 100%;
            max-width: 508px;
            aspect-ratio: 508 / 380;
            margin-top: 34px;
            border-radius: 14px;
            background: #ffffff;
            border: 1px solid #e2e7e4;
            box-shadow: 0 24px 38px rgba(0, 0, 0, 0.12);
            overflow: hidden;
        }
        .image-placeholder::before {
            content: "";
            display: block;
            width: 16px;
            height: 16px;
            margin: 8px;
            border-radius: 2px;
            background: linear-gradient(135deg, #d4ddd8 50%, #eff4f1 50%);
        }
        .login-card {
            width: 432px;
            min-height: 666px;
            padding: 50px 46px 46px;
            border-radius: 22px;
            background: #ffffff;
            box-shadow: 0 28px 58px rgba(38, 82, 57, 0.13);
        }
        .login-title {
            text-align: center;
            font-size: 27px;
            font-weight: 800;
            line-height: 1.08;
            text-transform: uppercase;
        }
        .login-subtitle {
            margin-top: 16px;
            text-align: center;
            color: #17231d;
            font-size: 16px;
            font-weight: 500;
        }
        .login-form { margin-top: 48px; }
        .field-label {
            margin: 0 0 8px 4px;
            color: #16211c;
            font-size: 14px;
            font-weight: 700;
        }
        .flat-field .q-field__control {
            min-height: 57px !important;
            height: 57px !important;
            border-radius: 11px !important;
            background: var(--ew-field) !important;
        }
        .flat-field .q-field__control::before,
        .flat-field .q-field__control::after { display: none !important; }
        .flat-field .q-field__native,
        .flat-field .q-field__input {
            color: #4d5953 !important;
            font-size: 15px !important;
            font-weight: 600;
        }
        .flat-field .q-field__marginal {
            height: 57px !important;
            color: #6f7e76 !important;
        }
        .login-options {
            margin-top: 18px;
            align-items: center;
            justify-content: space-between;
        }
        .remember-check .q-checkbox__label {
            color: var(--ew-green-dark);
            font-size: 13px;
            font-weight: 700;
        }
        .remember-check .q-checkbox__inner { font-size: 31px; }
        .primary-login-btn {
            width: 100%;
            height: 59px;
            margin-top: 38px;
            border-radius: 9px;
            background: var(--ew-green) !important;
            color: #ffffff !important;
            font-size: 17px;
            font-weight: 800;
            box-shadow: 0 11px 18px rgba(88, 197, 115, 0.23);
        }
        .divider-row {
            margin: 24px 0 26px;
            align-items: center;
            gap: 13px;
            color: #5b665f;
            font-size: 10px;
            font-weight: 800;
            letter-spacing: .08em;
        }
        .outline-signup-btn {
            width: 100%;
            height: 63px;
            border-radius: 9px;
            color: var(--ew-green-dark) !important;
            font-size: 16px;
            font-weight: 800;
        }
        .outline-signup-btn::before { border: 2px solid var(--ew-green) !important; }
        @media (max-width: 980px) {
            .signin-shell { padding: 28px 18px; align-items: flex-start; }
            .signin-layout { grid-template-columns: 1fr; gap: 32px; }
            .login-card { width: 100%; min-height: auto; padding: 36px 24px; }
            .hero-title { font-size: 34px; }
            .image-placeholder { max-width: none; }
        }
        """
    )

    teacher_id = None
    password = None

    def submit_login():
        ma_giang_vien = (teacher_id.value or "").strip()
        raw_password = password.value or ""

        if not ma_giang_vien or not raw_password:
            ui.notify("Vui lòng nhập mã giảng viên và mật khẩu", color="warning")
            return

        user = login_user(ma_giang_vien)
        if not user or user[2] != hash_password(raw_password):
            ui.notify("Mã giảng viên hoặc mật khẩu không đúng", color="negative")
            return

        app.storage.user["current_user"] = {
            "id": user[0],
            "teacher_id": user[1],
            "role": user[3],
            "full_name": user[4],
        }
        ui.notify(f"Đăng nhập thành công: {user[4]}", color="positive")
        ui.navigate.to(default_route_for_role(user[3]))

    with ui.element("main").classes("signin-shell"):
        with ui.element("section").classes("signin-layout"):
            with ui.element("div").classes("left-panel"):
                with ui.row().classes("items-center gap-3"):
                    with ui.element("div").classes("brand-mark"):
                        ui.icon("school").classes("text-2xl text-white")
                    ui.label("EduWatch VNUA").classes("brand-font brand-name")

                with ui.element("h1").classes("brand-font hero-title"):
                    ui.html("Kiến tạo tương lai<br><span class='hero-title-accent'>số hóa giáo dục</span>")

                ui.label(
                    "Hệ thống giám sát và quản lý đào tạo hiện đại dành cho giảng viên Học viện Nông nghiệp Việt Nam"
                ).classes("hero-copy")

                ui.element("div").classes("image-placeholder")

            with ui.element("div").classes("login-card"):
                ui.label("ĐĂNG NHẬP HỆ THỐNG").classes("brand-font login-title")
                ui.label("Cổng thông tin Giám sát Đào tạo").classes("login-subtitle")

                with ui.element("div").classes("login-form"):
                    with ui.column().classes("w-full gap-0"):
                        ui.label("Mã giảng viên").classes("field-label")
                        teacher_id = (
                            ui.input(placeholder="Nhập mã số giảng viên")
                            .classes("w-full flat-field")
                            .props("outlined dense prepend-icon=person")
                        )

                    with ui.column().classes("w-full gap-0 mt-6"):
                        ui.label("Mật khẩu").classes("field-label")
                        password = (
                            ui.input(placeholder="••••••••", password=True, password_toggle_button=True)
                            .classes("w-full flat-field")
                            .props("outlined dense prepend-icon=lock")
                        )

                    with ui.row().classes("login-options"):
                        ui.checkbox("Ghi nhớ").classes("remember-check")
                        ui.link("Quên mật khẩu?", "#").classes(
                            "text-[#309b50] font-bold text-[12px] no-underline hover:underline"
                        )

                    ui.button("ĐĂNG NHẬP", on_click=submit_login).classes("primary-login-btn")

                    with ui.row().classes("divider-row"):
                        ui.separator().classes("col opacity-40")
                        ui.label("HOẶC")
                        ui.separator().classes("col opacity-40")

                    ui.button("Tạo tài khoản mới", on_click=lambda: ui.navigate.to("/signup")).props(
                        "outline"
                    ).classes("outline-signup-btn")


if __name__ in {"__main__", "__mp_main__"}:
    show_signin()
    ui.run(title="EduWatch VNUA - Đăng nhập", reload=False)

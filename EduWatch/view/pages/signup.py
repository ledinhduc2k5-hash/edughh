import hashlib
import re
import sqlite3
from pathlib import Path

from nicegui import ui


DB_PATH = Path(__file__).resolve().parents[2] / "data_model" / "eduwatch.db"


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def register_user(data: dict):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO Users (
                ma_giang_vien, password, role, ho_ten, ngay_sinh,
                gioi_tinh, email, so_dien_thoai
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["teacher_id"],
                hash_password(data["password"]),
                1,
                data["fullname"],
                data["dob"],
                data["gender"],
                data["email"],
                data["phone"],
            ),
        )


def password_checks(password: str) -> dict[str, bool]:
    return {
        "length": len(password) >= 8,
        "upper": bool(re.search(r"[A-Z]", password)),
        "lower": bool(re.search(r"[a-z]", password)),
        "number": bool(re.search(r"\d", password)),
        "special": bool(re.search(r"[!@#$%^&*(),.?\":{}|<>]", password)),
    }


def is_strong_password(password: str) -> bool:
    return all(password_checks(password).values())


def show_signup():
    ui.add_head_html(
        """
        <link href="https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&family=Public+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
        """
    )

    ui.add_css(
        """
        :root {
            --ew-green: #35b86d;
            --ew-green-dark: #1f7f43;
            --ew-text: #424c45;
            --ew-muted: #8c9690;
            --ew-field: #eef1ef;
            --ew-error: #ba1a1a;
        }

        body {
            margin: 0;
            background: #f7faf8;
            color: var(--ew-text);
            font-family: 'Public Sans', sans-serif;
        }

        .brand-font {
            font-family: 'Manrope', sans-serif;
        }

        .signup-shell {
            min-height: 100vh;
            width: 100%;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 54px 56px;
        }

        .signup-card {
            width: min(920px, 100%);
            min-height: 626px;
            display: grid;
            grid-template-columns: 300px 1fr;
            overflow: hidden;
            border-radius: 10px;
            background: #ffffff;
            box-shadow: 0 22px 44px rgba(25, 65, 43, 0.11);
        }

        .signup-banner {
            position: relative;
            min-height: 626px;
            padding: 38px 32px;
            color: #ffffff;
            background: linear-gradient(145deg, #61c878 0%, #237b3e 100%);
            overflow: hidden;
        }

        .banner-blob-one,
        .banner-blob-two,
        .banner-person {
            position: absolute;
            background: rgba(255, 255, 255, 0.12);
            pointer-events: none;
        }

        .banner-blob-one {
            width: 96px;
            height: 96px;
            right: -28px;
            bottom: 40px;
            border-radius: 50%;
        }

        .banner-blob-two {
            width: 72px;
            height: 72px;
            right: 28px;
            bottom: 40px;
            border-radius: 50%;
        }

        .banner-person {
            left: 150px;
            bottom: 0;
            width: 22px;
            height: 64px;
            border-radius: 8px 8px 0 0;
        }

        .banner-person::before {
            content: "";
            position: absolute;
            top: -32px;
            left: 5px;
            width: 24px;
            height: 24px;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.12);
        }

        .form-side {
            padding: 48px 46px;
        }

        .form-title {
            margin-bottom: 38px;
            text-align: center;
            color: #3f4a43;
            font-size: 22px;
            font-weight: 800;
            line-height: 1;
            text-transform: uppercase;
        }

        .form-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            column-gap: 30px;
            row-gap: 22px;
        }

        .field-label {
            margin: 0 0 6px 4px;
            color: #626d67;
            font-size: 13px;
            font-weight: 800;
        }

        .flat-input .q-field__control {
            min-height: 43px !important;
            height: 43px !important;
            border-radius: 9px !important;
            background: var(--ew-field) !important;
            color: #4f5a54 !important;
        }

        .flat-input .q-field__control::before,
        .flat-input .q-field__control::after {
            display: none !important;
        }

        .flat-input .q-field__native,
        .flat-input .q-field__input {
            color: #4f5a54 !important;
            font-size: 14px !important;
            font-weight: 600;
        }

        .flat-input .q-field__marginal {
            color: #85918a !important;
            height: 43px !important;
        }

        .valid-field .q-field__control {
            box-shadow: 0 0 0 2px #35b86d inset !important;
        }

        .submit-btn {
            width: 100%;
            height: 51px;
            margin-top: 38px;
            border-radius: 8px;
            background: #57c573 !important;
            color: #ffffff !important;
            font-size: 15px;
            font-weight: 800;
            letter-spacing: .02em;
            box-shadow: 0 12px 20px rgba(53, 184, 109, 0.24);
        }

        .login-row {
            margin-top: 20px;
            justify-content: center;
            gap: 6px;
            color: #9aa39e;
            font-size: 13px;
            font-weight: 600;
        }

        .password-rules {
            grid-column: span 2;
            margin-top: -14px;
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 6px 24px;
            padding: 10px 14px;
            border-radius: 10px;
            background: #f6f8f7;
        }

        .status-note {
            font-size: 11px;
            margin-left: 4px;
        }

        @media (max-width: 760px) {
            .signup-shell {
                padding: 28px 18px;
                align-items: flex-start;
            }

            .signup-card {
                grid-template-columns: 1fr;
                min-height: auto;
            }

            .signup-banner {
                display: none;
            }

            .form-side {
                padding: 30px 22px;
            }

            .form-grid,
            .password-rules {
                grid-template-columns: 1fr;
            }

            .password-rules {
                grid-column: span 1;
            }
        }
        """
    )

    fields = {}
    status = {}

    def normalize_phone():
        cleaned = re.sub(r"\D", "", fields["phone"].value or "")[:10]
        if cleaned != fields["phone"].value:
            fields["phone"].value = cleaned
            fields["phone"].update()

        if len(cleaned) == 10:
            status["phone_note"].text = "Số điện thoại hợp lệ!"
            status["phone_note"].classes(replace="status-note text-[#1f7f43] italic")
        else:
            status["phone_note"].text = "Số điện thoại gồm 10 chữ số tại Việt Nam (VD: 0987...)"
            status["phone_note"].classes(replace="status-note text-gray-400 italic")
        status["phone_note"].update()

    def update_email_state():
        value = (fields["email"].value or "").strip()
        valid = value.endswith("@vnua.edu.vn")
        if valid:
            status["email_check"].classes(remove="hidden")
            status["email_error"].classes(add="hidden")
            fields["email"].classes(add="valid-field")
        else:
            status["email_check"].classes(add="hidden")
            fields["email"].classes(remove="valid-field")
            if len(value) > 5:
                status["email_error"].classes(remove="hidden")
            else:
                status["email_error"].classes(add="hidden")

    def update_gender_icon():
        icon = {"Nam": "male", "Nữ": "female", "Khác": "transgender"}[fields["gender"].value]
        status["gender_icon"].name = icon
        status["gender_icon"].update()

    def check_password_match():
        confirm_value = fields["confirm_password"].value or ""
        password_value = fields["password"].value or ""
        if confirm_value and confirm_value != password_value:
            status["match_error"].classes(remove="hidden")
        else:
            status["match_error"].classes(add="hidden")

    def update_password_state():
        if fields["password"].value:
            status["password_rules"].classes(remove="hidden")
        else:
            status["password_rules"].classes(add="hidden")

        values = password_checks(fields["password"].value or "")
        for key, passed in values.items():
            icon, label = status[f"password_{key}"]
            icon.name = "check_circle" if passed else "circle"
            icon.classes(replace="text-[14px] text-[#1f7f43]" if passed else "text-[14px] text-[#ba1a1a]")
            label.classes(replace="text-[11px] text-[#1f7f43]" if passed else "text-[11px] text-[#ba1a1a]")
            icon.update()
            label.update()

        check_password_match()

    def submit_signup():
        data = {name: (field.value or "").strip() for name, field in fields.items()}

        if any(not value for value in data.values()):
            ui.notify("Vui lòng nhập đầy đủ thông tin", color="warning")
            return

        if not data["email"].endswith("@vnua.edu.vn"):
            ui.notify("Email phải kết thúc bằng @vnua.edu.vn", color="negative")
            return

        if not re.fullmatch(r"0\d{9}", data["phone"]):
            ui.notify("Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0", color="negative")
            return

        if not is_strong_password(data["password"]):
            ui.notify("Mật khẩu cần ít nhất 8 ký tự, có chữ hoa, chữ thường, số và ký tự đặc biệt", color="negative")
            return

        if data["password"] != data["confirm_password"]:
            ui.notify("Mật khẩu xác nhận không khớp", color="negative")
            return

        try:
            register_user(data)
        except sqlite3.IntegrityError:
            ui.notify("Mã giảng viên hoặc email đã tồn tại", color="negative")
            return

        ui.notify("Đăng ký thành công, đang chuyển sang trang đăng nhập...", color="positive")
        ui.timer(1.2, lambda: ui.navigate.to("/signin"), once=True)

    def input_field(key: str, label: str, placeholder: str, icon: str, *, password: bool = False):
        with ui.column().classes("w-full gap-0"):
            ui.label(label).classes("field-label")
            fields[key] = (
                ui.input(
                    placeholder=placeholder,
                    password=password,
                    password_toggle_button=password,
                )
                .classes("w-full flat-input")
                .props(f"outlined dense prepend-icon={icon}")
            )
        return fields[key]

    with ui.element("main").classes("signup-shell"):
        with ui.element("section").classes("signup-card"):
            with ui.element("aside").classes("signup-banner"):
                with ui.row().classes("items-center gap-2 mb-10"):
                    ui.icon("school").classes("text-3xl text-white")
                    ui.label("EduWatch VNUA").classes("brand-font text-lg font-extrabold")

                ui.label("Chào mừng đến").classes("brand-font text-[29px] font-extrabold leading-tight")
                ui.label("với hệ thống").classes("brand-font text-[29px] font-extrabold leading-tight")
                ui.label("AI quản trị học").classes("brand-font text-[29px] font-extrabold leading-tight")
                ui.label("tập và thi cử").classes("brand-font text-[29px] font-extrabold leading-tight mb-5")
                ui.label(
                    "Tham gia cộng đồng giảng viên tại Học viện Nông nghiệp Việt Nam để quản lý và theo dõi tiến độ đào tạo hiệu quả hơn"
                ).classes("text-white/80 text-[13px] leading-[1.75] font-semibold")

                ui.element("div").classes("banner-blob-one")
                ui.element("div").classes("banner-blob-two")
                ui.element("div").classes("banner-person")

            with ui.element("div").classes("form-side"):
                ui.label("ĐĂNG KÝ TÀI KHOẢN").classes("brand-font form-title")

                with ui.element("div").classes("form-grid"):
                    input_field("teacher_id", "Mã giảng viên", "VD: GV12345", "badge")
                    input_field("fullname", "Họ và tên", "Nguyễn Văn A", "person")

                    with ui.column().classes("w-full gap-0"):
                        ui.label("Ngày sinh").classes("field-label")
                        fields["dob"] = (
                            ui.input()
                            .classes("w-full flat-input")
                            .props("outlined dense type=date prepend-icon=calendar_today")
                        )

                    with ui.column().classes("w-full gap-0"):
                        ui.label("Giới tính").classes("field-label")
                        with ui.element("div").classes("relative"):
                            status["gender_icon"] = ui.icon("male").classes(
                                "absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 z-10"
                            )
                            fields["gender"] = (
                                ui.select(["Nam", "Nữ", "Khác"], value="Nam", on_change=update_gender_icon)
                                .classes("w-full flat-input pl-7")
                                .props("outlined dense")
                            )

                    with ui.column().classes("w-full gap-0"):
                        ui.label("Email").classes("field-label")
                        with ui.element("div").classes("relative"):
                            fields["email"] = (
                                ui.input(placeholder="example@vnua.edu.vn", on_change=update_email_state)
                                .classes("w-full flat-input")
                                .props("outlined dense prepend-icon=mail")
                            )
                            fields["email"].on("update:model-value", lambda _: update_email_state())
                            status["email_check"] = ui.icon("check_circle").classes(
                                "hidden absolute right-3 top-1/2 -translate-y-1/2 text-[#1f7f43]"
                            )
                        status["email_error"] = ui.label("Email phải kết thúc bằng @vnua.edu.vn").classes(
                            "hidden status-note text-[#ba1a1a]"
                        )

                    with ui.column().classes("w-full gap-0"):
                        ui.label("Số điện thoại").classes("field-label")
                        fields["phone"] = (
                            ui.input(placeholder="0987xxxxxx", on_change=normalize_phone)
                            .classes("w-full flat-input")
                            .props("outlined dense prepend-icon=call maxlength=10")
                        )
                        fields["phone"].on("update:model-value", lambda _: normalize_phone())
                        status["phone_note"] = ui.label("").classes("hidden")

                    input_field("password", "Mật khẩu", "••••••••", "lock", password=True)
                    input_field("confirm_password", "Nhập lại mật khẩu", "••••••••", "lock_reset", password=True)

                    status["password_rules"] = ui.element("div").classes("password-rules hidden")
                    with status["password_rules"]:
                        for key, text in [
                            ("length", "Ít nhất 8 ký tự"),
                            ("upper", "Có chữ Hoa (A-Z)"),
                            ("lower", "Có chữ thường (a-z)"),
                            ("number", "Có con số (0-9)"),
                            ("special", "Ký tự đặc biệt (@, #...)"),
                        ]:
                            with ui.row().classes("items-center gap-1"):
                                icon = ui.icon("circle").classes("text-[14px] text-[#ba1a1a]")
                                label = ui.label(text).classes("text-[11px] text-[#ba1a1a]")
                                status[f"password_{key}"] = (icon, label)

                fields["password"].on("update:model-value", lambda _: update_password_state())
                fields["confirm_password"].on("update:model-value", lambda _: check_password_match())
                status["match_error"] = ui.label("Mật khẩu xác nhận không trùng khớp!").classes(
                    "hidden status-note text-[#ba1a1a] mt-1"
                )

                ui.button("ĐĂNG KÝ", on_click=submit_signup).classes("submit-btn")

                with ui.row().classes("login-row"):
                    ui.label("Đã có tài khoản?")
                    ui.link("Quay lại Đăng nhập", "/signin").classes(
                        "text-[#35b86d] font-extrabold no-underline hover:underline"
                    )


if __name__ in {"__main__", "__mp_main__"}:
    show_signup()
    ui.run(title="EduWatch VNUA - Đăng ký", port=8081, reload=False)

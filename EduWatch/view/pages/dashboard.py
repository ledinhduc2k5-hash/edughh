import csv
import hashlib
import io
import json
import sqlite3
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from nicegui import app, ui


BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data_model" / "eduwatch.db"
REPORT_DIR = BASE_DIR / "generated_reports"
YOLO_DATASET_DIR = BASE_DIR / "AI_model" / "datasets" / "eduwatch_yolo"

ROLES = {0: "Admin", 1: "Giảng viên", 2: "Bảo vệ/Kỹ thuật"}
ROLE_ADMIN = 0
ROLE_TEACHER = 1
ROLE_GUARD = 2

VIOLATION_TYPES = [
    "Sử dụng điện thoại",
    "Trao đổi bài",
    "Sử dụng tài liệu",
    "Đi muộn",
    "Không tập trung",
    "Ngủ trong giờ học",
    "Mất trật tự",
]

CAMERA_POSITIONS = [
    "Cam 01 - Góc bảng",
    "Cam 02 - Cuối lớp",
    "Cam 03 - Góc nghiêng trái",
    "Cam 04 - Góc nghiêng phải",
    "Cam 05 - Toàn cảnh 360/Fish-eye",
]

BUILDINGS = ["Nguyễn Đăng", "Khu A", "Khu B", "Khu C", "Giảng đường E"]
ROOMS = ["ND-202", "ND-305", "A-101", "B-204", "C-301"]

SAMPLE_VIOLATIONS = [
    {
        "id": "VNUA-2901",
        "type": "Sử dụng điện thoại",
        "room": "Nguyễn Đăng - ND-202",
        "camera": "Cam 02 - Cuối lớp",
        "time": "10:45 AM - 24/05/2024",
        "confidence": 0.94,
        "status": "Chờ xác nhận",
    },
    {
        "id": "VNUA-2895",
        "type": "Trao đổi bài",
        "room": "Nguyễn Đăng - ND-202",
        "camera": "Cam 01 - Góc bảng",
        "time": "09:12 AM - 24/05/2024",
        "confidence": 0.82,
        "status": "Chờ xác nhận",
    },
    {
        "id": "VNUA-2882",
        "type": "Mất trật tự",
        "room": "Khu B - B-204",
        "camera": "Cam 03 - Góc nghiêng trái",
        "time": "08:30 AM - 24/05/2024",
        "confidence": 0.65,
        "status": "Đã duyệt",
    },
]


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def execute(query: str, params: tuple = ()):
    with connect() as conn:
        conn.execute(query, params)
        conn.commit()


def fetch_all(query: str, params: tuple = ()):
    with connect() as conn:
        return conn.execute(query, params).fetchall()


def fetch_one(query: str, params: tuple = ()):
    with connect() as conn:
        return conn.execute(query, params).fetchone()


def ensure_schema():
    YOLO_DATASET_DIR.mkdir(parents=True, exist_ok=True)
    for subdir in ["images/train", "images/val", "labels/train", "labels/val", "runs"]:
        (YOLO_DATASET_DIR / subdir).mkdir(parents=True, exist_ok=True)

    data_yaml = YOLO_DATASET_DIR / "data.yaml"
    if not data_yaml.exists():
        data_yaml.write_text(
            "path: .\n"
            "train: images/train\n"
            "val: images/val\n"
            f"names: {json.dumps(VIOLATION_TYPES, ensure_ascii=False)}\n",
            encoding="utf-8",
        )

    with connect() as conn:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_giang_vien TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role INTEGER NOT NULL DEFAULT 1,
                ho_ten TEXT NOT NULL,
                ngay_sinh TEXT,
                gioi_tinh TEXT,
                email TEXT UNIQUE,
                so_dien_thoai TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status INTEGER DEFAULT 1
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Buildings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten_toa TEXT UNIQUE NOT NULL,
                khu_vuc TEXT,
                status INTEGER DEFAULT 1
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                building_id INTEGER,
                room_code TEXT UNIQUE NOT NULL,
                ten_phong TEXT,
                room_type TEXT DEFAULT 'Phòng thường',
                primary_cam_id INTEGER,
                camera_list TEXT DEFAULT '[]',
                status INTEGER DEFAULT 1
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Cameras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id INTEGER,
                room_code TEXT,
                ten_camera TEXT NOT NULL,
                vi_tri_goc TEXT NOT NULL,
                source_type TEXT DEFAULT 'rtsp',
                source_url TEXT,
                status TEXT DEFAULT 'online',
                ai_enabled INTEGER DEFAULT 1,
                active_model_id INTEGER,
                target_fps INTEGER DEFAULT 30,
                resolution TEXT DEFAULT '1280x720'
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten_mon TEXT UNIQUE NOT NULL,
                ma_mon TEXT,
                khoa_vien TEXT
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Faculties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten_khoa TEXT UNIQUE NOT NULL
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Classes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten_lop TEXT UNIQUE NOT NULL,
                faculty_id INTEGER
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_sinh_vien TEXT UNIQUE,
                ho_ten TEXT,
                class_id INTEGER,
                faculty_id INTEGER
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Exam_Schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER,
                room_id INTEGER,
                teacher_id INTEGER,
                exam_date TEXT,
                start_time TEXT,
                end_time TEXT,
                shift_name TEXT,
                class_list TEXT DEFAULT '[]'
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Violation_Logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                violation_code TEXT UNIQUE,
                loai_vi_pham TEXT NOT NULL,
                thoi_gian TEXT,
                building_name TEXT,
                room_code TEXT,
                camera_name TEXT,
                image_path TEXT,
                video_path TEXT,
                confidence REAL,
                status TEXT DEFAULT 'Chờ xác nhận',
                confirmed_by INTEGER,
                teacher_note TEXT,
                included_in_report INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Exam_Reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_code TEXT UNIQUE,
                schedule_id INTEGER,
                teacher_id INTEGER,
                pdf_path TEXT,
                excel_path TEXT,
                teacher_notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS AI_Models (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_name TEXT NOT NULL,
                model_type TEXT DEFAULT 'YOLO',
                model_path TEXT,
                dataset_path TEXT,
                accuracy REAL,
                map_score REAL,
                is_active INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Training_Jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_name TEXT NOT NULL,
                model_type TEXT DEFAULT 'YOLO',
                dataset_path TEXT,
                target_classes TEXT,
                status TEXT DEFAULT 'Chờ huấn luyện',
                progress INTEGER DEFAULT 0,
                loss REAL,
                accuracy REAL,
                map_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Access_Requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guard_user_id INTEGER,
                building_name TEXT,
                room_code TEXT,
                reason TEXT,
                status TEXT DEFAULT 'Chờ duyệt',
                approved_by INTEGER,
                approved_until TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Incident_Reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reporter_id INTEGER,
                building_name TEXT,
                room_code TEXT,
                camera_name TEXT,
                issue_type TEXT,
                description TEXT,
                status TEXT DEFAULT 'Mới',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS System_Settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                setting_key TEXT UNIQUE,
                setting_value TEXT
            )
            """
        )

        def ensure_column(table: str, column: str, definition: str):
            existing = {row["name"] for row in c.execute(f"PRAGMA table_info({table})").fetchall()}
            if column not in existing:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

        for table, columns in {
            "Buildings": [("khu_vuc", "TEXT"), ("status", "INTEGER DEFAULT 1")],
            "Rooms": [
                ("room_code", "TEXT"),
                ("ten_phong", "TEXT"),
                ("room_type", "TEXT DEFAULT 'Phòng thường'"),
                ("primary_cam_id", "INTEGER"),
                ("camera_list", "TEXT DEFAULT '[]'"),
                ("status", "INTEGER DEFAULT 1"),
            ],
            "Cameras": [
                ("room_code", "TEXT"),
                ("ten_camera", "TEXT"),
                ("source_type", "TEXT DEFAULT 'rtsp'"),
                ("source_url", "TEXT"),
                ("ai_enabled", "INTEGER DEFAULT 1"),
                ("active_model_id", "INTEGER"),
                ("target_fps", "INTEGER DEFAULT 30"),
                ("resolution", "TEXT DEFAULT '1280x720'"),
            ],
            "Violation_Logs": [
                ("violation_code", "TEXT"),
                ("building_name", "TEXT"),
                ("room_code", "TEXT"),
                ("camera_name", "TEXT"),
                ("video_path", "TEXT"),
                ("status", "TEXT DEFAULT 'Chờ xác nhận'"),
                ("confirmed_by", "INTEGER"),
                ("teacher_note", "TEXT"),
                ("included_in_report", "INTEGER DEFAULT 0"),
            ],
            "Users": [
                ("created_at", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
                ("status", "INTEGER DEFAULT 1"),
            ],
        }.items():
            for column, definition in columns:
                ensure_column(table, column, definition)

        users = [
            ("AD001", hash_password("admin123"), 0, "Admin VNUA", "admin@vnua.edu.vn", "0900000001"),
            ("GV123", hash_password("gv123"), 1, "Nguyễn Văn A", "gv123@vnua.edu.vn", "0900000002"),
            ("BV001", hash_password("bv123"), 2, "Bảo vệ Nguyễn Đăng", "bv001@vnua.edu.vn", "0900000003"),
        ]
        c.executemany(
            """
            INSERT OR IGNORE INTO Users
            (ma_giang_vien, password, role, ho_ten, email, so_dien_thoai)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            users,
        )

        for name in BUILDINGS:
            c.execute("INSERT OR IGNORE INTO Buildings (ten_toa, khu_vuc) VALUES (?, ?)", (name, "VNUA"))

        for faculty in ["Khoa Công nghệ thông tin", "Khoa Kinh tế", "Khoa Thú y"]:
            c.execute("INSERT OR IGNORE INTO Faculties (ten_khoa) VALUES (?)", (faculty,))

        subjects = [
            ("Tin học đại cương", "TH101", "Khoa Công nghệ thông tin"),
            ("Kinh tế học", "KT201", "Khoa Kinh tế"),
            ("Sinh học đại cương", "SH101", "Khoa Thú y"),
        ]
        c.executemany("INSERT OR IGNORE INTO Subjects (ten_mon, ma_mon, khoa_vien) VALUES (?, ?, ?)", subjects)

        for room_code in ROOMS:
            building_name = "Nguyễn Đăng" if room_code.startswith("ND") else f"Khu {room_code[0]}"
            building = c.execute("SELECT id FROM Buildings WHERE ten_toa=?", (building_name,)).fetchone()
            building_id = building["id"] if building else None
            c.execute(
                """
                INSERT OR IGNORE INTO Rooms (building_id, room_code, ten_phong, room_type)
                VALUES (?, ?, ?, ?)
                """,
                (building_id, room_code, room_code, "Phòng thi" if room_code in ["ND-202", "ND-305"] else "Phòng thường"),
            )
            room = c.execute("SELECT id FROM Rooms WHERE room_code=?", (room_code,)).fetchone()
            if room:
                camera_ids = []
                for index, position in enumerate(CAMERA_POSITIONS[:4], start=1):
                    source_type = ["rtsp", "webcam", "video_file", "rtsp"][index - 1]
                    source_url = (
                        f"rtsp://vnua.local/{room_code}/cam{index}"
                        if source_type == "rtsp"
                        else "0"
                        if source_type == "webcam"
                        else f"data/videos/{room_code}_cam{index}.mp4"
                    )
                    c.execute(
                        """
                        INSERT OR IGNORE INTO Cameras
                        (room_id, room_code, ten_camera, vi_tri_goc, source_type, source_url, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            room["id"],
                            room_code,
                            f"{room_code} - Cam {index:02d}",
                            position,
                            source_type,
                            source_url,
                            "offline" if index == 4 else "online",
                        ),
                    )
                    cam = c.execute(
                        "SELECT id FROM Cameras WHERE room_code=? AND ten_camera=?",
                        (room_code, f"{room_code} - Cam {index:02d}"),
                    ).fetchone()
                    if cam:
                        camera_ids.append(cam["id"])
                c.execute(
                    "UPDATE Rooms SET camera_list=?, primary_cam_id=? WHERE id=?",
                    (json.dumps(camera_ids), camera_ids[0] if camera_ids else None, room["id"]),
                )

        for item in SAMPLE_VIOLATIONS:
            building, room = item["room"].split(" - ")
            c.execute(
                """
                INSERT OR IGNORE INTO Violation_Logs
                (violation_code, loai_vi_pham, thoi_gian, building_name, room_code, camera_name, confidence, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["id"],
                    item["type"],
                    item["time"],
                    building,
                    room,
                    item["camera"],
                    item["confidence"],
                    item["status"],
                ),
            )

        c.execute(
            """
            INSERT OR IGNORE INTO AI_Models
            (model_name, model_type, model_path, dataset_path, accuracy, map_score, is_active)
            VALUES (?, 'YOLO', ?, ?, 0.985, 0.921, 1)
            """,
            ("YOLO EduWatch v1", "AI_model/yolo_eduwatch.pt", str(YOLO_DATASET_DIR)),
        )

        conn.commit()


def role_name(user: dict) -> str:
    return ROLES.get(int(user.get("role", 1)), "Giảng viên")


def default_route_for_role(role: int) -> str:
    if role == ROLE_ADMIN:
        return "/admin"
    if role == ROLE_GUARD:
        return "/security"
    return "/monitoring"


def current_user():
    return app.storage.user.get("current_user")


def require_login(allowed_roles: list[int] | None = None):
    user = current_user()
    if not user:
        ui.notify("Vui lòng đăng nhập để truy cập hệ thống", color="warning")
        ui.navigate.to("/signin")
        return None
    if allowed_roles is not None and int(user.get("role", 1)) not in allowed_roles:
        ui.notify("Tài khoản không có quyền truy cập màn hình này", color="negative")
        ui.navigate.to(default_route_for_role(int(user.get("role", 1))))
        return None
    return user


def add_styles():
    ui.add_head_html(
        """
        <link href="https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&family=Public+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
        """
    )
    ui.add_css(
        """
        :root {
            --green: #58c573;
            --green-dark: #268f49;
            --green-soft: #e6f8ed;
            --page: #f5f8f6;
            --panel: #ffffff;
            --line: #e5ece8;
            --text: #18231e;
            --muted: #738079;
            --red: #d94b4b;
            --yellow: #f5b841;
        }
        body {
            margin: 0;
            background: var(--page);
            color: var(--text);
            font-family: 'Public Sans', sans-serif;
        }
        .brand-font { font-family: 'Manrope', sans-serif; }
        .app-shell {
            min-height: 100vh;
            display: grid;
            grid-template-columns: 236px minmax(0, 1fr);
        }
        .side-nav {
            height: 100vh;
            position: sticky;
            top: 0;
            display: flex;
            flex-direction: column;
            padding: 24px 18px;
            background: #f0fbf5;
            border-right: 1px solid var(--line);
        }
        .main-panel { min-width: 0; padding: 24px 28px; }
        .topbar {
            display: grid;
            grid-template-columns: minmax(260px, 1fr) auto auto;
            align-items: center;
            gap: 18px;
            margin-bottom: 22px;
        }
        .search-box {
            max-width: 430px;
            height: 38px;
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 0 14px;
            border-radius: 999px;
            background: #e7ebe9;
            color: var(--muted);
        }
        .nav-item {
            min-height: 42px;
            display: flex;
            align-items: center;
            gap: 11px;
            padding: 0 13px;
            border-radius: 12px;
            color: #52625a;
            font-size: 13px;
            font-weight: 800;
            cursor: pointer;
        }
        .nav-item.active { background: #d6f5e2; color: var(--green-dark); }
        .soft-card {
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 18px;
            box-shadow: 0 14px 32px rgba(40, 83, 55, .06);
        }
        .metric-card {
            min-height: 116px;
            padding: 20px;
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 18px;
            box-shadow: 0 14px 28px rgba(41, 83, 57, .06);
        }
        .camera-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 16px;
        }
        .camera-tile {
            position: relative;
            min-height: 230px;
            overflow: hidden;
            border-radius: 18px;
            background:
                linear-gradient(180deg, rgba(0,0,0,.12), rgba(0,0,0,.26)),
                repeating-linear-gradient(90deg, #9b8050 0 48px, #816945 48px 54px),
                linear-gradient(#b58f54 0 20%, #d0b06f 20% 52%, #725333 52% 100%);
        }
        .camera-tile.alt {
            background:
                linear-gradient(180deg, rgba(0,0,0,.10), rgba(0,0,0,.18)),
                linear-gradient(90deg, #d8e0dc 0 34%, #f4f5f2 34% 66%, #c6d0cb 66%);
        }
        .camera-tile.dark {
            background:
                linear-gradient(180deg, rgba(0,0,0,.15), rgba(0,0,0,.45)),
                linear-gradient(135deg, #221810, #81582f 55%, #291c14);
        }
        .camera-tile.ink {
            background:
                radial-gradient(circle at 42% 42%, rgba(255,255,255,.22), transparent 16%),
                linear-gradient(135deg, #12211d, #3f5b52);
        }
        .detect-ok {
            position: absolute;
            left: 32%;
            top: 22%;
            width: 24%;
            height: 45%;
            border: 2px solid #42d36f;
            border-radius: 6px;
        }
        .detect-bad {
            position: absolute;
            right: 14%;
            top: 30%;
            width: 25%;
            height: 34%;
            border: 2px solid #e63838;
            border-radius: 6px;
        }
        .pill {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            min-height: 30px;
            padding: 0 14px;
            border-radius: 999px;
            background: #eef3f0;
            color: #4f5c55;
            font-size: 12px;
            font-weight: 800;
        }
        .green-pill { background: var(--green); color: #ffffff; }
        .table-head, .table-row {
            display: grid;
            grid-template-columns: .8fr 1.5fr 1.3fr 1fr 1.4fr;
            gap: 14px;
            align-items: center;
        }
        .table-head {
            min-height: 50px;
            padding: 0 18px;
            background: #edf2ef;
            border-radius: 14px 14px 0 0;
            color: #718079;
            font-size: 11px;
            font-weight: 800;
            text-transform: uppercase;
        }
        .table-row {
            min-height: 88px;
            padding: 14px 18px;
            border-bottom: 1px solid #edf2ef;
            background: #ffffff;
            font-size: 13px;
        }
        .thumb {
            width: 64px;
            height: 36px;
            border-radius: 11px;
            background: radial-gradient(circle, #334941, #050807);
        }
        .bar-chart {
            height: 230px;
            display: grid;
            grid-template-columns: repeat(7, 1fr);
            align-items: end;
            gap: 18px;
            padding: 22px 16px 10px;
            background: #f0f4f2;
            border-radius: 14px;
        }
        .bar {
            border-radius: 6px 6px 0 0;
            background: var(--green);
            opacity: .88;
        }
        .donut {
            width: 160px;
            height: 160px;
            border-radius: 50%;
            display: grid;
            place-items: center;
            background: conic-gradient(#256d42 0 45%, #58c573 45% 70%, #dfe9e3 70% 100%);
        }
        .donut-inner {
            width: 104px;
            height: 104px;
            border-radius: 50%;
            display: grid;
            place-items: center;
            background: #ffffff;
            text-align: center;
        }
        .form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
        .camera-source-card {
            border: 1px solid var(--line);
            border-radius: 14px;
            background: #fff;
            padding: 14px;
        }
        @media (max-width: 1000px) {
            .app-shell { grid-template-columns: 1fr; }
            .side-nav { position: static; height: auto; }
            .topbar { grid-template-columns: 1fr; }
            .camera-grid { grid-template-columns: 1fr; }
            .form-grid { grid-template-columns: 1fr; }
        }
        """
    )


def notify_action(message: str):
    ui.notify(message, color="positive")


def logout():
    app.storage.user.clear()
    ui.navigate.to("/signin")


def menu_for_role(role: int):
    if role == ROLE_ADMIN:
        return [
            ("dashboard", "Tổng quan", "/admin", "admin"),
            ("videocam", "Giám sát trực tiếp", "/monitoring", "monitor"),
            ("history", "Nhật ký vi phạm", "/violations", "violations"),
            ("bar_chart", "Thống kê báo cáo", "/reports", "reports"),
            ("manage_accounts", "Quản lý tài khoản", "/accounts", "accounts"),
            ("domain", "Quản lý danh mục", "/catalog", "catalog"),
            ("linked_camera", "Quản lý camera", "/cameras", "cameras"),
            ("model_training", "Huấn luyện AI", "/ai-training", "training"),
            ("approval", "Yêu cầu truy cập", "/access-requests", "access"),
            ("settings", "Cài đặt hệ thống", "/settings", "settings"),
        ]
    if role == ROLE_GUARD:
        return [
            ("security", "Giám sát an ninh", "/security", "security"),
            ("devices", "Trạng thái thiết bị", "/device-status", "devices"),
            ("report_problem", "Báo cáo sự cố", "/incidents", "incidents"),
            ("person", "Hồ sơ cá nhân", "/settings", "settings"),
        ]
    return [
        ("videocam", "Giám sát trực tiếp", "/monitoring", "monitor"),
        ("history", "Nhật ký vi phạm", "/violations", "violations"),
        ("assignment", "Xuất biên bản", "/exam-report", "exam_report"),
        ("event", "Lịch coi thi", "/schedule", "schedule"),
        ("person", "Hồ sơ cá nhân", "/settings", "settings"),
    ]


def sidebar(active: str, user: dict):
    role = int(user.get("role", ROLE_TEACHER))
    with ui.element("aside").classes("side-nav"):
        with ui.column().classes("gap-0 mb-8"):
            ui.label("EduWatch VNUA").classes("brand-font text-[18px] font-extrabold text-[#269a4b]")
            ui.label(role_name(user).upper()).classes("text-[9px] font-extrabold text-gray-400 tracking-wider")

        with ui.column().classes("gap-2"):
            for icon, text, route, key in menu_for_role(role):
                item_class = "nav-item active" if key == active else "nav-item"
                with ui.element("div").classes(item_class).on("click", lambda _, r=route: ui.navigate.to(r)):
                    ui.icon(icon).classes("text-[18px]")
                    ui.label(text)

        with ui.column().classes("mt-auto gap-2"):
            with ui.row().classes("items-center gap-3 p-3 rounded-xl bg-white/80"):
                with ui.element("div").classes("w-9 h-9 rounded-full bg-[#58c573] text-white flex items-center justify-center"):
                    ui.label((user.get("full_name") or "AD")[:2].upper()).classes("text-xs font-extrabold")
                with ui.column().classes("gap-0 min-w-0"):
                    ui.label(user.get("teacher_id", "AD001")).classes("font-extrabold text-xs")
                    ui.label(user.get("full_name", "Admin VNUA")).classes("text-[10px] text-gray-400")
            with ui.element("div").classes("nav-item").on("click", lambda _: logout()):
                ui.icon("logout").classes("text-[18px]")
                ui.label("Đăng xuất")


def topbar(active_tab: str = "Tổng quan"):
    with ui.element("div").classes("topbar"):
        with ui.element("div").classes("search-box"):
            ui.icon("search").classes("text-[18px]")
            ui.label("Tìm kiếm tòa nhà, phòng học...").classes("text-xs")
        with ui.row().classes("items-center gap-6 justify-center"):
            for label in ["Tổng quan", "Phân tích"]:
                ui.label(label).classes(
                    "text-sm font-extrabold pb-1 "
                    + ("text-[#269a4b] border-b-2 border-[#58c573]" if label == active_tab else "text-gray-400")
                )
        with ui.row().classes("items-center gap-3 justify-end"):
            ui.badge("System Online", color="green")
            ui.icon("notifications").classes("text-gray-500")
            ui.icon("settings").classes("text-gray-500")


def page_shell(active: str, allowed_roles: list[int] | None, content_fn):
    ensure_schema()
    user = require_login(allowed_roles)
    if not user:
        return
    add_styles()
    with ui.element("main").classes("app-shell"):
        sidebar(active, user)
        with ui.element("section").classes("main-panel"):
            content_fn(user)


def count_table(table: str) -> int:
    row = fetch_one(f"SELECT COUNT(*) AS total FROM {table}")
    return int(row["total"]) if row else 0


def make_pdf(path: Path, title: str, lines: list[str]):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        c = canvas.Canvas(str(path), pagesize=A4)
        width, height = A4
        y = height - 54
        c.setFont("Helvetica-Bold", 16)
        c.drawString(54, y, title)
        y -= 32
        c.setFont("Helvetica", 10)
        for line in lines:
            safe_line = line.encode("latin-1", "replace").decode("latin-1")
            c.drawString(54, y, safe_line)
            y -= 18
            if y < 54:
                c.showPage()
                y = height - 54
                c.setFont("Helvetica", 10)
        c.save()
    except Exception:
        content = "\n".join([title, "=" * len(title), *lines])
        path.write_text(content, encoding="utf-8")


def make_xlsx(path: Path, sheet_name: str, headers: list[str], rows: list[list]):
    def col_letter(index: int) -> str:
        result = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            result = chr(65 + remainder) + result
        return result

    all_rows = [headers, *rows]
    sheet_rows = []
    for r, row in enumerate(all_rows, start=1):
        cells = []
        for c, value in enumerate(row, start=1):
            ref = f"{col_letter(c)}{r}"
            text = escape(str(value))
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        sheet_rows.append(f'<row r="{r}">{"".join(cells)}</row>')

    sheet_xml = f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
    workbook_xml = f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    workbook_rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    content_types = '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", workbook_xml)
        z.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        z.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def export_file(kind: str, report_type: str):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    rows = [
        [item["id"], item["type"], item["room"], item["camera"], item["time"], f"{item['confidence']:.0%}", item["status"]]
        for item in SAMPLE_VIOLATIONS
    ]
    headers = ["ID", "Loại vi phạm", "Phòng", "Camera", "Thời gian", "Độ tin cậy", "Trạng thái"]

    if kind == "pdf":
        path = REPORT_DIR / f"{report_type}_{timestamp}.pdf"
        lines = [
            "Học viện Nông nghiệp Việt Nam - EduWatch VNUA",
            "Tòa nhà: Nguyễn Đăng",
            "Phòng: ND-202",
            "Môn thi: Tin học đại cương",
            "Giảng viên: Nguyễn Văn A",
            "Ghi chú giáo viên: Tổng hợp các vi phạm đã được duyệt trong ca thi.",
            "",
            "Danh sách vi phạm:",
            *[f"- {row[0]} | {row[1]} | {row[2]} | {row[4]} | {row[5]} | {row[6]}" for row in rows],
            "",
            "Chữ ký giảng viên: ____________________",
            "Phòng đào tạo: ________________________",
        ]
        make_pdf(path, "BIÊN BẢN / BÁO CÁO EDUWATCH", lines)
    elif kind == "xlsx":
        path = REPORT_DIR / f"{report_type}_{timestamp}.xlsx"
        make_xlsx(path, "EduWatch", headers, rows)
    else:
        path = REPORT_DIR / f"{report_type}_{timestamp}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)

    ui.download(str(path))
    ui.notify(f"Đã tạo file: {path.name}", color="positive")


def approve_violation(item: dict):
    with ui.dialog() as dialog, ui.card().classes("w-[520px] p-5"):
        ui.label("Duyệt vi phạm").classes("brand-font text-xl font-extrabold")
        ui.label(f"{item['id']} - {item['type']}").classes("text-gray-500")
        note = ui.textarea("Ghi chú của giáo viên").props("outlined").classes("w-full")

        def submit():
            execute(
                """
                UPDATE Violation_Logs
                SET status='Đã duyệt', teacher_note=?, included_in_report=1, confirmed_by=?
                WHERE violation_code=?
                """,
                (note.value or "", current_user().get("id"), item["id"]),
            )
            dialog.close()
            ui.notify("Đã duyệt, thêm vào biên bản và gửi thông báo cho Admin", color="positive")

        with ui.row().classes("justify-end gap-2"):
            ui.button("Hủy", on_click=dialog.close).props("flat")
            ui.button("Duyệt vi phạm", on_click=submit).classes("bg-[#58c573] text-white")
    dialog.open()


def reject_false_ai(item: dict):
    execute("DELETE FROM Violation_Logs WHERE violation_code=?", (item["id"],))
    ui.notify("Đã báo sai AI và không lưu hành vi vi phạm", color="warning")


def camera_card(index: int, security_mode: bool = False, extra: str = ""):
    with ui.element("div").classes(f"camera-tile {extra}").on("dblclick", lambda _: ui.notify("Focus Mode: phóng to camera để tăng độ phân giải AI")):
        ui.badge(f"Cam {index:02d} - {CAMERA_POSITIONS[index - 1].split(' - ')[1]}", color="black").classes("absolute top-3 left-3")
        ui.badge("LIVE", color="red").classes("absolute top-3 right-3")
        if not security_mode:
            ui.element("div").classes("detect-ok")
            if index == 2:
                ui.element("div").classes("detect-bad")
                ui.badge("Điện thoại 0.89", color="red").classes("absolute right-[14%] top-[24%]")
        with ui.row().classes("absolute bottom-3 left-3 right-3 justify-between text-white text-[10px] font-bold"):
            ui.label("FPS: 30")
            ui.label("Latency: 120ms")


def monitoring_content(security_mode: bool = False):
    topbar()
    with ui.row().classes("items-start justify-between mb-4"):
        with ui.column().classes("gap-1"):
            ui.label("Giám sát trực tiếp" if not security_mode else "Giám sát an ninh").classes("brand-font text-3xl font-extrabold")
            ui.label("Giảng đường Nguyễn Đăng - Phòng ND-202").classes("text-gray-500")
        with ui.row().classes("gap-2"):
            ui.select(BUILDINGS, value="Nguyễn Đăng").props("outlined dense").classes("w-40")
            ui.select(ROOMS, value="ND-202").props("outlined dense").classes("w-32")
            ui.select(["Tất cả góc cam", *CAMERA_POSITIONS], value="Tất cả góc cam").props("outlined dense").classes("w-52")
            ui.button("Chọn nguồn", icon="videocam").classes("bg-[#58c573] text-white")

    with ui.grid(columns=4).classes("gap-5"):
        with ui.element("div").classes("col-span-3"):
            with ui.row().classes("gap-2 mb-4"):
                ui.button("Grid Mode 2x2", icon="grid_view").props("flat").classes("bg-green-50 text-[#269a4b]")
                ui.button("Master View", icon="fullscreen").props("flat")
                ui.button("Xem tất cả", icon="view_module").props("flat")
            with ui.element("div").classes("camera-grid"):
                for index, extra in enumerate(["", "alt", "dark", "ink"], start=1):
                    camera_card(index, security_mode=security_mode, extra=extra)
            with ui.row().classes("items-center justify-between mt-4 soft-card p-4"):
                with ui.row().classes("gap-3"):
                    ui.button("Chụp ảnh", icon="photo_camera", on_click=lambda: notify_action("Đã lưu ảnh bằng chứng mẫu")).props("flat").classes("bg-gray-100 rounded-xl")
                    ui.button("Ghi hình", icon="fiber_manual_record", on_click=lambda: notify_action("Đã bắt đầu ghi clip mẫu")).props("flat").classes("bg-red-50 text-red-600 rounded-xl")
                    ui.button("Click-to-Sync", icon="sync", on_click=lambda: notify_action("Đã đồng bộ các góc camera cùng thời điểm")).props("flat").classes("bg-green-50 text-[#269a4b] rounded-xl")
                with ui.row().classes("items-center gap-3"):
                    ui.label("AI Detection").classes("font-extrabold text-[#269a4b]")
                    ui.switch(value=not security_mode).props("color=green").disable() if security_mode else ui.switch(value=True).props("color=green")
        with ui.element("div").classes("soft-card p-4"):
            ui.label("Nhật ký vi phạm mới nhất").classes("font-extrabold mb-4")
            if security_mode:
                ui.label("Chế độ bảo vệ chỉ hiển thị trạng thái an ninh, không hiển thị phân tích hành vi sinh viên.").classes("text-sm text-gray-500")
            else:
                for item in SAMPLE_VIOLATIONS[:2]:
                    with ui.element("div").classes("p-3 rounded-xl bg-gray-50 mb-4"):
                        ui.label(item["camera"]).classes("text-[10px] text-gray-400")
                        ui.label(item["type"]).classes("text-sm font-extrabold text-red-700 mt-1")
                        ui.element("div").classes("thumb my-3")
                        with ui.row().classes("gap-2"):
                            ui.button("Duyệt", on_click=lambda i=item: approve_violation(i)).classes("bg-[#58c573] text-white rounded-lg text-xs flex-1")
                            ui.button("Báo sai AI", on_click=lambda i=item: reject_false_ai(i)).classes("bg-gray-100 text-gray-500 rounded-lg text-xs flex-1")
                ui.button("Xem tất cả lịch sử", on_click=lambda: ui.navigate.to("/violations")).props("outline").classes("w-full rounded-xl text-[#269a4b]")


def show_monitoring():
    page_shell("monitor", [ROLE_ADMIN, ROLE_TEACHER], lambda _: monitoring_content(security_mode=False))


def show_security():
    def content(_: dict):
        access = fetch_one(
            """
            SELECT * FROM Access_Requests
            WHERE guard_user_id=? AND status='Đã duyệt' AND approved_until > ?
            ORDER BY approved_until DESC LIMIT 1
            """,
            (current_user().get("id"), datetime.now().isoformat(timespec="minutes")),
        )
        if access:
            monitoring_content(security_mode=True)
        else:
            topbar()
            with ui.element("div").classes("soft-card p-6 max-w-2xl"):
                ui.label("Cần quyền xem camera").classes("brand-font text-2xl font-extrabold")
                ui.label("Bảo vệ/Kỹ thuật cần Admin cấp quyền xem camera trong 1 giờ. Sau khi hết hạn phải xin lại quyền.").classes("text-gray-500 mt-2")
                building = ui.select(BUILDINGS, value="Nguyễn Đăng", label="Tòa nhà").props("outlined").classes("w-full mt-4")
                room = ui.select(ROOMS, value="ND-202", label="Phòng").props("outlined").classes("w-full mt-3")
                reason = ui.textarea("Lý do xin quyền").props("outlined").classes("w-full mt-3")

                def request_access():
                    execute(
                        """
                        INSERT INTO Access_Requests (guard_user_id, building_name, room_code, reason)
                        VALUES (?, ?, ?, ?)
                        """,
                        (current_user().get("id"), building.value, room.value, reason.value or "Giám sát an ninh tòa nhà"),
                    )
                    ui.notify("Đã gửi yêu cầu quyền xem camera tới Admin", color="positive")

                ui.button("Gửi yêu cầu", icon="send", on_click=request_access).classes("bg-[#58c573] text-white mt-4")

    page_shell("security", [ROLE_GUARD], content)


def show_admin_dashboard():
    def content(_: dict):
        topbar()
        ui.label("Dashboard Tổng quan").classes("brand-font text-3xl font-extrabold mb-1")
        ui.label("Toàn bộ chỉ số vi phạm, camera và trạng thái hệ thống EduWatch VNUA.").classes("text-gray-500 mb-5")
        with ui.grid(columns=4).classes("gap-4 mb-5"):
            for label, value, note in [
                ("Tổng vi phạm", count_table("Violation_Logs"), "+12% so với kỳ trước"),
                ("Camera hoạt động", "18/20", "2 camera offline"),
                ("Người dùng", count_table("Users"), "Admin/Giảng viên/Bảo vệ"),
                ("Độ chính xác AI", "98.5%", "Model YOLO active"),
            ]:
                with ui.element("div").classes("metric-card"):
                    ui.label(label).classes("text-xs text-gray-500 font-extrabold uppercase")
                    ui.label(str(value)).classes("brand-font text-3xl font-extrabold text-[#269a4b] mt-2")
                    ui.label(note).classes("text-xs text-gray-400 mt-1")
        with ui.grid(columns=3).classes("gap-5"):
            with ui.element("div").classes("soft-card p-5 col-span-2"):
                ui.label("Xu hướng vi phạm toàn trường").classes("font-extrabold mb-4")
                with ui.element("div").classes("bar-chart"):
                    for value in [55, 72, 60, 80, 64, 86, 38]:
                        ui.element("div").classes("bar").style(f"height:{value}%")
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Trạng thái thiết bị").classes("font-extrabold mb-4")
                for label, state, color in [("Camera", "18 Online", "green"), ("RTSP", "Ổn định", "green"), ("AI Server", "Sẵn sàng", "green"), ("Lưu trữ", "64%", "orange")]:
                    with ui.row().classes("justify-between p-3 rounded-xl bg-gray-50 mb-2"):
                        ui.label(label).classes("font-bold")
                        ui.badge(state, color=color)

    page_shell("admin", [ROLE_ADMIN], content)


def show_violations():
    def content(_: dict):
        with ui.row().classes("items-start justify-between mb-6"):
            with ui.column().classes("gap-1"):
                ui.label("Nhật ký vi phạm").classes("brand-font text-3xl font-extrabold")
                ui.label("Lọc, xem chi tiết, duyệt, báo sai AI, xóa và xuất dữ liệu vi phạm.").classes("text-gray-500")
            with ui.row().classes("gap-2"):
                ui.button("Xuất CSV", icon="table_view", on_click=lambda: export_file("csv", "nhat_ky_vi_pham")).props("flat").classes("text-[#269a4b]")
                ui.button("Xuất PDF", icon="picture_as_pdf", on_click=lambda: export_file("pdf", "nhat_ky_vi_pham")).props("flat").classes("text-[#269a4b]")
                ui.button("Xuất Excel", icon="grid_on", on_click=lambda: export_file("xlsx", "nhat_ky_vi_pham")).classes("bg-[#58c573] text-white")
        with ui.element("div").classes("soft-card p-5 mb-5"):
            with ui.grid(columns=5).classes("gap-4"):
                ui.input("Tìm kiếm").props("outlined dense")
                ui.select(["Hôm nay", "7 ngày qua", "Tháng này", "Học kỳ"], value="Hôm nay", label="Thời gian").props("outlined dense")
                ui.select(BUILDINGS, value="Nguyễn Đăng", label="Tòa nhà").props("outlined dense")
                ui.select(ROOMS, value="ND-202", label="Phòng").props("outlined dense")
                ui.select(["Tất cả", *VIOLATION_TYPES], value="Tất cả", label="Loại vi phạm").props("outlined dense")
        with ui.element("div").classes("soft-card overflow-hidden"):
            with ui.element("div").classes("table-head"):
                for text in ["ID", "Thông tin vi phạm", "Thời gian & vị trí", "Bằng chứng", "Xác nhận"]:
                    ui.label(text)
            for item in SAMPLE_VIOLATIONS:
                with ui.element("div").classes("table-row"):
                    ui.label(item["id"]).classes("font-mono text-xs text-gray-500")
                    with ui.column().classes("gap-1"):
                        ui.label(item["type"]).classes("font-extrabold")
                        ui.label("Hành vi cần xác nhận").classes("text-xs text-gray-500")
                    with ui.column().classes("gap-1"):
                        ui.label(item["time"]).classes("font-bold")
                        ui.label(item["room"]).classes("text-xs text-gray-500")
                    with ui.row().classes("items-center gap-3"):
                        ui.element("div").classes("thumb")
                        with ui.column().classes("gap-1 flex-1"):
                            ui.linear_progress(value=item["confidence"]).props("color=green")
                            ui.label(f"{item['confidence']:.0%}").classes("text-xs text-[#269a4b] font-bold")
                    with ui.row().classes("gap-2"):
                        ui.button("Chi tiết", on_click=lambda i=item: ui.notify(f"Đang xem chi tiết {i['id']}")).props("flat dense")
                        ui.button("Duyệt", on_click=lambda i=item: approve_violation(i)).props("flat dense").classes("bg-green-50 text-[#269a4b]")
                        ui.button("Báo sai", on_click=lambda i=item: reject_false_ai(i)).props("flat dense").classes("bg-red-50 text-red-600")
                        ui.button(icon="delete", on_click=lambda: ui.notify("Đã xóa bản ghi mẫu")).props("flat dense color=grey")

    page_shell("violations", [ROLE_ADMIN, ROLE_TEACHER], content)


def show_reports():
    def content(_: dict):
        topbar("Phân tích")
        with ui.row().classes("items-start justify-between mb-6"):
            with ui.column().classes("gap-1"):
                ui.label("Thống kê báo cáo").classes("brand-font text-3xl font-extrabold")
                ui.label("Báo cáo theo ngày/tháng/học kỳ, loại vi phạm, tòa nhà/phòng, khoa/viện và độ chính xác AI.").classes("text-gray-500")
            with ui.row().classes("gap-2"):
                ui.button("7 ngày").props("flat").classes("bg-green-50 text-[#269a4b]")
                ui.button("Tháng").props("flat")
                ui.button("Học kỳ").props("flat")
                ui.button("Xuất PDF", icon="picture_as_pdf", on_click=lambda: export_file("pdf", "bao_cao_thong_ke")).classes("bg-[#58c573] text-white")
                ui.button("Excel", icon="grid_on", on_click=lambda: export_file("xlsx", "bao_cao_thong_ke")).props("outline")
        with ui.grid(columns=4).classes("gap-4 mb-5"):
            for label, value, note in [
                ("Tổng số vi phạm", "1,284", "+12% so với kỳ trước"),
                ("Vi phạm phổ biến", "Sử dụng điện thoại", "42% tổng số trường hợp"),
                ("Độ chính xác hệ thống", "98.5%", "Đã qua kiểm định"),
                ("Thời gian giám sát", "3.5k giờ", "Camera hoạt động 96%"),
            ]:
                with ui.element("div").classes("metric-card"):
                    ui.label(label).classes("text-xs text-gray-500 font-extrabold uppercase")
                    ui.label(value).classes("brand-font text-2xl font-extrabold text-[#269a4b] mt-2")
                    ui.label(note).classes("text-xs text-gray-400 mt-1")
        with ui.grid(columns=3).classes("gap-5 mb-5"):
            with ui.element("div").classes("soft-card p-5 col-span-2"):
                ui.label("Xu hướng vi phạm theo thời gian").classes("font-extrabold mb-4")
                with ui.element("div").classes("bar-chart"):
                    for value in [56, 72, 61, 78, 64, 83, 37]:
                        ui.element("div").classes("bar").style(f"height:{value}%")
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Phân loại vi phạm").classes("font-extrabold mb-4")
                with ui.column().classes("items-center gap-4"):
                    with ui.element("div").classes("donut"):
                        with ui.element("div").classes("donut-inner"):
                            ui.label("1.2k").classes("brand-font text-2xl font-extrabold")
                            ui.label("ca vi phạm").classes("text-xs text-gray-500")
                    for name, value in [("Sử dụng tài liệu", "45%"), ("Trao đổi riêng", "25%"), ("Vắng mặt/Muộn", "30%")]:
                        with ui.row().classes("w-full justify-between text-sm"):
                            ui.label(name)
                            ui.label(value).classes("font-bold")

    page_shell("reports", [ROLE_ADMIN], content)


def show_accounts():
    def content(_: dict):
        ui.label("Quản lý tài khoản").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Thêm/sửa/xóa và cấp quyền cho Admin, Giảng viên, Bảo vệ/Kỹ thuật.").classes("text-gray-500 mb-5")
        with ui.element("div").classes("soft-card p-5 mb-5"):
            with ui.element("div").classes("form-grid"):
                ui.input("Mã tài khoản").props("outlined")
                ui.input("Họ tên").props("outlined")
                ui.select(["Admin", "Giảng viên", "Bảo vệ/Kỹ thuật"], value="Giảng viên", label="Vai trò").props("outlined")
                ui.input("Email").props("outlined")
            ui.button("Thêm tài khoản", icon="person_add", on_click=lambda: notify_action("Đã thêm tài khoản mẫu")).classes("bg-[#58c573] text-white mt-4")
        with ui.element("div").classes("soft-card p-4"):
            for code, name, role in [("AD001", "Admin VNUA", "Admin"), ("GV123", "Nguyễn Văn A", "Giảng viên"), ("BV001", "Bảo vệ Nguyễn Đăng", "Bảo vệ/Kỹ thuật")]:
                with ui.row().classes("items-center justify-between p-3 border-b border-gray-100"):
                    ui.label(code).classes("font-mono font-bold")
                    ui.label(name).classes("font-bold")
                    ui.badge(role, color="green")
                    with ui.row().classes("gap-2"):
                        ui.button("Sửa").props("flat dense")
                        ui.button("Xóa").props("flat dense color=red")
    page_shell("accounts", [ROLE_ADMIN], content)


def show_catalog():
    def content(_: dict):
        ui.label("Quản lý danh mục").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Tòa nhà, phòng học, môn thi, ca thi, lịch coi thi, khoa/viện, lớp/sinh viên.").classes("text-gray-500 mb-5")
        with ui.grid(columns=2).classes("gap-5"):
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Thêm tòa nhà / phòng học").classes("font-extrabold mb-4")
                ui.input("Tên tòa nhà", value="Nguyễn Đăng").props("outlined")
                ui.input("Mã phòng", value="ND-202").props("outlined").classes("mt-3")
                ui.select(["Phòng thi", "Phòng thường"], value="Phòng thi", label="Loại phòng").props("outlined").classes("mt-3")
                ui.button("Lưu danh mục", on_click=lambda: notify_action("Đã lưu danh mục mẫu")).classes("bg-[#58c573] text-white mt-4")
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Môn thi / ca thi / lịch coi thi").classes("font-extrabold mb-4")
                ui.input("Môn thi", value="Tin học đại cương").props("outlined")
                ui.input("Ca thi", value="Ca 2 - 09:30-11:30").props("outlined").classes("mt-3")
                ui.select(["GV123 - Nguyễn Văn A"], value="GV123 - Nguyễn Văn A", label="Giảng viên phụ trách").props("outlined").classes("mt-3")
                ui.button("Lưu lịch coi thi", on_click=lambda: notify_action("Đã lưu lịch coi thi mẫu")).classes("bg-[#58c573] text-white mt-4")
    page_shell("catalog", [ROLE_ADMIN], content)


def show_cameras():
    def content(_: dict):
        ui.label("Quản lý camera").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Thêm webcam, RTSP, video file; gán camera vào phòng và cấu hình góc quay.").classes("text-gray-500 mb-5")
        with ui.element("div").classes("soft-card p-5 mb-5"):
            with ui.element("div").classes("form-grid"):
                ui.select(BUILDINGS, value="Nguyễn Đăng", label="Tòa nhà").props("outlined")
                ui.select(ROOMS, value="ND-202", label="Phòng").props("outlined")
                ui.input("Tên camera", value="ND-202 - Cam 01").props("outlined")
                ui.select(CAMERA_POSITIONS, value=CAMERA_POSITIONS[0], label="Góc quay").props("outlined")
                ui.select(["webcam", "rtsp", "video_file"], value="rtsp", label="Loại nguồn").props("outlined")
                ui.input("Source URL/path", value="rtsp://vnua.local/ND-202/cam01").props("outlined")
                ui.input("FPS mục tiêu", value="30").props("outlined")
                ui.input("Độ phân giải", value="1280x720").props("outlined")
            with ui.row().classes("gap-3 mt-4"):
                ui.button("Quét camera", icon="search", on_click=lambda: notify_action("Đã quét thử RTSP trong mạng nội bộ mẫu")).props("outline")
                ui.button("Test kết nối", icon="wifi_tethering", on_click=lambda: notify_action("Kết nối camera mẫu thành công")).props("outline")
                ui.button("Lưu cấu hình", icon="save", on_click=lambda: notify_action("Đã lưu camera mẫu")).classes("bg-[#58c573] text-white")
        with ui.grid(columns=3).classes("gap-4"):
            for position in CAMERA_POSITIONS[:5]:
                with ui.element("div").classes("camera-source-card"):
                    ui.label(position).classes("font-extrabold")
                    ui.label("ND-202 | RTSP | AI ON").classes("text-xs text-gray-500 mt-1")
                    ui.badge("Online", color="green").classes("mt-3")
    page_shell("cameras", [ROLE_ADMIN], content)


def show_ai_training():
    def content(_: dict):
        ui.label("Huấn luyện AI").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Chuẩn bị sẵn cấu trúc YOLO để hôm sau đưa dataset và model vào.").classes("text-gray-500 mb-5")
        with ui.grid(columns=2).classes("gap-5"):
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Dataset YOLO").classes("font-extrabold mb-4")
                ui.label(str(YOLO_DATASET_DIR)).classes("text-xs text-gray-500 break-all")
                for subdir in ["images/train", "images/val", "labels/train", "labels/val", "data.yaml"]:
                    ui.label(subdir).classes("pill mt-2")
                ui.upload(label="Upload dataset/model", auto_upload=True, on_upload=lambda e: ui.notify(f"Đã nhận file: {e.name}")).classes("w-full mt-4")
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Tạo phiên huấn luyện").classes("font-extrabold mb-4")
                ui.input("Tên phiên", value="YOLO EduWatch v2").props("outlined")
                ui.select(VIOLATION_TYPES, multiple=True, value=VIOLATION_TYPES[:3], label="Lớp nhận diện").props("outlined").classes("mt-3")
                ui.select(["YOLOv8", "YOLOv11", "YOLO custom"], value="YOLOv8", label="Model nền").props("outlined").classes("mt-3")
                ui.button("Bắt đầu huấn luyện", icon="play_arrow", on_click=lambda: notify_action("Đã tạo job huấn luyện mẫu")).classes("bg-[#58c573] text-white mt-4")
                ui.linear_progress(value=0.42).props("color=green").classes("mt-5")
                ui.label("Progress 42% | loss 0.31 | mAP 0.82 | accuracy 94.5%").classes("text-sm text-gray-500 mt-2")
    page_shell("training", [ROLE_ADMIN], content)


def show_access_requests():
    def content(_: dict):
        ui.label("Yêu cầu quyền xem camera").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Admin duyệt quyền xem camera cho Bảo vệ/Kỹ thuật trong 1 giờ.").classes("text-gray-500 mb-5")
        requests = fetch_all("SELECT * FROM Access_Requests ORDER BY created_at DESC LIMIT 10")
        if not requests:
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Chưa có yêu cầu quyền mới").classes("font-bold")
        for req in requests:
            with ui.row().classes("soft-card p-4 items-center justify-between mb-3"):
                ui.label(f"{req['building_name']} - {req['room_code']}").classes("font-extrabold")
                ui.label(req["reason"] or "Không có lý do").classes("text-gray-500")
                ui.badge(req["status"], color="orange" if req["status"] == "Chờ duyệt" else "green")

                def approve(rid=req["id"]):
                    until = (datetime.now() + timedelta(hours=1)).isoformat(timespec="minutes")
                    execute("UPDATE Access_Requests SET status='Đã duyệt', approved_by=?, approved_until=? WHERE id=?", (current_user().get("id"), until, rid))
                    notify_action("Đã duyệt quyền xem camera trong 1 giờ")

                ui.button("Duyệt 1 giờ", on_click=approve).classes("bg-[#58c573] text-white")
                ui.button("Từ chối", on_click=lambda rid=req["id"]: execute("UPDATE Access_Requests SET status='Từ chối' WHERE id=?", (rid,))).props("flat color=red")
    page_shell("access", [ROLE_ADMIN], content)


def show_device_status():
    def content(_: dict):
        ui.label("Trạng thái thiết bị").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Theo dõi camera offline, đèn, quạt, khóa cửa và hạ tầng phòng học.").classes("text-gray-500 mb-5")
        with ui.grid(columns=3).classes("gap-4"):
            for name, state, color in [("Camera ND-202 Cam 04", "Offline", "red"), ("Hệ thống đèn ND-202", "Bật", "green"), ("Hệ thống quạt ND-202", "Tắt", "gray"), ("Khóa cửa ND-202", "Mở", "orange"), ("RTSP Gateway", "Online", "green"), ("AI Server", "Sẵn sàng", "green")]:
                with ui.element("div").classes("metric-card"):
                    ui.label(name).classes("font-extrabold")
                    ui.badge(state, color=color).classes("mt-3")
                    ui.button("Gửi báo cáo sự cố", on_click=lambda: ui.navigate.to("/incidents")).props("flat").classes("mt-3 text-[#269a4b]")
    page_shell("devices", [ROLE_GUARD], content)


def show_incidents():
    def content(_: dict):
        ui.label("Báo cáo sự cố").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Gửi thông báo nhanh cho Admin khi camera/hạ tầng bị lỗi hoặc bị tác động vật lý.").classes("text-gray-500 mb-5")
        with ui.element("div").classes("soft-card p-5 max-w-3xl"):
            building = ui.select(BUILDINGS, value="Nguyễn Đăng", label="Tòa nhà").props("outlined").classes("w-full")
            room = ui.select(ROOMS, value="ND-202", label="Phòng").props("outlined").classes("w-full mt-3")
            camera = ui.select(CAMERA_POSITIONS, value=CAMERA_POSITIONS[0], label="Camera").props("outlined").classes("w-full mt-3")
            issue = ui.select(["Camera offline", "Mất tín hiệu RTSP", "Thiết bị bị tác động", "Đèn/quạt lỗi", "Khác"], value="Camera offline", label="Loại sự cố").props("outlined").classes("w-full mt-3")
            desc = ui.textarea("Mô tả sự cố").props("outlined").classes("w-full mt-3")

            def submit():
                execute(
                    """
                    INSERT INTO Incident_Reports
                    (reporter_id, building_name, room_code, camera_name, issue_type, description)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (current_user().get("id"), building.value, room.value, camera.value, issue.value, desc.value or ""),
                )
                notify_action("Đã gửi báo cáo sự cố cho Admin")

            ui.button("Gửi báo cáo", icon="send", on_click=submit).classes("bg-[#58c573] text-white mt-4")
    page_shell("incidents", [ROLE_GUARD], content)


def show_exam_report():
    def content(_: dict):
        ui.label("Xuất biên bản ca thi").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Tạo PDF/Excel tổng hợp vi phạm đã duyệt trong ca thi để giảng viên ký nộp phòng đào tạo.").classes("text-gray-500 mb-5")
        with ui.element("div").classes("soft-card p-5"):
            ui.input("Môn thi", value="Tin học đại cương").props("outlined")
            ui.input("Phòng thi", value="Nguyễn Đăng - ND-202").props("outlined").classes("mt-3")
            ui.textarea("Ghi chú giáo viên", value="Danh sách vi phạm do giáo viên ghi nhận và xác nhận trong ca thi.").props("outlined").classes("mt-3 w-full")
            with ui.row().classes("gap-3 mt-4"):
                ui.button("Xuất biên bản PDF", icon="picture_as_pdf", on_click=lambda: export_file("pdf", "bien_ban_ca_thi")).classes("bg-[#58c573] text-white")
                ui.button("Xuất Excel", icon="grid_on", on_click=lambda: export_file("xlsx", "bien_ban_ca_thi")).props("outline")
    page_shell("exam_report", [ROLE_TEACHER], content)


def show_schedule():
    def content(_: dict):
        ui.label("Lịch coi thi").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Giảng viên chỉ xem camera trong phòng/ca thi được phân công.").classes("text-gray-500 mb-5")
        with ui.element("div").classes("soft-card p-5"):
            for subject, room, time in [("Tin học đại cương", "ND-202", "09:30-11:30"), ("Kinh tế học", "A-101", "14:00-16:00")]:
                with ui.row().classes("items-center justify-between p-3 border-b border-gray-100"):
                    ui.label(subject).classes("font-extrabold")
                    ui.label(room).classes("font-mono")
                    ui.label(time).classes("text-gray-500")
                    ui.button("Vào giám sát", on_click=lambda: ui.navigate.to("/monitoring")).classes("bg-[#58c573] text-white")
    page_shell("schedule", [ROLE_TEACHER], content)


def show_settings():
    def content(user: dict):
        topbar()
        ui.label("Cài đặt / Hồ sơ").classes("brand-font text-3xl font-extrabold mb-2")
        ui.label("Thông tin tài khoản và tùy chọn hệ thống.").classes("text-gray-500 mb-5")
        with ui.grid(columns=2).classes("gap-5"):
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Tài khoản hiện tại").classes("font-extrabold mb-4")
                ui.input("Mã tài khoản", value=user.get("teacher_id", "")).props("outlined readonly")
                ui.input("Họ tên", value=user.get("full_name", "")).props("outlined readonly").classes("mt-3")
                ui.input("Vai trò", value=role_name(user)).props("outlined readonly").classes("mt-3")
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Tùy chọn hệ thống").classes("font-extrabold mb-4")
                ui.switch("Thông báo thời gian thực", value=True).props("color=green")
                ui.switch("Tự động ghi hình khi có vi phạm", value=True).props("color=green")
                ui.switch("Chế độ kiểm thử AI", value=False).props("color=green")
                ui.button("Lưu cài đặt", on_click=lambda: notify_action("Đã lưu cài đặt mẫu")).classes("bg-[#58c573] text-white mt-4")
    page_shell("settings", None, content)


ensure_schema()

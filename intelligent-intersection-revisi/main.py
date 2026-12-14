
"""
SmartCross - Intelligent Intersection Management
Backend REST API & FSM Server

Arsitektur deployment:
- VPS menjalankan Flask, dashboard, API, dan Fuzzy Sugeno.
- ESP32 mengirim data sensor melalui /api/readings.
- Laptop menjalankan webcam USB dan YOLO11n.
- Laptop mengirim frame dan hasil deteksi ke VPS melalui /api/camera_update.
- Dashboard admin dan pengamat menerima video dari VPS.

CATATAN:
Program ini untuk maket, laboratorium, dan simulasi terisolasi.
Bukan untuk mengendalikan lampu lalu lintas jalan umum.
"""

import json
import os
import csv
import io
import time
import threading
import hmac

from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    Response,
    jsonify,
    render_template,
    request,
    session,
    redirect,
    url_for
)

from smart_computing.fuzzy_sim import (
    compute_fuzzy_sugeno_python
)

from smart_computing.traffic_control import (
    TrafficController,
    parse_readings,
    VALID_PHASES
)


# ============================================================
# 1. KONFIGURASI APLIKASI
# ============================================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SMARTCROSS_SECRET_KEY"
)

if not app.secret_key:
    raise RuntimeError(
        "SMARTCROSS_SECRET_KEY belum diatur."
    )

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,

    SESSION_COOKIE_SECURE=(
        os.environ.get("SMARTCROSS_HTTPS_ONLY", "0") == "1"
    ),

    SESSION_COOKIE_SAMESITE="Lax",

    PERMANENT_SESSION_LIFETIME=3600,

    MAX_CONTENT_LENGTH=(
        2 * 1024 * 1024 + 64 * 1024
    )
)

ADMIN_USERNAME = "admin"
PENGAMAT_USERNAME = "pengamat"

ADMIN_PASSWORD = os.environ.get(
    "SMARTCROSS_ADMIN_PASSWORD"
)

PENGAMAT_PASSWORD = os.environ.get(
    "SMARTCROSS_PENGAMAT_PASSWORD"
)

API_TOKEN = os.environ.get(
    "SMARTCROSS_API_TOKEN"
)

if not all([
    ADMIN_PASSWORD,
    PENGAMAT_PASSWORD,
    API_TOKEN
]):
    raise RuntimeError(
        "Konfigurasi keamanan SmartCross belum lengkap."
    )


# ============================================================
# 2. AUTENTIKASI DAN HAK AKSES
# ============================================================

def role_required(*allowed_roles):

    def decorator(view_function):

        @wraps(view_function)
        def wrapped_view(*args, **kwargs):

            role = session.get("role")

            if role is None:

                if (
                    request.path.startswith("/api/")
                    or request.path == "/video_feed"
                ):

                    return jsonify({
                        "status": "error",
                        "pesan": "Silakan login terlebih dahulu."
                    }), 401

                return redirect(url_for("login"))

            if role not in allowed_roles:

                if (
                    request.path.startswith("/api/")
                    or request.path == "/video_feed"
                ):

                    return jsonify({
                        "status": "error",
                        "pesan": "Anda tidak memiliki hak akses."
                    }), 403

                if role == "admin":
                    return redirect(url_for("index"))

                if role == "pengamat":
                    return redirect(
                        url_for("dashboard_pengamat")
                    )

                return redirect(url_for("login"))

            return view_function(*args, **kwargs)

        return wrapped_view

    return decorator


# ============================================================
# 3. AUTENTIKASI PERANGKAT ESP32 DAN LAPTOP
# ============================================================

def token_esp32_required(view_function):

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        token_dikirim = request.headers.get(
            "X-SmartCross-Key",
            ""
        )

        if not hmac.compare_digest(
            token_dikirim,
            API_TOKEN
        ):

            return jsonify({
                "status": "error",
                "pesan": "Token perangkat tidak valid."
            }), 401

        return view_function(*args, **kwargs)

    return wrapped_view


# ============================================================
# 4. KONFIGURASI SISTEM
# ============================================================

traffic = TrafficController()

last_history = None

kunci_csv = threading.Lock()

kunci_data = threading.Lock()

HOST = "0.0.0.0"

PORT = 5000

CAMERA_TIMEOUT = 5.0

FOLDER_FOTO = "foto_smartcross"

os.makedirs(FOLDER_FOTO, exist_ok=True)


# ============================================================
# 5. STATUS DAN PENYIMPANAN FRAME KAMERA
# ============================================================

kamera_berhenti = threading.Event()

frame_jpeg = None

kamera_aktif = False

pesan_error_kamera = ""

camera_last_seen = 0.0


def camera_is_online():

    # Jangan gunakan kunci_data di sini.
    # Fungsi ini juga dipanggil dari dalam blok kunci_data.

    return (
        camera_last_seen > 0
        and (
            time.monotonic() - camera_last_seen
        ) < CAMERA_TIMEOUT
    )


# ============================================================
# 6. DATA SISTEM
# ============================================================

data_sistem = {

    "sensor": [
        {"vehicle_count": 0},
        {"vehicle_count": 0}
    ],

    "total_hari_ini": 0,

    "fase_esp32": None,

    "sensor_diperbarui": None,

    "durasi_fase": 10.0,

    "sisa_waktu": 0.0,

    "fase": "MERAH_KEDUA",

    "kamera": {

        "lane_a": {
            "jumlah": 0,
            "di_zona": 0,
            "kepadatan_persen": 0,
            "level": "lengang"
        },

        "lane_b": {
            "jumlah": 0,
            "di_zona": 0,
            "kepadatan_persen": 0,
            "level": "lengang"
        },

        "diperbarui": ""
    },

    "pelanggaran": [],

    "total_pelanggaran": 0,

    "log_riwayat": []
}


# ============================================================
# 7. FUNGSI STATUS KEPADATAN
# ============================================================

def hitung_kepadatan(jumlah):

    persen = min(
        100,
        max(0, jumlah * 10)
    )

    if persen < 30:
        level = "lengang"

    elif persen < 70:
        level = "sedang"

    else:
        level = "padat"

    return persen, level


# ============================================================
# 8. FUNGSI MENYIMPAN RIWAYAT
# ============================================================

def simpan_riwayat():

    with kunci_data:

        sensor_a = (
            data_sistem["sensor"][0]["vehicle_count"]
        )

        sensor_b = (
            data_sistem["sensor"][1]["vehicle_count"]
        )

        kamera_a = (
            data_sistem["kamera"]["lane_a"]["jumlah"]
        )

        kamera_b = (
            data_sistem["kamera"]["lane_b"]["jumlah"]
        )

        baris = {

            "waktu": datetime.now().strftime("%H:%M:%S"),

            "count_a": sensor_a,

            "yolo_a": kamera_a,

            "count_b": sensor_b,

            "yolo_b": kamera_b,

            "fase": data_sistem["fase"],

            "durasi": data_sistem["durasi_fase"]
        }

        data_sistem["log_riwayat"].append(baris)

        if len(data_sistem["log_riwayat"]) > 500:
            data_sistem["log_riwayat"].pop(0)

    try:

        with kunci_csv:

            path = "log_sensor_revisi.csv"

            baru = (
                not os.path.exists(path)
                or os.path.getsize(path) == 0
            )

            with open(
                path,
                "a",
                newline="",
                encoding="utf-8"
            ) as f:

                writer = csv.DictWriter(
                    f,
                    fieldnames=list(baris)
                )

                if baru:
                    writer.writeheader()

                writer.writerow(baris)

    except OSError as error:

        print(
            "[CSV] Gagal menyimpan riwayat:",
            error
        )


# ============================================================
# 9. LOGIN
# ============================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if session.get("role") == "admin":

        return redirect(
            url_for("index")
        )

    if session.get("role") == "pengamat":

        return redirect(
            url_for("dashboard_pengamat")
        )

    pesan = ""

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        if (
            username == ADMIN_USERNAME
            and hmac.compare_digest(
                password,
                ADMIN_PASSWORD
            )
        ):

            session.clear()

            session["username"] = ADMIN_USERNAME

            session["role"] = "admin"

            session.permanent = True

            return redirect(
                url_for("index")
            )

        elif (
            username == PENGAMAT_USERNAME
            and hmac.compare_digest(
                password,
                PENGAMAT_PASSWORD
            )
        ):

            session.clear()

            session["username"] = PENGAMAT_USERNAME

            session["role"] = "pengamat"

            session.permanent = True

            return redirect(
                url_for("dashboard_pengamat")
            )

        else:

            pesan = "Username atau password salah."

    return render_template(
        "login.html",
        pesan=pesan
    )


# ============================================================
# 10. LOGOUT
# ============================================================

@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(
        url_for("login")
    )


# ============================================================
# 11. DASHBOARD ADMIN
# ============================================================

@app.route("/")
@role_required("admin")
def index():

    return render_template(
        "index.html"
    )


# ============================================================
# 12. DASHBOARD PENGAMAT
# ============================================================

@app.route("/pengamat")
@role_required("pengamat")
def dashboard_pengamat():

    return render_template(
        "pengamat.html"
    )


# ============================================================
# 13. API DATA LIVE
# ============================================================

@app.route("/api/live_data")
@role_required("admin", "pengamat")
def live_data():

    with kunci_data:

        now = time.monotonic()

        online = traffic.online(now)

        hasil = {

            "esp32_online": online,

            "fase_esp32": (
                data_sistem["fase_esp32"]
                if online
                else None
            ),

            "sensor_diperbarui": (
                data_sistem["sensor_diperbarui"]
            ),

            "sensor": data_sistem["sensor"],

            "total_hari_ini": (
                data_sistem["total_hari_ini"]
            ),

            "durasi_fase": (
                data_sistem["durasi_fase"]
            ),

            "sisa_waktu": traffic.remaining(now),

            "fase": (
                data_sistem["fase"]
                if online
                else None
            ),

            "kamera": data_sistem["kamera"],

            "pelanggaran": data_sistem["pelanggaran"],

            "total_pelanggaran": (
                data_sistem["total_pelanggaran"]
            ),

            "log_riwayat": data_sistem["log_riwayat"],

            "kamera_aktif": camera_is_online()
        }

    if session.get("role") == "pengamat":

        hasil.pop("pelanggaran", None)

        hasil.pop("total_pelanggaran", None)

        hasil.pop("log_riwayat", None)

    return jsonify(hasil)


# ============================================================
# 14. API PENERIMA DATA ESP32
# ============================================================

@app.route(
    "/api/readings",
    methods=["POST"]
)
@token_esp32_required
def readings():

    global last_history

    try:

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify({

                "status": "error",

                "pesan": "Format data JSON tidak valid."

            }), 400

        sensor = parse_readings(data)

        jumlah_ir_a = sensor[0]["vehicle_count"]

        jumlah_ir_b = sensor[1]["vehicle_count"]

        fase_lapor = data.get("fase_aktual")

        if fase_lapor not in VALID_PHASES:
            fase_lapor = None

        now = time.monotonic()

        # Ambil status kamera sebelum masuk blok kunci.
        kamera_online = camera_is_online()

        with kunci_data:

            data_sistem["sensor"] = sensor

            data_sistem["sensor_diperbarui"] = (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            )

            data_sistem["fase_esp32"] = fase_lapor

            yolo_a = (
                data_sistem["kamera"]["lane_a"]["jumlah"]
                if kamera_online
                else 0
            )

            yolo_b = (
                data_sistem["kamera"]["lane_b"]["jumlah"]
                if kamera_online
                else 0
            )

            durasi_a = compute_fuzzy_sugeno_python(
                yolo_a,
                jumlah_ir_a
            )

            durasi_b = compute_fuzzy_sugeno_python(
                yolo_b,
                jumlah_ir_b
            )

            fase = traffic.update(
                now,
                durasi_a,
                durasi_b,
                resync=data.get("mode_aman") is True
            )

            data_sistem["fase"] = fase

            data_sistem["durasi_fase"] = traffic.duration

            data_sistem["sisa_waktu"] = (
                traffic.remaining(now)
            )

            data_sistem["total_hari_ini"] = (
                jumlah_ir_a + jumlah_ir_b
            )

            simpan = (
                last_history is None
                or now - last_history >= 5.0
            )

            if simpan:
                last_history = now

        if simpan:
            simpan_riwayat()

        print(
            f"[ESP32] A={jumlah_ir_a} B={jumlah_ir_b} "
            f"| laporan={fase_lapor} | perintah={fase}"
        )

        return jsonify({

            "status": "success",

            "fase": fase,

            "durasi_a": durasi_a,

            "durasi_b": durasi_b

        })

    except (ValueError, TypeError) as error:

        return jsonify({

            "status": "error",

            "pesan": str(error)

        }), 400

    except Exception as error:

        print("[ERROR API]", error)

        return jsonify({

            "status": "error",

            "pesan": "Kesalahan internal"

        }), 500


# ============================================================
# 15. API PENERIMA FRAME DAN DATA KAMERA DARI LAPTOP
# ============================================================

@app.route(
    "/api/camera_update",
    methods=["POST"]
)
@token_esp32_required
def camera_update():

    global frame_jpeg
    global kamera_aktif
    global pesan_error_kamera
    global camera_last_seen

    try:

        file_frame = request.files.get("frame")

        if file_frame is None:

            return jsonify({

                "status": "error",

                "pesan": "Frame kamera tidak ditemukan."

            }), 400

        gambar = file_frame.read()

        if (
            not gambar
            or len(gambar) > 2 * 1024 * 1024
            or not gambar.startswith(b"\xff\xd8")
            or not gambar.endswith(b"\xff\xd9")
        ):

            return jsonify({

                "status": "error",

                "pesan": "Format atau ukuran JPEG tidak valid."

            }), 400

        metadata_text = request.form.get(
            "metadata",
            "{}"
        )

        metadata = json.loads(metadata_text)

        if not isinstance(metadata, dict):

            return jsonify({

                "status": "error",

                "pesan": "Metadata tidak valid."

            }), 400

        jumlah_a = int(
            metadata.get("jumlah_a", 0)
        )

        jumlah_b = int(
            metadata.get("jumlah_b", 0)
        )

        if not (
            0 <= jumlah_a <= 500
            and 0 <= jumlah_b <= 500
        ):

            return jsonify({

                "status": "error",

                "pesan": "Jumlah kendaraan tidak valid."

            }), 400

        persen_a, level_a = hitung_kepadatan(
            jumlah_a
        )

        persen_b, level_b = hitung_kepadatan(
            jumlah_b
        )

        peringatan = metadata.get(
            "peringatan",
            []
        )

        if not isinstance(peringatan, list):
            peringatan = []

        with kunci_data:

            frame_jpeg = gambar

            camera_last_seen = time.monotonic()

            kamera_aktif = True

            pesan_error_kamera = ""

            data_sistem["kamera"]["lane_a"] = {

                "jumlah": jumlah_a,

                "di_zona": jumlah_a,

                "kepadatan_persen": persen_a,

                "level": level_a
            }

            data_sistem["kamera"]["lane_b"] = {

                "jumlah": jumlah_b,

                "di_zona": jumlah_b,

                "kepadatan_persen": persen_b,

                "level": level_b
            }

            data_sistem["kamera"]["diperbarui"] = (
                datetime.now().strftime("%H:%M:%S")
            )

            for item in peringatan[:20]:

                if not isinstance(item, dict):
                    continue

                jalur = item.get("jalur")

                if jalur not in ("A", "B"):
                    continue

                data_sistem["pelanggaran"].insert(
                    0,
                    {

                        "waktu": datetime.now().strftime(
                            "%H:%M:%S"
                        ),

                        "jenis": str(
                            item.get(
                                "jenis",
                                "Peringatan kamera"
                            )
                        )[:100],

                        "jalur": jalur,

                        "id": str(
                            item.get("id", "")
                        )[:30]
                    }
                )

                data_sistem["total_pelanggaran"] += 1

            data_sistem["pelanggaran"] = (
                data_sistem["pelanggaran"][:100]
            )

        return jsonify({

            "status": "success",

            "pesan": "Data kamera berhasil diterima."

        })

    except (ValueError, TypeError, json.JSONDecodeError) as error:

        return jsonify({

            "status": "error",

            "pesan": str(error)

        }), 400

    except Exception as error:

        print(
            "[ERROR CAMERA API]",
            error
        )

        return jsonify({

            "status": "error",

            "pesan": "Kesalahan internal."

        }), 500


# ============================================================
# 16. API STATUS FASE UNTUK LAPTOP VISION AGENT
# ============================================================

@app.route("/api/camera_control")
@token_esp32_required
def camera_control():

    now = time.monotonic()

    with kunci_data:

        esp32_online = traffic.online(now)

        fase = (
            data_sistem["fase"]
            if esp32_online
            else None
        )

    return jsonify({

        "status": "success",

        "esp32_online": esp32_online,

        "fase": fase

    })


# ============================================================
# 17. ALIRAN VIDEO WEBCAM
# ============================================================

def aliran_video():

    while True:

        with kunci_data:

            gambar = frame_jpeg

        if gambar is None:

            time.sleep(0.1)

            continue

        yield (

            b"--frame\r\n"

            b"Content-Type: image/jpeg\r\n\r\n"

            + gambar

            + b"\r\n"
        )


@app.route("/video_feed")
@role_required("admin", "pengamat")
def video_feed():

    return Response(

        aliran_video(),

        mimetype=(
            "multipart/x-mixed-replace; boundary=frame"
        )
    )


# ============================================================
# 18. API RIWAYAT CSV
# KHUSUS ADMIN
# ============================================================

@app.route("/api/history")
@role_required("admin")
def history():

    if request.args.get("export") != "csv":

        return jsonify({

            "status": "error",

            "pesan": "Gunakan parameter export=csv"

        }), 400

    with kunci_data:

        rows = list(
            data_sistem["log_riwayat"]
        )

    output = io.StringIO()

    kolom = [

        "waktu",

        "count_a",

        "yolo_a",

        "count_b",

        "yolo_b",

        "fase",

        "durasi"
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=kolom
    )

    writer.writeheader()

    writer.writerows(rows)

    return Response(

        output.getvalue(),

        mimetype="text/csv",

        headers={

            "Content-Disposition":
            "attachment; filename=riwayat_smartcross.csv"

        }
    )


# ============================================================
# 19. API STATUS KAMERA
# ============================================================

@app.route("/api/camera_status")
@role_required("admin", "pengamat")
def camera_status():

    online = camera_is_online()

    with kunci_data:

        error_kamera = pesan_error_kamera

    return jsonify({

        "aktif": online,

        "pesan_error": (
            error_kamera
            if not online
            else ""
        )

    })


# ============================================================
# 20. MENJALANKAN SMARTCROSS
# ============================================================

if __name__ == "__main__":

    print("=" * 55)

    print(
        "SMARTCROSS - INTELLIGENT INTERSECTION MANAGEMENT"
    )

    print("=" * 55)

    # VPS TIDAK membuka webcam USB.
    # Webcam dan YOLO dijalankan dari laptop melalui vision_agent.py.

    print("[INFO] Server Flask disiapkan.")

    print("[INFO] Kamera menunggu koneksi dari laptop.")

    print("[INFO] Login: http://localhost:5000/login")

    print("[INFO] Dashboard Admin: http://localhost:5000")

    print(
        "[INFO] Dashboard Pengamat: "
        "http://localhost:5000/pengamat"
    )

    print("[INFO] Mode: DEMONSTRASI TERISOLASI")

    print(
        "[INFO] Kendali fase adaptif aktif saat ESP32 mengirim data."
    )

    print("=" * 55)

    app.run(

        host=HOST,

        port=PORT,

        debug=False,

        threaded=True,

        use_reloader=False

    )

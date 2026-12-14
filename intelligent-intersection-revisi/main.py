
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

app.secret_key = os.environ.get("SMARTCROSS_SECRET_KEY")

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

    PERMANENT_SESSION_LIFETIME=3600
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

            # Belum login.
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

            # Login tetapi tidak mempunyai hak akses.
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
# 3. AUTENTIKASI KHUSUS ESP32
# ============================================================

def token_esp32_required(view_function):

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        token_dikirim = request.headers.get(
            "X-SmartCross-Key", ""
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

MODEL = "yolo11n.pt"

HOST = "0.0.0.0"

PORT = 5000

FOLDER_FOTO = "foto_smartcross"

os.makedirs(FOLDER_FOTO, exist_ok=True)


# ============================================================
# 5. PENGELOLAAN THREAD DAN KAMERA
# ============================================================

kamera_berhenti = threading.Event()

frame_jpeg = None

kamera_aktif = False

pesan_error_kamera = ""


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

        sensor_a = data_sistem["sensor"][0]["vehicle_count"]

        sensor_b = data_sistem["sensor"][1]["vehicle_count"]

        kamera_a = data_sistem["kamera"]["lane_a"]["jumlah"]

        kamera_b = data_sistem["kamera"]["lane_b"]["jumlah"]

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

        print("[CSV] Gagal menyimpan riwayat:", error)


# ============================================================
# 9. PROSES COMPUTER VISION
# YOLO11n + CENTROID TRACKER
# ============================================================

def proses_kamera():

    global frame_jpeg
    global kamera_aktif
    global pesan_error_kamera

    kamera = None

    try:

        import cv2

        from ultralytics import YOLO

        from vision.smartcross_vision import (
            CentroidTracker,
            KELAS_KENDARAAN,
            INDEX_KAMERA,
            LEBAR,
            TINGGI,
            CONF,
            UKURAN_YOLO,
            WARNA_KENDARAAN,
            WARNA_PERINGATAN,
            WARNA_TEKS,
            tentukan_jalur,
            cek_garis_tengah,
            cek_lampu_merah,
            gambar_area,
            lampu_merah
        )

        print("[INFO] Memuat model YOLO11n...")

        model = YOLO(MODEL)

        print("[OK] Model YOLO berhasil dimuat.")

        print(
            "[INFO] Membuka webcam USB indeks",
            INDEX_KAMERA
        )

        kamera = cv2.VideoCapture(
            INDEX_KAMERA,
            cv2.CAP_MSMF
        )

        if not kamera.isOpened():

            raise RuntimeError(
                "Webcam USB tidak dapat dibuka."
            )

        kamera.set(
            cv2.CAP_PROP_FRAME_WIDTH,
            LEBAR
        )

        kamera.set(
            cv2.CAP_PROP_FRAME_HEIGHT,
            TINGGI
        )

        kamera.set(
            cv2.CAP_PROP_BUFFERSIZE,
            1
        )

        print("[OK] Webcam berhasil dibuka.")

        tracker = CentroidTracker(
            jarak_maks=80,
            hilang_maks=10
        )

        waktu_frame_lalu = time.monotonic()

        with kunci_data:

            kamera_aktif = True

            pesan_error_kamera = ""

        while not kamera_berhenti.is_set():

            berhasil, frame = kamera.read()

            if not berhasil or frame is None:

                print(
                    "[PERINGATAN] Frame webcam gagal dibaca."
                )

                time.sleep(0.1)

                continue

            frame = cv2.resize(
                frame,
                (LEBAR, TINGGI)
            )

            frame = cv2.flip(frame, 1)

            # ------------------------------------------------
            # DETEKSI YOLO
            # ------------------------------------------------

            hasil = model.predict(
                frame,
                conf=CONF,
                imgsz=UKURAN_YOLO,
                classes=list(KELAS_KENDARAAN.keys()),
                verbose=False
            )[0]

            deteksi = []

            if hasil.boxes is not None:

                for box in hasil.boxes:

                    kelas_id = int(
                        box.cls[0].item()
                    )

                    if kelas_id not in KELAS_KENDARAAN:
                        continue

                    x1, y1, x2, y2 = (
                        box.xyxy[0]
                        .cpu()
                        .numpy()
                        .astype(int)
                    )

                    titik = (
                        (x1 + x2) // 2,
                        y2
                    )

                    jenis = KELAS_KENDARAAN[
                        kelas_id
                    ]

                    kotak = (
                        x1,
                        y1,
                        x2,
                        y2
                    )

                    deteksi.append(
                        (jenis, titik, kotak)
                    )

            # ------------------------------------------------
            # STATUS LAMPU DARI ESP32
            # ------------------------------------------------

            with kunci_data:

                fase_esp32 = (
                    data_sistem["fase_esp32"]
                    if traffic.online(time.monotonic())
                    else None
                )

            lampu_merah["A"] = fase_esp32 in (
                "MERAH_KEDUA",
                "HIJAU_B",
                "KUNING_B"
            )

            lampu_merah["B"] = fase_esp32 in (
                "MERAH_KEDUA",
                "HIJAU_A",
                "KUNING_A"
            )

            # ------------------------------------------------
            # CENTROID TRACKER
            # ------------------------------------------------

            kendaraan_aktif = tracker.update(deteksi)

            jumlah_a = 0

            jumlah_b = 0

            peringatan_baru = []

            for tid, jenis, titik, kotak in kendaraan_aktif:

                jalur = tentukan_jalur(titik)

                if jalur == "A":
                    jumlah_a += 1

                else:
                    jumlah_b += 1

                # Pemeriksaan garis tengah.
                if cek_garis_tengah(tracker, tid):

                    peringatan_baru.append({

                        "waktu": datetime.now().strftime(
                            "%H:%M:%S"
                        ),

                        "jenis": "Dugaan melintasi garis tengah",

                        "jalur": jalur,

                        "id": tid
                    })

                # Pemeriksaan garis saat lampu merah.
                if cek_lampu_merah(
                    tracker,
                    tid,
                    jalur
                ):

                    peringatan_baru.append({

                        "waktu": datetime.now().strftime(
                            "%H:%M:%S"
                        ),

                        "jenis": "Dugaan melintasi garis saat merah",

                        "jalur": jalur,

                        "id": tid
                    })

                x1, y1, x2, y2 = kotak

                data_tracker = tracker.kendaraan[tid]

                ada_peringatan = (
                    data_tracker["pelanggaran_tengah"]
                    or data_tracker["pelanggaran_merah"]
                )

                warna = (
                    WARNA_PERINGATAN
                    if ada_peringatan
                    else WARNA_KENDARAAN
                )

                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    warna,
                    2
                )

                cv2.circle(
                    frame,
                    titik,
                    4,
                    (255, 0, 255),
                    -1
                )

                cv2.putText(
                    frame,
                    f"ID {tid} {jenis} - {jalur}",
                    (x1, max(15, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    warna,
                    2
                )

            # ------------------------------------------------
            # GAMBAR AREA PEMANTAUAN
            # ------------------------------------------------

            gambar_area(frame)

            cv2.putText(
                frame,
                f"Kendaraan A: {jumlah_a}",
                (10, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                WARNA_TEKS,
                2
            )

            cv2.putText(
                frame,
                f"Kendaraan B: {jumlah_b}",
                (LEBAR // 2 + 10, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                WARNA_TEKS,
                2
            )

            # ------------------------------------------------
            # STATUS LAMPU SIMULASI
            # ------------------------------------------------

            for jalur, posisi_x in [
                ("A", 10),
                ("B", LEBAR // 2 + 10)
            ]:

                status = (

                    "TIDAK DIKETAHUI"
                    if fase_esp32 is None

                    else "MERAH"
                    if lampu_merah[jalur]

                    else "TIDAK MERAH"
                )

                cv2.putText(
                    frame,
                    f"Lampu {jalur}: {status}",
                    (posisi_x, 100),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (
                        WARNA_PERINGATAN
                        if lampu_merah[jalur]
                        else WARNA_TEKS
                    ),
                    2
                )

            # ------------------------------------------------
            # INFORMASI FPS
            # ------------------------------------------------

            fps = 1 / max(
                0.001,
                time.monotonic() - waktu_frame_lalu
            )

            cv2.putText(
                frame,
                f"FPS: {fps:.1f}",
                (10, TINGGI - 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                WARNA_TEKS,
                1
            )

            # ------------------------------------------------
            # SIMPAN DATA KE DASHBOARD
            # ------------------------------------------------

            persen_a, level_a = hitung_kepadatan(
                jumlah_a
            )

            persen_b, level_b = hitung_kepadatan(
                jumlah_b
            )

            with kunci_data:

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

                for item in peringatan_baru:

                    data_sistem["pelanggaran"].insert(
                        0,
                        item
                    )

                    data_sistem["total_pelanggaran"] += 1

                data_sistem["pelanggaran"] = (
                    data_sistem["pelanggaran"][:100]
                )

            # ------------------------------------------------
            # SIMPAN FRAME WEBCAM
            # ------------------------------------------------

            berhasil_encode, buffer = cv2.imencode(
                ".jpg",
                frame,
                [
                    int(cv2.IMWRITE_JPEG_QUALITY),
                    80
                ]
            )

            if berhasil_encode:

                with kunci_data:

                    frame_jpeg = buffer.tobytes()

            waktu_frame_lalu = time.monotonic()

    except Exception as error:

        with kunci_data:

            kamera_aktif = False

            pesan_error_kamera = str(error)

        print("[ERROR CAMERA]", error)

    finally:

        if kamera is not None:
            kamera.release()

        with kunci_data:
            kamera_aktif = False

        print("[INFO] Proses webcam dihentikan.")


# ============================================================
# 10. LOGIN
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
# 11. LOGOUT
# ============================================================

@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(
        url_for("login")
    )


# ============================================================
# 12. DASHBOARD ADMIN
# ============================================================

@app.route("/")
@role_required("admin")
def index():

    return render_template(
        "index.html"
    )


# ============================================================
# 13. DASHBOARD PENGAMAT
# ============================================================

@app.route("/pengamat")
@role_required("pengamat")
def dashboard_pengamat():

    return render_template(
        "pengamat.html"
    )


# ============================================================
# 14. API DATA LIVE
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

            "kamera_aktif": kamera_aktif
        }

    # Pengamat hanya menerima data pemantauan.
    if session.get("role") == "pengamat":

        hasil.pop("pelanggaran", None)

        hasil.pop("total_pelanggaran", None)

        hasil.pop("log_riwayat", None)

    return jsonify(hasil)


# ============================================================
# 15. API PENERIMA DATA ESP32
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
                if kamera_aktif
                else 0
            )

            yolo_b = (
                data_sistem["kamera"]["lane_b"]["jumlah"]
                if kamera_aktif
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
# 16. ALIRAN VIDEO WEBCAM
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
# 17. API RIWAYAT CSV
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
# 18. API STATUS KAMERA
# ============================================================

@app.route("/api/camera_status")
@role_required("admin", "pengamat")
def camera_status():

    with kunci_data:

        return jsonify({

            "aktif": kamera_aktif,

            "pesan_error": pesan_error_kamera

        })


# ============================================================
# 19. MENJALANKAN SMARTCROSS
# ============================================================

if __name__ == "__main__":

    print("=" * 55)

    print(
        "SMARTCROSS - INTELLIGENT INTERSECTION MANAGEMENT"
    )

    print("=" * 55)

    kamera_berhenti.clear()

    thread_kamera = threading.Thread(

        target=proses_kamera,

        daemon=True

    )

    thread_kamera.start()

    print("[INFO] Server Flask disiapkan.")

    print("[INFO] Login: http://localhost:5000/login")

    print("[INFO] Dashboard Admin: http://localhost:5000")

    print("[INFO] Dashboard Pengamat: http://localhost:5000/pengamat")

    print("[INFO] Mode: DEMONSTRASI TERISOLASI")

    print(
        "[INFO] Kendali fase adaptif aktif saat ESP32 mengirim data."
    )

    print("=" * 55)

    try:

        app.run(

            host=HOST,

            port=PORT,

            debug=False,

            threaded=True,

            use_reloader=False

        )

    except KeyboardInterrupt:

        print("\n[INFO] SmartCross dihentikan.")

    finally:

        kamera_berhenti.set()

        thread_kamera.join(timeout=3)

        print("[INFO] Semua proses selesai.")

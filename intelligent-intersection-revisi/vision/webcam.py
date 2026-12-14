
"""
SmartCross - Deteksi YOLO11n + Tracking ByteTrack
Tahap 5 dan 6

Jalankan dari folder utama proyek:
python vision/deteksi_yolo.py

Tekan Q untuk keluar.
"""

import time

import cv2
from ultralytics import YOLO


# ============================================================
# PENGATURAN
# ============================================================

INDEX_KAMERA = 1
MODEL = "yolo11n.pt"

CONF = 0.25
UKURAN = 480

LEBAR_KAMERA = 640
TINGGI_KAMERA = 480

SEMUA_KELAS = True

NAMA_KENDARAAN = {
    2: "mobil",
    3: "motor",
    5: "bus",
    7: "truk"
}

KELAS_DIPAKAI = (
    None
    if SEMUA_KELAS
    else list(NAMA_KENDARAAN.keys())
)


# ============================================================
# MEMUAT MODEL YOLO
# ============================================================

print("[INFO] Memuat model YOLO11n...")

model = YOLO(MODEL)

print("[OK] Model YOLO berhasil dimuat.")


# ============================================================
# MEMBUKA WEBCAM
# ============================================================

print("[INFO] Membuka webcam...")

cap = cv2.VideoCapture(
    INDEX_KAMERA,
    cv2.CAP_MSMF
)

cap.set(
    cv2.CAP_PROP_FRAME_WIDTH,
    LEBAR_KAMERA
)

cap.set(
    cv2.CAP_PROP_FRAME_HEIGHT,
    TINGGI_KAMERA
)

if not cap.isOpened():
    raise SystemExit(
        f"Kamera index {INDEX_KAMERA} tidak bisa dibuka."
    )

print("[OK] Webcam berhasil dibuka.")


# ============================================================
# PENGATURAN FPS
# ============================================================

waktu_lalu = time.time()
fps = 0.0


# ============================================================
# PROGRAM UTAMA
# ============================================================

try:

    print("[INFO] SmartCross YOLO berjalan.")
    print("[INFO] Tekan Q untuk keluar.")

    while True:

        # ----------------------------------------------------
        # MEMBACA FRAME KAMERA
        # ----------------------------------------------------

        ok, frame = cap.read()

        if not ok:
            print("[ERROR] Gagal membaca frame dari kamera.")
            break

        # ----------------------------------------------------
        # DETEKSI YOLO + TRACKING BYTETRACK
        # ----------------------------------------------------

        hasil = model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            classes=KELAS_DIPAKAI,
            conf=CONF,
            imgsz=UKURAN,
            verbose=False
        )[0]

        # ----------------------------------------------------
        # MENGAMBIL HASIL DETEKSI
        # ----------------------------------------------------

        jumlah = 0
        deteksi = []

        kotak = hasil.boxes

        if kotak is not None and len(kotak) > 0:

            xyxy = kotak.xyxy.cpu().numpy().astype(int)
            kelas = kotak.cls.cpu().numpy().astype(int)
            yakin = kotak.conf.cpu().numpy()

            if kotak.id is not None:
                ids = kotak.id.cpu().numpy().astype(int)
            else:
                ids = [None] * len(kelas)

            for (
                (x1, y1, x2, y2),
                k,
                c,
                tid
            ) in zip(xyxy, kelas, yakin, ids):

                # Nama objek
                nama = NAMA_KENDARAAN.get(
                    int(k),
                    model.names.get(int(k), str(k))
                )

                # Label objek
                if tid is None:
                    label = f"{nama} {c:.2f}"
                else:
                    label = f"ID{tid} {nama} {c:.2f}"

                # Menggambar kotak deteksi
                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    (0, 200, 0),
                    2
                )

                # Menampilkan label
                cv2.putText(
                    frame,
                    label,
                    (x1, max(15, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 200, 0),
                    2
                )

                # Menghitung jumlah objek
                jumlah += 1

                # Menyimpan kendaraan yang memiliki ID tracking
                if tid is not None and int(k) in NAMA_KENDARAAN:

                    titik = (
                        (x1 + x2) // 2,
                        y2
                    )

                    deteksi.append((
                        int(tid),
                        nama,
                        titik
                    ))

        # ----------------------------------------------------
        # MENGHITUNG FPS
        # ----------------------------------------------------

        sekarang = time.time()

        fps = (
            0.9 * fps
            + 0.1 * (
                1.0 / max(1e-6, sekarang - waktu_lalu)
            )
        )

        waktu_lalu = sekarang

        # ----------------------------------------------------
        # MENAMPILKAN INFORMASI
        # ----------------------------------------------------

        cv2.putText(
            frame,
            f"Objek: {jumlah} | FPS: {fps:.1f}",
            (10, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 0, 255),
            2
        )

        cv2.imshow(
            "SmartCross - YOLO11n + ByteTrack",
            frame
        )

        # ----------------------------------------------------
        # KELUAR DARI PROGRAM
        # ----------------------------------------------------

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

finally:

    cap.release()
    cv2.destroyAllWindows()

    print("[INFO] Deteksi YOLO dihentikan.")

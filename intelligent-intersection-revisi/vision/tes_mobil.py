
"""
SmartCross - Tes deteksi mobil mainan
Tanpa kalibrasi dan tanpa server.

Jalankan dari folder utama:
python vision/tes_mobil.py

Tombol:
  =  naikkan CONF
  -  turunkan CONF
  A  semua objek / hanya kendaraan
  U  ganti ukuran proses (480 / 640 / 960)
  S  simpan foto
  Q  keluar
"""

import os
import time

import cv2
from ultralytics import YOLO


# ============================================================
# KONFIGURASI
# ============================================================

INDEX_KAMERA = 2

LEBAR_KAMERA = 1280
TINGGI_KAMERA = 720

LEBAR_TAMPILAN = 1280
TINGGI_TAMPILAN = 720


MODEL = "yolo11n.pt"

KENDARAAN = {
    2: "mobil",
    3: "motor",
    5: "bus",
    7: "truk"
}

UKURAN_PILIHAN = [480, 640, 960]

FOLDER_FOTO = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "foto_mobil"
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
    cv2.CAP_DSHOW
)

cap.set(
    cv2.CAP_PROP_FOURCC,
    cv2.VideoWriter_fourcc(*"MJPG")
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
# PENGATURAN DETEKSI
# ============================================================

conf = 0.25

idx_ukuran = 0

semua = True

pesan = ""
pesan_sampai = 0.0


# ============================================================
# PROGRAM UTAMA
# ============================================================

try:

    print("[INFO] Tes deteksi SmartCross berjalan.")
    print("[INFO] Tekan Q untuk keluar.")

    while True:

        # ----------------------------------------------------
        # MEMBACA FRAME KAMERA
        # ----------------------------------------------------

        ok, frame = cap.read()

        if not ok:
            print("[ERROR] Gagal membaca frame dari kamera.")
            break

        # Membalik gambar secara horizontal
        frame = cv2.flip(frame, 1)

        # Menyimpan gambar asli untuk fitur foto
        mentah = frame.copy()

        # ----------------------------------------------------
        # DETEKSI YOLO
        # ----------------------------------------------------

        hasil = model.predict(
            frame,
            conf=conf,
            imgsz=UKURAN_PILIHAN[idx_ukuran],
            classes=(
                None
                if semua
                else list(KENDARAAN.keys())
            ),
            verbose=False
        )[0]

        # ----------------------------------------------------
        # MENGAMBIL HASIL DETEKSI
        # ----------------------------------------------------

        jumlah = 0
        jumlah_kendaraan = 0

        if hasil.boxes is not None:

            for kotak in hasil.boxes:

                x1, y1, x2, y2 = (
                    kotak.xyxy[0]
                    .cpu()
                    .numpy()
                    .astype(int)
                )

                k = int(kotak.cls[0])

                keyakinan = float(kotak.conf[0])

                nama = model.names.get(
                    k,
                    str(k)
                )

                # ------------------------------------------------
                # WARNA KOTAK
                # ------------------------------------------------

                if k in KENDARAAN:
                    warna = (0, 200, 0)
                    jumlah_kendaraan += 1
                else:
                    warna = (0, 165, 255)

                # ------------------------------------------------
                # MENGGAMBAR KOTAK
                # ------------------------------------------------

                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    warna,
                    2
                )

                # ------------------------------------------------
                # MENAMPILKAN LABEL
                # ------------------------------------------------

                cv2.putText(
                    frame,
                    f"{nama} {keyakinan:.2f}",
                    (x1, max(15, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    warna,
                    2
                )

                jumlah += 1

        # ----------------------------------------------------
        # INFORMASI DETEKSI
        # ----------------------------------------------------

        cv2.putText(
            frame,
            (
                f"CONF {conf:.2f} | "
                f"Ukuran {UKURAN_PILIHAN[idx_ukuran]} | "
                f"{'SEMUA OBJEK' if semua else 'KENDARAAN SAJA'} | "
                f"Terdeteksi {jumlah}"
            ),
            (10, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 255),
            2
        )

        cv2.putText(
            frame,
            (
                "= / - : CONF | A : mode | "
                "U : ukuran | S : simpan foto | Q : keluar"
            ),
            (10, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1
        )

        # ----------------------------------------------------
        # PESAN FOTO
        # ----------------------------------------------------

        if time.time() < pesan_sampai:

            cv2.putText(
                frame,
                pesan,
                (10, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 255),
                2
            )

        # ----------------------------------------------------
        # MENAMPILKAN HASIL
        # ----------------------------------------------------

        cv2.imshow(
            "Tes deteksi mobil mainan",
            frame
        )

        t = cv2.waitKey(1) & 0xFF

        # ----------------------------------------------------
        # TOMBOL KELUAR
        # ----------------------------------------------------

        if t == ord("q"):
            break

        # ----------------------------------------------------
        # MENAIKKAN CONF
        # ----------------------------------------------------

        elif t == ord("="):
            conf = min(0.95, conf + 0.05)

        # ----------------------------------------------------
        # MENURUNKAN CONF
        # ----------------------------------------------------

        elif t == ord("-"):
            conf = max(0.05, conf - 0.05)

        # ----------------------------------------------------
        # MENGGANTI MODE DETEKSI
        # ----------------------------------------------------

        elif t == ord("a"):
            semua = not semua

        # ----------------------------------------------------
        # MENGGANTI UKURAN YOLO
        # ----------------------------------------------------

        elif t == ord("u"):
            idx_ukuran = (
                idx_ukuran + 1
            ) % len(UKURAN_PILIHAN)

        # ----------------------------------------------------
        # MENYIMPAN FOTO
        # ----------------------------------------------------

        elif t == ord("s"):

            os.makedirs(
                FOLDER_FOTO,
                exist_ok=True
            )

            nama_file = os.path.join(
                FOLDER_FOTO,
                time.strftime(
                    "mobil_%Y%m%d_%H%M%S.jpg"
                )
            )

            berhasil = cv2.imwrite(
                nama_file,
                mentah
            )

            if berhasil:
                pesan = "Foto berhasil disimpan!"
                print(f"[OK] Foto tersimpan: {nama_file}")
            else:
                pesan = "Gagal menyimpan foto!"

            pesan_sampai = time.time() + 2

finally:

    cap.release()
    cv2.destroyAllWindows()

    print("[INFO] Tes deteksi SmartCross dihentikan.")

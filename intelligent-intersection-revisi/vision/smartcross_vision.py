
# ============================================================
# SMARTCROSS - INTELLIGENT INTERSECTION MANAGEMENT
# Computer Vision - YOLO11n + Centroid Tracking
# Tanpa ByteTrack
# Dua Jalur: A dan B
# ============================================================

import cv2
import time
import math
from ultralytics import YOLO

# ============================================================
# KONFIGURASI
# ============================================================

MODEL = "yolo11n.pt"

INDEX_KAMERA = 1

LEBAR = 640
TINGGI = 480

CONF = 0.25
UKURAN_YOLO = 640

NAMA_JENDELA = "SMARTCROSS - COMPUTER VISION"

# Kelas kendaraan COCO YOLO
KELAS_KENDARAAN = {
    2: "Mobil",
    3: "Motor",
    5: "Bus",
    7: "Truk"
}

WARNA_KENDARAAN = (0, 255, 0)
WARNA_PERINGATAN = (0, 0, 255)
WARNA_TEKS = (255, 255, 255)

# ============================================================
# KONFIGURASI AREA PEMANTAUAN
# ============================================================

GARIS_TENGAH_X = LEBAR // 2

GARIS_BERHENTI_A = 360
GARIS_BERHENTI_B = 360

# Status lampu simulasi.
# True = merah, False = bukan merah.
lampu_merah = {
    "A": False,
    "B": False
}

# ============================================================
# CENTROID TRACKER
# ============================================================

class CentroidTracker:

    def __init__(
        self,
        jarak_maks=80,
        hilang_maks=10
    ):

        self.id_berikutnya = 1
        self.kendaraan = {}

        self.jarak_maks = jarak_maks
        self.hilang_maks = hilang_maks

    def update(self, deteksi):

        hasil = []
        id_terpakai = set()

        for data_baru in deteksi:

            jenis, titik, kotak = data_baru

            kandidat = None
            jarak_terdekat = self.jarak_maks

            for tid, data_lama in self.kendaraan.items():

                if tid in id_terpakai:
                    continue

                if data_lama["jenis"] != jenis:
                    continue

                jarak = math.dist(
                    titik,
                    data_lama["titik"]
                )

                if jarak < jarak_terdekat:

                    jarak_terdekat = jarak
                    kandidat = tid

            if kandidat is None:

                kandidat = self.id_berikutnya
                self.id_berikutnya += 1

                sebelumnya = titik

                self.kendaraan[kandidat] = {
                    "jenis": jenis,
                    "titik": titik,
                    "sebelumnya": sebelumnya,
                    "kotak": kotak,
                    "hilang": 0,
                    "pelanggaran_tengah": False,
                    "pelanggaran_merah": False
                }

            else:

                sebelumnya = self.kendaraan[kandidat]["titik"]

                self.kendaraan[kandidat].update({
                    "jenis": jenis,
                    "titik": titik,
                    "sebelumnya": sebelumnya,
                    "kotak": kotak,
                    "hilang": 0
                })

            id_terpakai.add(kandidat)

            hasil.append((
                kandidat,
                jenis,
                titik,
                kotak
            ))

        # Menghitung kendaraan yang sementara tidak terlihat
        for tid in list(self.kendaraan.keys()):

            if tid not in id_terpakai:

                self.kendaraan[tid]["hilang"] += 1

                if (
                    self.kendaraan[tid]["hilang"]
                    > self.hilang_maks
                ):

                    del self.kendaraan[tid]

        return hasil


# ============================================================
# MEMBUKA WEBCAM
# ============================================================

def buka_kamera():

    print("[INFO] Membuka webcam USB...")

    kamera = cv2.VideoCapture(
        INDEX_KAMERA,
        cv2.CAP_DSHOW
    )

    if not kamera.isOpened():

        kamera.release()

        print("[ERROR] Webcam gagal dibuka.")

        return None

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

    return kamera


# ============================================================
# MENENTUKAN JALUR
# ============================================================

def tentukan_jalur(titik):

    x, y = titik

    if x < GARIS_TENGAH_X:
        return "A"

    return "B"


# ============================================================
# DETEKSI PERINGATAN GARIS TENGAH
# ============================================================

def cek_garis_tengah(tracker, tid):

    data = tracker.kendaraan[tid]

    x_lama, y_lama = data["sebelumnya"]
    x_baru, y_baru = data["titik"]

    melintasi = (
        (x_lama < GARIS_TENGAH_X <= x_baru)
        or
        (x_lama > GARIS_TENGAH_X >= x_baru)
    )

    if melintasi and not data["pelanggaran_tengah"]:

        data["pelanggaran_tengah"] = True

        return True

    return False


# ============================================================
# DETEKSI PERINGATAN SIMULASI LAMPU MERAH
# ============================================================

def cek_lampu_merah(tracker, tid, jalur):

    data = tracker.kendaraan[tid]

    if not lampu_merah[jalur]:
        return False

    x_lama, y_lama = data["sebelumnya"]
    x_baru, y_baru = data["titik"]

    if jalur == "A":
        garis = GARIS_BERHENTI_A
    else:
        garis = GARIS_BERHENTI_B

    melintasi_garis = (
        y_lama < garis <= y_baru
    )

    if (
        melintasi_garis
        and not data["pelanggaran_merah"]
    ):

        data["pelanggaran_merah"] = True

        return True

    return False


# ============================================================
# MENGGAMBAR AREA PEMANTAUAN
# ============================================================

def gambar_area(frame):

    # Garis pemisah jalur
    cv2.line(
        frame,
        (GARIS_TENGAH_X, 0),
        (GARIS_TENGAH_X, TINGGI),
        (255, 255, 0),
        2
    )

    # Garis berhenti jalur A
    cv2.line(
        frame,
        (0, GARIS_BERHENTI_A),
        (GARIS_TENGAH_X, GARIS_BERHENTI_A),
        (0, 165, 255),
        2
    )

    # Garis berhenti jalur B
    cv2.line(
        frame,
        (GARIS_TENGAH_X, GARIS_BERHENTI_B),
        (LEBAR, GARIS_BERHENTI_B),
        (0, 165, 255),
        2
    )

    cv2.putText(
        frame,
        "JALUR A",
        (20, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        WARNA_TEKS,
        2
    )

    cv2.putText(
        frame,
        "JALUR B",
        (LEBAR // 2 + 20, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        WARNA_TEKS,
        2
    )


# ============================================================
# PROGRAM UTAMA
# ============================================================

def main():

    print("=" * 55)
    print("SMARTCROSS - COMPUTER VISION")
    print("=" * 55)

    # Memuat model
    print("[INFO] Memuat YOLO11n...")

    try:

        model = YOLO(MODEL)

    except Exception as error:

        print("[ERROR] Model gagal dimuat:", error)

        return

    print("[OK] YOLO11n berhasil dimuat.")

    # Membuat tracker
    tracker = CentroidTracker(
        jarak_maks=80,
        hilang_maks=10
    )

    # Membuka webcam
    kamera = buka_kamera()

    if kamera is None:
        return

    cv2.namedWindow(
        NAMA_JENDELA,
        cv2.WINDOW_NORMAL
    )

    cv2.resizeWindow(
        NAMA_JENDELA,
        LEBAR,
        TINGGI
    )

    fps = 0
    waktu_sebelumnya = time.time()

    pesan = ""
    pesan_sampai = 0

    jumlah_objek = 0

    print("[INFO] SmartCross berjalan.")
    print("[INFO] Tekan Q untuk keluar.")
    print("[INFO] Tekan 1 untuk simulasi lampu merah A.")
    print("[INFO] Tekan 2 untuk simulasi lampu merah B.")

    try:

        while True:

            # ------------------------------------------------
            # MEMBACA WEBCAM
            # ------------------------------------------------

            berhasil, frame = kamera.read()

            if not berhasil or frame is None:

                print("[ERROR] Gagal membaca webcam.")

                break

            frame = cv2.resize(
                frame,
                (LEBAR, TINGGI)
            )

            frame = cv2.flip(frame, 1)

           

            # ------------------------------------------------
            # DETEKSI YOLO SEMUA OBJEK
            # ------------------------------------------------

            hasil = model.predict(
                frame,
                conf=0.25,
                imgsz=UKURAN_YOLO,
                verbose=False
            )[0]

            deteksi = []

            jumlah_objek = 0

            if hasil.boxes is not None:

                for box in hasil.boxes:

                    kelas_id = int(box.cls[0].item())

                    x1, y1, x2, y2 = (
                        box.xyxy[0]
                        .cpu()
                        .numpy()
                        .astype(int)
                    )

                    confidence = float(box.conf[0].item())

                    nama_objek = model.names[kelas_id]

                    # Gambar semua objek
                    cv2.rectangle(
                        frame,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 0),
                        2
                    )

                    cv2.putText(
                        frame,
                        f"{nama_objek} {confidence:.2f}",
                        (x1, max(y1 - 10, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 0),
                        2
                    )

                    # Hanya kendaraan masuk perhitungan SmartCross
                    if kelas_id not in KELAS_KENDARAAN:
                        continue

                    titik = (
                        (x1 + x2) // 2,
                        y2
                    )

                    jenis = KELAS_KENDARAAN[kelas_id]

                    kotak = (x1, y1, x2, y2)

                    deteksi.append((
                        jenis,
                        titik,
                        kotak
                    ))

                    jumlah_objek += 1

# ------------------------------------------------
# TRACKING TANPA BYTETRACK
# ------------------------------------------------

            kendaraan_aktif = tracker.update(deteksi)

            jumlah_A = 0
            jumlah_B = 0

            peringatan = []

            for tid, jenis, titik, kotak in kendaraan_aktif:

                jalur = tentukan_jalur(titik)

                if jalur == "A":
                    jumlah_A += 1
                else:
                    jumlah_B += 1

                # Pemeriksaan peringatan garis tengah
                if cek_garis_tengah(tracker, tid):

                    peringatan.append(
                        f"ID {tid}: Melintasi garis tengah"
                    )

                # Pemeriksaan simulasi lampu merah
                if cek_lampu_merah(
                    tracker,
                    tid,
                    jalur
                ):

                    peringatan.append(
                        f"ID {tid}: Melintasi garis saat merah {jalur}"
                    )

                # Menggambar kotak kendaraan
                x1, y1, x2, y2 = kotak

                warna = WARNA_KENDARAAN

                data = tracker.kendaraan[tid]

                if (
                    data["pelanggaran_tengah"]
                    or data["pelanggaran_merah"]
                ):

                    warna = WARNA_PERINGATAN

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
            # MENGGAMBAR AREA
            # ------------------------------------------------

            gambar_area(frame)

            # ------------------------------------------------
            # INFORMASI JALUR
            # ------------------------------------------------

            cv2.putText(
                frame,
                f"Kendaraan A: {jumlah_A}",
                (10, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                WARNA_TEKS,
                2
            )

            cv2.putText(
                frame,
                f"Kendaraan B: {jumlah_B}",
                (LEBAR // 2 + 10, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                WARNA_TEKS,
                2
            )

            # ------------------------------------------------
            # STATUS LAMPU SIMULASI
            # ------------------------------------------------

            status_A = (
                "MERAH"
                if lampu_merah["A"]
                else "TIDAK MERAH"
            )

            status_B = (
                "MERAH"
                if lampu_merah["B"]
                else "TIDAK MERAH"
            )

            cv2.putText(
                frame,
                f"Lampu A: {status_A}",
                (10, 100),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                WARNA_PERINGATAN
                if lampu_merah["A"]
                else WARNA_TEKS,
                2
            )

            cv2.putText(
                frame,
                f"Lampu B: {status_B}",
                (LEBAR // 2 + 10, 100),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                WARNA_PERINGATAN
                if lampu_merah["B"]
                else WARNA_TEKS,
                2
            )

            # ------------------------------------------------
            # FPS
            # ------------------------------------------------

            waktu_sekarang = time.time()

            selisih = waktu_sekarang - waktu_sebelumnya

            if selisih > 0:
                fps = 1 / selisih

            waktu_sebelumnya = waktu_sekarang

            cv2.putText(
                frame,
                f"FPS: {fps:.1f} | Objek: {jumlah_objek}",
                (10, TINGGI - 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                WARNA_TEKS,
                2
            )

            # ------------------------------------------------
            # PESAN PERINGATAN
            # ------------------------------------------------

            if peringatan:

                pesan = peringatan[0]
                pesan_sampai = waktu_sekarang + 2

                print("[PERINGATAN]", pesan)

            if waktu_sekarang < pesan_sampai:

                cv2.putText(
                    frame,
                    pesan,
                    (10, 150),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    WARNA_PERINGATAN,
                    2
                )

            # ------------------------------------------------
            # MENAMPILKAN WEBCAM
            # ------------------------------------------------

            cv2.imshow(
                NAMA_JENDELA,
                frame
            )

            tombol = cv2.waitKey(1) & 0xFF

            if tombol == ord("q"):

                break

            elif tombol == ord("1"):

                lampu_merah["A"] = not lampu_merah["A"]

                print(
                    "[SIMULASI] Lampu A:",
                    "MERAH" if lampu_merah["A"] else "TIDAK MERAH"
                )

            elif tombol == ord("2"):

                lampu_merah["B"] = not lampu_merah["B"]

                print(
                    "[SIMULASI] Lampu B:",
                    "MERAH" if lampu_merah["B"] else "TIDAK MERAH"
                )

    except KeyboardInterrupt:

        print("\n[INFO] Program dihentikan.")

    except Exception as error:

        print("[ERROR] Terjadi kesalahan:", error)

    finally:

        kamera.release()

        cv2.destroyAllWindows()

        print("[INFO] SmartCross Vision selesai.")


# ============================================================
# MENJALANKAN PROGRAM
# ============================================================

if __name__ == "__main__":
    main()

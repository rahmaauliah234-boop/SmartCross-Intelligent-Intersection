"""
SmartCross - Uji pengaturan kamera (untuk mencari tampilan yang benar).
Jalankan dari folder utama proyek (venv aktif):
    python vision/uji_kamera.py 1        <- angka 1 = nomor index kamera

Program mencoba beberapa cara membuka kamera, satu per satu.
Lihat jendelanya, lalu CATAT nomor percobaan yang gambarnya satu pemandangan utuh dan normal.
Tekan sembarang tombol = lanjut ke percobaan berikutnya, Q = berhenti.
"""
import sys

import cv2

index = int(sys.argv[1]) if len(sys.argv) > 1 else 1
MJPG = cv2.VideoWriter_fourcc(*"MJPG")

# (nama, backend, lebar, tinggi, pakai MJPG)
percobaan = [
    ("DSHOW, ukuran bawaan",       cv2.CAP_DSHOW, None, None, False),
    ("DSHOW, 640x480",             cv2.CAP_DSHOW, 640, 480, False),
    ("DSHOW, MJPG 640x480",        cv2.CAP_DSHOW, 640, 480, True),
    ("DSHOW, MJPG 1280x720",       cv2.CAP_DSHOW, 1280, 720, True),
    ("MSMF, ukuran bawaan",        cv2.CAP_MSMF,  None, None, False),
    ("MSMF, 640x480",              cv2.CAP_MSMF,  640, 480, False),
]

for no, (nama, backend, w, h, pakai_mjpg) in enumerate(percobaan, start=1):
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        print(f"Percobaan {no} ({nama}): kamera tidak bisa dibuka")
        cap.release()
        continue
    if pakai_mjpg:
        cap.set(cv2.CAP_PROP_FOURCC, MJPG)
    if w and h:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)

    berhenti = False
    ukuran = "?"
    for _ in range(90):                      # sekitar 3 detik, atau sampai ada tombol
        ok, frame = cap.read()
        if not ok:
            break
        ukuran = f"{frame.shape[1]}x{frame.shape[0]}"
        cv2.putText(frame, f"PERCOBAAN {no}: {nama}  [{ukuran}]", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(frame, "tombol = lanjut | Q = berhenti", (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.imshow("Uji kamera", frame)
        k = cv2.waitKey(33) & 0xFF
        if k == ord("q"):
            berhenti = True
            break
        if k != 255:
            break
    print(f"Percobaan {no} ({nama}): ukuran gambar {ukuran}")
    cap.release()
    cv2.destroyAllWindows()
    if berhenti:
        break

print("\nCatat nomor percobaan yang gambarnya normal, lalu kabari.")

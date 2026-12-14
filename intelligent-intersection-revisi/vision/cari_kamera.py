"""
SmartCross - Cari nomor (index) kamera yang benar.
Jalankan dari folder utama proyek (venv aktif):  python vision/cari_kamera.py

Setiap kamera yang terbaca akan ditampilkan satu per satu.
Lihat gambarnya: kalau itu webcam USB (Rexus), catat nomor index di judul jendela.
Tekan sembarang tombol untuk lanjut ke kamera berikutnya, Q untuk berhenti.
"""
import cv2

MAKS_INDEX = 5   # mengecek index 0 sampai 4

ketemu = []
for i in range(MAKS_INDEX):
    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print(f"Index {i}: tidak ada kamera")
        cap.release()
        continue

    ok, frame = cap.read()
    if not ok:
        print(f"Index {i}: kamera terbuka tapi tidak ada gambar")
        cap.release()
        continue

    tinggi, lebar = frame.shape[:2]
    print(f"Index {i}: kamera terbaca ({lebar}x{tinggi})")
    ketemu.append(i)

    berhenti = False
    # tampilkan sekitar 4 detik, atau sampai ada tombol ditekan
    for _ in range(120):
        ok, frame = cap.read()
        if not ok:
            break
        cv2.putText(frame, f"INDEX = {i}  (tekan tombol = lanjut, Q = berhenti)", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.imshow(f"Kamera index {i}", frame)
        k = cv2.waitKey(33) & 0xFF
        if k == ord("q"):
            berhenti = True
            break
        if k != 255:
            break
    cv2.destroyAllWindows()
    cap.release()
    if berhenti:
        break

print()
print("Kamera yang terbaca:", ketemu if ketemu else "tidak ada")
print("Isi INDEX_KAMERA di smartcross_vision.py dengan nomor webcam USB (Rexus).")
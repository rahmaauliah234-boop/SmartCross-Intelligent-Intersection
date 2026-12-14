
import cv2

for index in range(6):
    print(f"\nMencoba kamera index {index}...")

    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)

    if cap.isOpened():
        ok, frame = cap.read()

        if ok:
            print(f"[BERHASIL] Kamera index {index} ditemukan.")

            cv2.imshow(f"Kamera Index {index}", frame)
            cv2.waitKey(2000)
            cv2.destroyAllWindows()
        else:
            print(f"[GAGAL] Index {index} terbuka tetapi tidak menghasilkan gambar.")

    else:
        print(f"[GAGAL] Kamera index {index} tidak bisa dibuka.")

    cap.release()

cv2.destroyAllWindows()

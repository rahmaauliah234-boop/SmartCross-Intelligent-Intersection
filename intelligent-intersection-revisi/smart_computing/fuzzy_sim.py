
"""
SmartCross - Smart Computing Module
Simulasi Fuzzy Sugeno tanpa sensor HC-SR04.

Input:
1. Jumlah kendaraan dari kamera YOLO.
2. Jumlah kendaraan dari sensor IR.

Output:
Durasi lampu hijau (10-30 detik).
"""


# ============================================================
# FUNGSI KEANGGOTAAN
# ============================================================

def membership_jumlah_kendaraan(x):
    """
    Fungsi keanggotaan jumlah kendaraan.

    Kategori:
    - Sedikit
    - Sedang
    - Banyak
    """

    x = max(0.0, float(x))

    # Sedikit
    sedikit = (
        1.0 if x <= 3 else
        (6.0 - x) / 3.0 if x < 6 else
        0.0
    )

    # Sedang
    if x <= 3 or x >= 13:
        sedang = 0.0

    elif x <= 8:
        sedang = (x - 3.0) / 5.0

    else:
        sedang = (13.0 - x) / 5.0

    # Banyak
    banyak = (
        0.0 if x <= 10 else
        (x - 10.0) / 3.0 if x < 13 else
        1.0
    )

    return (
        sedikit,
        sedang,
        banyak
    )


# ============================================================
# FUZZY SUGENO DUA INPUT
# ============================================================

def compute_fuzzy_sugeno_python(
    jumlah_kendaraan_yolo,
    jumlah_kendaraan_ir
):
    """
    Perhitungan Fuzzy Sugeno dua input.

    Input:
    - jumlah_kendaraan_yolo
    - jumlah_kendaraan_ir

    Output:
    - Durasi lampu hijau dalam detik.
    """

    # --------------------------------------------------------
    # 1. VALIDASI INPUT
    # --------------------------------------------------------

    yolo = max(
        0.0,
        float(jumlah_kendaraan_yolo)
    )

    ir = max(
        0.0,
        float(jumlah_kendaraan_ir)
    )

    # --------------------------------------------------------
    # 2. FUZZIFIKASI INPUT YOLO
    # --------------------------------------------------------

    y_sedikit, y_sedang, y_banyak = (
        membership_jumlah_kendaraan(yolo)
    )

    # --------------------------------------------------------
    # 3. FUZZIFIKASI INPUT IR
    # --------------------------------------------------------

    ir_sedikit, ir_sedang, ir_banyak = (
        membership_jumlah_kendaraan(ir)
    )

    # --------------------------------------------------------
    # 4. BASIS ATURAN FUZZY SUGENO
    # --------------------------------------------------------

    # Baris menunjukkan kondisi YOLO.
    # Kolom menunjukkan kondisi IR.
    #
    # Output:
    # Sedikit-Sedikit = 10 detik
    # Sedikit-Sedang  = 15 detik
    # Sedikit-Banyak  = 20 detik
    # Sedang-Sedikit  = 15 detik
    # Sedang-Sedang   = 20 detik
    # Sedang-Banyak   = 25 detik
    # Banyak-Sedikit  = 20 detik
    # Banyak-Sedang   = 25 detik
    # Banyak-Banyak   = 30 detik

    aturan = [
        (y_sedikit, ir_sedikit, 10.0),
        (y_sedikit, ir_sedang, 15.0),
        (y_sedikit, ir_banyak, 20.0),

        (y_sedang, ir_sedikit, 15.0),
        (y_sedang, ir_sedang, 20.0),
        (y_sedang, ir_banyak, 25.0),

        (y_banyak, ir_sedikit, 20.0),
        (y_banyak, ir_sedang, 25.0),
        (y_banyak, ir_banyak, 30.0)
    ]

    # --------------------------------------------------------
    # 5. INFERENSI FUZZY
    # --------------------------------------------------------

    pembilang = 0.0
    penyebut = 0.0

    for nilai_yolo, nilai_ir, output in aturan:

        # Operator AND menggunakan MIN
        alpha = min(
            nilai_yolo,
            nilai_ir
        )

        pembilang += alpha * output
        penyebut += alpha

    # --------------------------------------------------------
    # 6. DEFUZZIFIKASI SUGENO
    # --------------------------------------------------------

    if penyebut == 0:
        durasi = 10.0

    else:
        durasi = pembilang / penyebut

    # --------------------------------------------------------
    # 7. PEMBATASAN DURASI
    # --------------------------------------------------------

    durasi = max(
        10.0,
        min(30.0, durasi)
    )

    return round(durasi, 2)


# ============================================================
# PENGUJIAN PROGRAM
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print("SMARTCROSS - FUZZY SUGENO TANPA HC-SR04")
    print("=" * 60)

    test_cases = [
        (2, 2, "Kendaraan sedikit"),
        (7, 6, "Kendaraan sedang"),
        (15, 14, "Kendaraan banyak"),
        (3, 12, "Perbedaan pembacaan YOLO dan IR"),
        (0, 0, "Tidak ada kendaraan"),
        (10, 10, "Kepadatan tinggi")
    ]

    for yolo, ir, label in test_cases:

        hasil = compute_fuzzy_sugeno_python(
            yolo,
            ir
        )

        print(f"\n[{label}]")

        print(
            f"Jumlah kendaraan YOLO : {yolo}"
        )

        print(
            f"Jumlah kendaraan IR   : {ir}"
        )

        print(
            f"Durasi lampu hijau    : {hasil} detik"
        )

    print("\n" + "=" * 60)
    print("PENGUJIAN SELESAI")
    print("=" * 60)

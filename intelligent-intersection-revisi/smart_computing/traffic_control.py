import time


# Fase yang dapat digunakan oleh ESP32
VALID_PHASES = {
    "MERAH_KEDUA",
    "HIJAU_A",
    "KUNING_A",
    "HIJAU_B",
    "KUNING_B",
}


def parse_readings(data):
    """
    Membaca format JSON yang dikirim oleh firmware ESP32.
    """

    if not isinstance(data, dict):
        raise ValueError("Data harus berbentuk JSON object.")

    lane_a = data.get("lane_a")
    lane_b = data.get("lane_b")

    if not isinstance(lane_a, dict):
        raise ValueError("Data lane_a tidak ditemukan.")

    if not isinstance(lane_b, dict):
        raise ValueError("Data lane_b tidak ditemukan.")

    def baca_count(lane, nama):
        nilai = lane.get("count")

        if isinstance(nilai, bool):
            raise ValueError(f"Count {nama} tidak valid.")

        if not isinstance(nilai, (int, float)):
            raise ValueError(f"Count {nama} harus berupa angka.")

        if nilai < 0 or not float(nilai).is_integer():
            raise ValueError(f"Count {nama} harus bilangan bulat nonnegatif.")

        return int(nilai)

    count_a = baca_count(lane_a, "A")
    count_b = baca_count(lane_b, "B")

    return [
        {"vehicle_count": count_a},
        {"vehicle_count": count_b},
    ]


class TrafficController:

    def __init__(self):
        self.phase = "MERAH_KEDUA"
        self.duration = 2.0

        self._step = 0
        self._phase_started = None
        self._last_seen = None
        self._resync_active = False

        self.online_timeout = 3.5
        self.all_red_duration = 2.0
        self.yellow_duration = 3.0

        self.min_green_duration = 5.0
        self.max_green_duration = 60.0

    def online(self, now=None):
        if self._last_seen is None:
            return False

        if now is None:
            now = time.monotonic()

        return (
            now - self._last_seen
            <= self.online_timeout
        )

    def remaining(self, now=None):
        if now is None:
            now = time.monotonic()

        if self._phase_started is None:
            return self.duration

        elapsed = now - self._phase_started

        return max(0.0, self.duration - elapsed)

    def _green_duration(self, value):
        try:
            value = float(value)
        except (TypeError, ValueError):
            value = 10.0

        if not 0 < value < float("inf"):
            value = 10.0

        return max(
            self.min_green_duration,
            min(self.max_green_duration, value)
        )

    def _enter_step(self, step, now, durasi_a, durasi_b):
        self._step = step

        phases = [
            "MERAH_KEDUA",
            "HIJAU_A",
            "KUNING_A",
            "MERAH_KEDUA",
            "HIJAU_B",
            "KUNING_B",
        ]

        durations = [
            self.all_red_duration,
            self._green_duration(durasi_a),
            self.yellow_duration,
            self.all_red_duration,
            self._green_duration(durasi_b),
            self.yellow_duration,
        ]

        self.phase = phases[step]
        self.duration = durations[step]
        self._phase_started = now

    def update(
        self,
        now,
        durasi_a,
        durasi_b,
        resync=False
    ):
        """
        Memperbarui fase lampu berdasarkan waktu dan
        durasi hasil perhitungan Fuzzy Sugeno.
        """

        self._last_seen = now

        if self._phase_started is None:
            self._enter_step(
                0, now, durasi_a, durasi_b
            )

        # Sinkronisasi aman: kedua ruas merah.
        if resync:
            if not self._resync_active:
                self._enter_step(
                    0, now, durasi_a, durasi_b
                )

            self._resync_active = True

            return self.phase

        # Setelah ESP32 menerima perintah merah,
        # mulai kembali dari fase merah kedua.
        if self._resync_active:
            self._resync_active = False

            self._enter_step(
                0, now, durasi_a, durasi_b
            )

            return self.phase

        # Perpindahan fase otomatis.
        while now - self._phase_started >= self.duration:

            next_step = (self._step + 1) % 6

            self._enter_step(
                next_step,
                self._phase_started + self.duration,
                durasi_a,
                durasi_b
            )

        return self.phase
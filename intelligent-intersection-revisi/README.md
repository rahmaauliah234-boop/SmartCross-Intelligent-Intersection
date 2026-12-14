\# SMARTCROSS – Intelligent Intersection Management



\## 1. Deskripsi Sistem



SmartCross merupakan sistem manajemen persimpangan cerdas yang dikembangkan sebagai proyek pembelajaran dan demonstrasi terisolasi.



Sistem mengintegrasikan Internet of Things (IoT), Smart Computing, dan Software Engineering untuk memantau kondisi kendaraan serta membantu menentukan pengaturan fase lampu lalu lintas berdasarkan data yang diterima.



\*\*Catatan:\*\* Sistem ini ditujukan untuk maket, laboratorium, dan simulasi terisolasi. Sistem bukan perangkat kendali lalu lintas untuk jalan umum.



\## 2. Fitur Sistem



\- Dashboard untuk memantau kondisi persimpangan.

\- Integrasi data sensor dari ESP32.

\- Integrasi pengamatan kendaraan menggunakan kamera dan computer vision.

\- Pengolahan data menggunakan metode Fuzzy Sugeno.

\- Pengaturan fase lalu lintas berdasarkan data yang diterima.

\- Halaman login dan dashboard berdasarkan peran pengguna.

\- Pemantauan informasi dan riwayat sistem sesuai fitur yang tersedia pada aplikasi.



\## 3. Teknologi yang Digunakan



\- Python

\- Flask

\- Docker

\- Docker Compose

\- Gunicorn untuk server aplikasi Production

\- ESP32 untuk pengiriman data sensor

\- OpenCV dan YOLO untuk pengolahan visual pada perangkat terpisah



\## 4. Struktur Direktori



```text

intelligent-intersection-revisi/

├── main.py

├── Dockerfile

├── docker-compose.yml

├── docker-compose.dev.yml

├── .dockerignore

├── .env.example

├── .gitignore

├── requirements.txt

├── smart\_computing/

│   ├── fuzzy\_sim.py

│   └── traffic\_control.py

└── templates/

&#x20;   ├── index.html

&#x20;   ├── login.html

&#x20;   └── pengamat.html

```



\## 5. Persiapan Environment



Pastikan perangkat sudah memiliki:



\- Python 3.12 atau versi yang sesuai.

\- Docker Desktop atau Docker Engine.

\- Docker Compose.

\- Git.



\### Konfigurasi Environment Variables



Salin file contoh konfigurasi:



Windows PowerShell:



```powershell

Copy-Item .env.example .env

```



Linux:



```bash

cp .env.example .env

```



Buka file `.env` dan ganti seluruh nilai contoh dengan nilai rahasia yang kuat.



Variabel yang digunakan:



| Variabel | Fungsi |

|---|---|

| SMARTCROSS\_SECRET\_KEY | Kunci rahasia sesi Flask |

| SMARTCROSS\_HTTPS\_ONLY | Pengaturan cookie HTTPS |

| SMARTCROSS\_ADMIN\_PASSWORD | Password akun administrator |

| SMARTCROSS\_PENGAMAT\_PASSWORD | Password akun pengamat |

| SMARTCROSS\_API\_TOKEN | Token autentikasi komunikasi API |



\*\*Penting:\*\*

\- Jangan mengunggah file `.env` ke GitHub.

\- Jangan membagikan password, secret key, atau API token.

\- Gunakan nilai rahasia yang berbeda untuk setiap lingkungan.

\- Token pada perangkat pengirim data harus sesuai dengan token server.



\## 6. Menjalankan Docker Development



Masuk ke direktori proyek:



```powershell

cd D:\\SmartCross2\\intelligent-intersection-revisi

```



Periksa konfigurasi:



```powershell

docker compose -f docker-compose.dev.yml config --quiet

```



Build image:



```powershell

docker compose -f docker-compose.dev.yml build

```



Jalankan container:



```powershell

docker compose -f docker-compose.dev.yml up -d

```



Periksa status:



```powershell

docker compose -f docker-compose.dev.yml ps

```



Lihat log:



```powershell

docker compose -f docker-compose.dev.yml logs --tail=50

```



Akses aplikasi melalui:



\- Login: http://localhost:5000/login

\- Dashboard: http://localhost:5000

\- Dashboard Pengamat: http://localhost:5000/pengamat



Menghentikan container:



```powershell

docker compose -f docker-compose.dev.yml down

```



\## 7. Menjalankan Docker Production



Pastikan file `.env` telah dikonfigurasi dengan nilai rahasia yang kuat.



Periksa konfigurasi tanpa menampilkan nilai rahasia:



```powershell

docker compose config --quiet

```



Build image:



```powershell

docker compose build

```



Jalankan container:



```powershell

docker compose up -d

```



Periksa container:



```powershell

docker compose ps

```



Periksa log:



```powershell

docker compose logs --tail=50

```



Menghentikan container:



```powershell

docker compose down

```



\*\*Catatan Production:\*\* Konfigurasi Compose saja belum berarti aplikasi siap dibuka ke internet. Sebelum deployment publik, VPS harus dikonfigurasi dengan HTTPS/TLS melalui reverse proxy, firewall, pengamanan akses, serta pengaturan domain dan jaringan bersama teknisi VPS.



\## 8. Pemeriksaan Docker



Perintah untuk memeriksa instalasi Docker:



```powershell

docker --version

docker compose version

docker info

```



Melihat image:



```powershell

docker images

```



Melihat container aktif:



```powershell

docker ps

```



Melihat seluruh container:



```powershell

docker ps -a

```



\## 9. Keamanan Repository



File berikut tidak boleh dimasukkan ke repository:



\- `.env`

\- Folder `venv/` dan `.venv/`

\- File model berukuran besar yang tidak diperlukan.

\- File log dan hasil sementara.

\- File cadangan pribadi yang tidak diperlukan untuk deployment.



File `.env.example` digunakan sebagai contoh konfigurasi tanpa menyimpan nilai rahasia yang sebenarnya.



\## 10. Deployment VPS



Deployment ke VPS mengikuti ketentuan SOP Kebijakan Deployment dan Alokasi Resource VPS Program Studi Ilmu Komputer ITH.



Tahapan deployment meliputi:



1\. Menyimpan source code pada repository resmi.

2\. Memberikan akses repository kepada teknisi VPS yang berwenang.

3\. Memastikan Dockerfile dan Docker Compose tersedia.

4\. Mengajukan permohonan deployment melalui formulir yang ditentukan.

5\. Menggunakan subdomain yang berakhiran `ilkomith.cloud`.

6\. Melakukan pengujian dan pemeliharaan sistem sesuai ketentuan.



\## 11. Pengembang



\*\*Proyek:\*\* SmartCross – Intelligent Intersection Management



\*\*Bidang:\*\* IoT, Smart Computing, dan Software Engineering



\*\*Institusi:\*\* Program Studi Ilmu Komputer ITH


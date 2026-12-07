# AI Traffic Counter (Desktop Windows)

Aplikasi desktop untuk menghitung jumlah kendaraan yang lewat dari rekaman video CCTV menggunakan AI (YOLOv8 + ByteTrack), terinspirasi dari *AI Traffic Count*.

## Fitur Utama
- **Upload Video CCTV** (`.mp4`, `.avi`, `.mov`, `.mkv`).
- **Gambar Kotak Zona & Arah Kendaraan**: Klik & geser langsung pada gambar CCTV untuk membuat satu atau beberapa zona penghitungan, lalu tentukan arahnya (`Semua Arah`, `Ke Atas`, `Ke Bawah`, `Ke Kanan`, `Ke Kiri`).
- **8 Kategori Penghitungan**: `Mobil`, `Pickup`, `Bus`, `Truk`, `Motor`, `Sepeda`, `Pejalan Kaki`, dan `Lain-lainnya`.
  > *Catatan model AI:* Model bawaan `yolov8n.pt` (COCO) mengenali `car`, `bus`, `truck`, `motorcycle`, `bicycle`, `person`. Untuk `Pickup`, tersedia opsi heuristik atau Anda dapat memuat model YOLO `.pt` kustom yang dilatih khusus dengan kelas `pickup`.
- **Ekspor Laporan**: Simpan ringkasan dan log kendaraan ke format **Excel (`.xlsx`)** atau **CSV**.

---

## Cara Membuat Installer `.exe` Otomatis via GitHub Actions

Anda tidak perlu menginstal Python atau compiler apa pun di komputer Anda:

1. **Buat Repository Baru di GitHub** (misalnya bernama `ai-traffic-counter`).
2. **Ekstrak file `.zip` ini**, lalu unggah seluruh isinya (termasuk folder `.github/workflows/build-windows.yml`) ke repository GitHub tersebut.
3. Buka tab **Actions** di repository GitHub Anda.
4. Workflow **"Build Windows Installer (.exe)"** akan berjalan otomatis (atau klik **Run workflow**). Tunggu sekitar 5-8 menit hingga statusnya hijau.
5. Klik hasil workflow yang sudah selesai, lalu di bagian **Artifacts** klik **`AITrafficCounter_Windows_Installer`** untuk mengunduh **`AITrafficCounter_Setup.exe`**.
6. Ekstrak file unduhan dari GitHub, lalu klik dua kali **`AITrafficCounter_Setup.exe`** untuk menginstal aplikasi langsung di Windows Anda.

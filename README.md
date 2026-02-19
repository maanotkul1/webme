# Lyric Animation Code Generator

Web app untuk menghasilkan kode Python animasi lirik lagu dengan timing otomatis dari file audio. Menggunakan **Flask** sebagai backend dan **faster-whisper** untuk transkripsi dengan timestamp per kata.

## Fitur

- Upload file audio (MP3, WAV, M4A, OGG, FLAC)
- Input lirik lagu per baris
- Transkripsi otomatis dengan faster-whisper
- Mapping timestamp kata pertama tiap baris
- Generate kode Python siap pakai (threading + animasi karakter)
- Validasi: lirik kosong, file tidak diupload, transkripsi gagal

## Struktur Project

```
Maa/
├── app.py              # Backend Flask
├── requirements.txt
├── README.md
├── templates/
│   └── index.html
├── static/
│   └── style.css
└── uploads/            # Folder sementara untuk upload (otomatis dibuat)
```

## Instalasi & Menjalankan

### 1. Buat Virtual Environment (disarankan)

```bash
cd Maa
python -m venv venv
```

**Windows (PowerShell):**
```powershell
.\venv\Scripts\Activate.ps1
```

**Windows (CMD):**
```cmd
venv\Scripts\activate.bat
```

**Linux/macOS:**
```bash
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

> **Catatan:** faster-whisper pertama kali akan mengunduh model Whisper `base` (~140MB). Pastikan koneksi internet aktif.

### 3. Jalankan Aplikasi

```bash
python app.py
```

Server berjalan di: **http://127.0.0.1:5000**

### 4. Cara Pakai

1. Buka http://127.0.0.1:5000 di browser
2. Upload file MP3 (atau format lain yang didukung)
3. Paste lirik lagu di textarea (satu baris per line)
4. Klik **Generate Kode Python**
5. Salin kode yang dihasilkan ke file `output.py`, lalu jalankan:

```bash
python output.py
```

## Output Kode Python

Kode yang dihasilkan memuat:

- `animate_text(text, speed)` – animasi karakter per karakter
- `sing_lyric(lyric, delay, speed)` – tunggu delay lalu animasi lirik
- `sing_song()` – menjalankan semua baris dengan threading dan timing dari audio

## Persyaratan

- Python 3.8+
- Koneksi internet (untuk unduh model Whisper pertama kali)
- RAM minimal 2GB (model base)

## Troubleshooting

- **Transkripsi gagal:** Pastikan file audio berisi suara yang jelas dan format didukung
- **Lirik tidak match:** Urutan baris lirik harus sesuai urutan di lagu
- **Model lama:** faster-whisper akan cache model di `~/.cache/huggingface/`

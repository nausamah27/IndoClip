# IndoClip Auto Git Push Rules

1. **Auto-Push On Changes:**
   - Setiap kali asisten Antigravity membuat atau memperbarui file kode/konfigurasi di proyek IndoClip yang siap dijalankan, asisten WAJIB melakukan `git add`, `git commit`, dan `git push origin main` secara otomatis tanpa menunggu instruksi manual dari user.
   - Pesan commit harus jelas dan deskriptif sesuai perubahan yang dilakukan.

2. **Scheduled Sync (Tiap 6 Jam):**
   - Terdapat script otomatisasi di `scripts/auto_push.py` dan `scripts/auto_push.bat` yang otomatis mendeteksi perubahan dan melakukan push berkala ke GitHub repository `origin main`.

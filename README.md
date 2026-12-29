# Cat-Cats Desktop Pet (Windows)

Aplikasi *desktop pet* ringan untuk Windows berbasis **Python + PyQt6** dengan fitur **Interactive Typing Cat**. Seekor kucing pixel-art transparan (*always-on-top* & *click-through*) akan menemanimu mengetik di pojok kanan bawah, mengejar kursor saat mouse bergerak, dan berbuat nakal menampar huruf hingga jatuh saat kamu diam!

## Fitur
- **Transparent & Click-Through**: Menggunakan `WA_TranslucentBackground` + `WS_EX_TRANSPARENT` agar klik mouse dan ketikan tetap tembus ke aplikasi di belakangnya.
- **Interactive Typing Cat State Machine**:
  - **`TYPING`**: Saat kamu mengetik (deteksi keyboard global), kucing berlari ke pojok kanan bawah dan ikut mengetik di keyboard mini (`typing_0`, `typing_1`).
  - **`CHASE_CURSOR`**: Saat mouse bergerak > 50 px, kucing langsung mengejar kursor dengan *proportional easing* dan *horizontal flip* (termasuk `walk`, `run`, `jump`).
  - **`IDLE` & `KNOCK_LETTER`**: Setelah ~5 detik tanpa ketikan maupun gerakan mouse, kucing menghampiri posisi *caret* teks, mengangkat cakar (`paw_swipe`), dan menampar huruf hingga jatuh berputar terkena gravitasi!
  - **`VIBE` (Dengerin Musik)**: Mendeteksi audio sistem Windows (`IAudioMeterInformation`), kucing otomatis memakai headphone mini dan bergoyang mengikuti musik.
  - **`LASER_ZOOMIES` (`Ctrl + Alt + L`)**: Ubah ujung kursor jadi titik laser merah—kucing langsung lari kencang bolak-balik (*zoomies*) mengejarnya.
  - **Duduk di Atas Jendela Aktif**: Saat *idle*, kucing bisa berjalan dan duduk/tidur tepat di pinggir atas jendela yang sedang kamu buka.
  - **Kostum & Mood Otomatis**: Pagi hari (05.00–10.59) memakai syal hangat; malam hari (≥ 21.00) otomatis menguap lalu lebih cepat tertidur.
  - **Ucapan & Pengingat Waktu**: *Speech bubble* piksel muncul di jam makan siang, jam pulang kerja, dan pengingat minum air (dengan gelas air).
  - **Nangkap Nyamuk Digital**: Sesekali nyamuk piksel terbang melintasi layar, dan kucing akan berlari mengejar lalu melompat menangkapnya.
  - **Reaksi Copy-Paste (`Ctrl+C` / `Ctrl+V`)**: Saat `Ctrl+C`, kucing memasukkan item ke tas kecilnya; saat `Ctrl+V`, kucing melemparnya keluar ke layar.
  - **Main Bola Benang saat Scroll**: Ketika kamu menggulir (*scroll*) mouse, kucing langsung bermain bola benang (`yarn_0..2.png`).
  - **Ngejar Tikus**: Sesekali tikus kecil berlari di bagian bawah layar—kucing akan mengejar dan menangkapnya!
  - **`BREAK` (Fokus / Pomodoro)**: Saat timer fokus selesai, kucing membawakan cangkir kopi hangat dan memunculkan notifikasi istirahat.
  - **`SLEEP`**: Setelah selesai nakal dan tetap diam, kucing otomatis tidur (`ZZZ`).
  - **Kembali Mengetik Seketika**: Begitu tombol keyboard ditekan di state mana pun, kucing langsung berlari kembali ke pojok kanan bawah untuk mengetik.
- **Mode Debug / Hitbox**: Toggle di *system tray* untuk menampilkan kotak *hitbox* kucing, garis vektor jarak (`dx`, `dy`), nama state aktif, dan FPS secara *real-time* (cocok untuk rekaman demo/showcase).
- **Auto-Hide saat Fullscreen**: Kucing otomatis sembunyi ketika ada aplikasi fullscreen (nonton film, main game, presentasi) dan muncul kembali saat keluar dari mode fullscreen.
- **Ganti Karakter Dinamis dari Folder**: Cukup taruh folder baru berisi sprite PNG di dalam `assets/` (misal `assets/calico_cat/`), langsung muncul di menu **Ganti Karakter** pada *system tray* tanpa mengubah kode dan tanpa restart.
- **System Tray Icon**: Klik kanan ikon kucing di system tray untuk:
  - Jeda / Lanjutkan
  - Auto-Hide saat Fullscreen (on/off)
  - Mode VIBE (Dengerin Musik) (on/off)
  - Fokus / Pomodoro (25 menit, 50 menit, demo 10 detik, atau hentikan)
  - Tidur Sekarang (`ZZZ`)
  - Ganti Karakter (otomatis mendeteksi semua folder di `assets/`)
  - Atur Ukuran (`64px`, `96px`, `128px`)
  - Keluar

## Struktur Kode
- `state_machine.py`: Logika *state machine* (`TYPING`, `IDLE`, `CHASE_CURSOR`, `KNOCK_LETTER`, `SLEEP`) dan fisika huruf jatuh (`FallingLetter`), terpisah dari rendering.
- `pet.py`: Overlay PyQt6, deteksi keyboard global (`GetAsyncKeyState`), pelacakan *caret* (`GetGUIThreadInfo`), efek huruf jatuh, dan *system tray*.
- `generate_sprites.py`: Generator sprite *pixel-art* (`assets/`).

## Cara Menjalankan
```powershell
pip install PyQt6
python pet.py
```

Jika ingin membuat ulang sprite pixel-art (membutuhkan `Pillow`):
```powershell
pip install -r requirements.txt
python generate_sprites.py
```

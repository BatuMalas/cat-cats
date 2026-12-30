# 🐾 Cat-Cats — Kucing Piksel Penjaga Layar Windows

> *"Kenapa kerja sendirian kalau bisa diawasi seekor kucing piksel yang sesekali menampar hurufmu sampai jatuh?"*

<p align="center">
  <img src="docs/demo.gif?v=2" alt="Cat-Cats Demo" width="600" />
</p>

**Cat-Cats** adalah aplikasi *desktop pet* ringan untuk Windows berbasis **Python + PyQt6**. Kucing ini hidup di atas layarmu (*always-on-top*, transparan, dan 100% *click-through*—jadi klik mouse & ketikanmu tetap tembus ke aplikasi di belakangnya).

---

## ✨ Tingkah Laku Si Kucing

| Mode | Apa yang Dilakukan Kucing? |
| :--- | :--- |
| ⌨️ **Ikut Mengetik (`TYPING`)** | Begitu kamu mengetik, dia langsung lari ke pojok kanan bawah dan ikut mengetik di keyboard mininya. |
| 🖱️ **Kejar Kursor (`CHASE_CURSOR`)** | Geser mouse agak jauh? Dia bakal ngejar dengan *proportional easing* (makin jauh makin ngebut, bahkan melompat!). |
| 🐾 **Iseng Nampar Huruf (`KNOCK_LETTER`)** | Diam ~5 detik tanpa mengetik? Dia jalan ke posisi *caret* teks, angkat cakar, lalu **menampar satu huruf hingga jatuh berputar** terkena gravitasi! |
| 🧶 **Main Bola Benang (`YARN_PLAY`)** | Lagi *scroll* mouse baca artikel atau *feed*? Dia langsung asyik main bola benang. |
| 🔴 **Mainan Laser (`Ctrl + Alt + L`)** | Ubah ujung kursor jadi titik laser merah—kucing langsung **zoomies** lari bolak-balik! |
| 🦟 **Pemburu Nyamuk (`CATCH_BUG`)** | Ada nyamuk piksel lewat? Dia berhenti menatap, mengendap pelan, lalu menerjang: *"Got it :3"* |
| 🐭 **Ngejar Tikus (`CHASE_MOUSE`)** | Tikus abu-abu sesekali lari di bawah layar—dia kejar dulu sampai dapat, lalu balik ngikutin mouse. |
| 😈 **Keisengan Kucing Klasik** | Diam ~12 detik? Dia bisa menggeser kursor pakai cakar, **mendorong cangkir/bola/tanaman sampai jatuh**, atau duduk melingkar di atas kursor sampai kamu geser mouse! |
| 📋 **Reaksi Copy-Paste (`Ctrl+C` / `Ctrl+V`)** | `Ctrl+C`: memasukkan item ke tas kecilnya. `Ctrl+V`: mengeluarkan & melemparnya ke layar! |
| 🎧 **Dengerin Musik (`VIBE`)** | Lagi muter Spotify/YouTube/FL Studio? Dia otomatis pakai headphone mini dan goyang kepala mengikuti audio sistem. |
| 🍅 **Fokus / Pomodoro (`BREAK`)** | Nyalakan timer 25/50 menit dari tray. Selama fokus dia anteng belajar; pas istirahat dia melompat bawa **cangkir kopi hangat**! |
| 🧣 **Kostum & Mood Otomatis** | Pagi hari (`05.00–10.59`) pakai **syal hangat**; malam hari (`≥ 21.00`) menguap lebar lalu cepat tertidur (`ZZZ`). |
| 🪟 **Nongkrong di Atas Jendela** | Saat santai, dia suka duduk atau tidur tepat di pinggir atas jendela yang sedang kamu buka. |
| 💬 **Pengingat & Meow Berkala** | Sesekali bilang *"Meow~"*, mengingatkan makan siang, pulang kerja, atau bawa gelas air buat ngingetin minum. |
| 🎬 **Auto-Hide Fullscreen** | Nonton film, main game, atau presentasi? Dia otomatis ngumpet biar nggak ganggu pandangan. |
| 🎯 **Mode Debug / Hitbox** | Tampilkan kotak *hitbox*, garis jarak `dx/dy`, nama state, dan FPS *real-time* (cakep buat rekaman *showcase*!). |

---

## 🖱️ Kontrol System Tray
Klik kanan ikon kucing di pojok kanan bawah taskbar Windows (**System Tray**):

<img src="docs/tray_menu.png" alt="Menu System Tray Cat-Cats" width="210" align="right" />

- **Jeda / Lanjutkan**
- **Mainan & Aksi ▸** (Mainan Laser `Ctrl+Alt+L`, Munculkan Nyamuk, Munculkan Tikus, Tes Pengingat Minum, Tidur Sekarang)
- **Fokus / Pomodoro ▸** (25 Menit, 50 Menit, Demo Cepat 10 Detik, Hentikan)
- **Pengaturan Fitur ▸** (nyalakan/matikan fitur apa pun sesuai selera)
- **Ganti Karakter ▸** (`Kucing Hitam`, `Kucing Oren`, `Kucing Putih`, atau folder kustommu sendiri!)
- **Ukuran ▸** (`64px`, `96px`, `128px`)

---

## 🚀 Cara Menjalankan

### Dari Source Code (Python)
```powershell
pip install PyQt6
python pet.py
```
*(Ingin jalan tanpa jendela terminal? Pakai `pythonw pet.py`)*

### Build Menjadi `.exe` Mandiri
```powershell
pip install pyinstaller
.\build_exe.ps1
```
File `dist\CatCats.exe` siap dibagikan dan dijalankan dengan klik 2× tanpa Python.
> **Catatan Windows SmartScreen:** Jika muncul peringatan *"Windows protected your PC"* saat pertama kali membuka `.exe`, klik **More info** → **Run anyway**.

---

## 🎨 Menambah Karakter Sendiri (Tanpa Ubah Kode!)
Cukup taruh folder baru berisi gambar PNG transparan (menghadap ke kanan) di dalam folder `assets/`, misalnya `assets/kucing_belang/` (`idle_0.png`, `walk_0.png`, dst.). Folder baru akan **langsung muncul** di menu **Ganti Karakter** pada *system tray*!

Untuk membuat ulang semua sprite *pixel-art* bawaan (membutuhkan `Pillow`):
```powershell
pip install -r requirements.txt
python generate_sprites.py
```

---

## 🧪 Jalankan Unit Test
```powershell
python -m unittest test_pet.py -v
```

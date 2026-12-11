import csv
import datetime
import math
import os
import random
import tkinter as tk
from tkinter import messagebox, ttk
from PIL import Image, ImageColor, ImageDraw, ImageTk

JUDUL = "MATH DUNGEON: 10 ARCANE TRIALS"
WARNA_LATAR = "#080a0f"
WARNA_PANEL = "#111622"
WARNA_PANEL_DALAM = "#182030"
WARNA_BORDER = "#2b364d"
WARNA_EMAS = "#f1c40f"
WARNA_CYAN = "#00e5ff"
WARNA_UNGU = "#a855f7"
WARNA_HIJAU = "#10b981"
WARNA_MERAH = "#ef4444"
WARNA_TEKS = "#edf2f7"
WARNA_REDUP = "#98a2b3"
LEVEL_GRID = [15, 15, 15, 15, 17, 17, 17, 19, 19, 19]
SIMBOL_ITEM = {
    "H": ("POTION", WARNA_HIJAU), "T": ("HINT", WARNA_CYAN),
    "S": ("SHIELD", WARNA_UNGU), "F": ("FREEZE", WARNA_CYAN),}

ARAH_ORTOGONAL = ((0, -1), (1, 0), (0, 1), (-1, 0))
HEADER_SOAL = ("tingkat", "pertanyaan", "opsi_a", "opsi_b", "opsi_c", "opsi_d", "kunci", "pembahasan")

class DataManager: #Mengelola bank soal dan penyimpanan progres tanpa memakai database

    def __init__(self, folder_proyek): #Menyiapkan lokasi CSV, memvalidasi berkas soal, dan pelacak soal sesi
        self.folder = folder_proyek
        self.file_soal = os.path.join(folder_proyek, "bank_soal.csv")
        self.file_progres = os.path.join(folder_proyek, "progress.csv")
        self.file_papan = os.path.join(folder_proyek, "leaderboard.csv")
        self.file_riwayat_soal = os.path.join(folder_proyek, "riwayat_soal.csv")
        self.soal = []
        self.soal_terpakai = set()
        self.soal_sudah_dijawab = set()
        self.nama_pemain = "Penjelajah"
        self._muat_bank_soal()
        self._siapkan_csv(self.file_progres, ["nama", "level_terbuka", "skor", "selesai"])
        self._siapkan_csv(self.file_papan, ["nama", "level", "skor", "waktu"])
        self._siapkan_csv(self.file_riwayat_soal, ["nama", "pertanyaan"])

    def _siapkan_csv(self, lokasi, kolom): #Membuat CSV dengan header yang konsisten apabila berkas belum tersedia
        if not os.path.exists(lokasi):
            with open(lokasi, "w", newline="", encoding="utf-8") as file_csv:
                csv.writer(file_csv).writerow(kolom)

    def _muat_bank_soal(self): #Membaca bank eksternal dan menolak data dengan kolom atau jawaban tidak sah
        if not os.path.isfile(self.file_soal):
            raise FileNotFoundError(
                "bank_soal.csv tidak ditemukan. Letakkan berkas itu di folder main.py.")
        with open(self.file_soal, "r", newline="", encoding="utf-8-sig") as file_csv:
            pembaca = csv.DictReader(file_csv)
            if pembaca.fieldnames is None or not set(HEADER_SOAL).issubset(
                set(pembaca.fieldnames)):
                raise ValueError("Header bank_soal.csv tidak sesuai format permainan.")
            for nomor, baris in enumerate(pembaca):
                tingkat = (baris.get("tingkat") or "").strip()
                kunci = (baris.get("kunci") or "").strip().upper()
                if tingkat not in ("Mudah", "Sedang", "Sulit"):
                    raise ValueError("Tingkat soal pada baris %d tidak dikenal." % (nomor + 2))
                if kunci not in ("A", "B", "C", "D"):
                    raise ValueError("Kunci soal pada baris %d harus A, B, C, atau D." % (nomor + 2))
                if not (baris.get("pertanyaan") or "").strip():
                    raise ValueError("Pertanyaan pada baris %d kosong." % (nomor + 2))
                self.soal.append({k: (v or "").strip() for k, v in baris.items()})
        jumlah_tingkat = {
            tingkat: sum(soal["tingkat"] == tingkat for soal in self.soal)
            for tingkat in ("Mudah", "Sedang", "Sulit")}
        pertanyaan_unik = {soal["pertanyaan"].casefold() for soal in self.soal}
        minimum_tingkat = {"Mudah": 17, "Sedang": 30, "Sulit": 28}
        if len(self.soal) < 75 or len(pertanyaan_unik) != len(self.soal):
            raise ValueError("Bank soal harus memiliki sedikitnya 75 pertanyaan yang unik.")
        if any(jumlah_tingkat[t] < minimum_tingkat[t] for t in minimum_tingkat):
            raise ValueError(
                "Bank soal harus memiliki sedikitnya 17 Mudah, 30 Sedang, dan 28 Sulit.")

    def atur_pemain(self, nama): #Memuat riwayat soal yang telah dijawab oleh pemain
        self.nama_pemain = nama.strip() or "Penjelajah"
        nama_kunci = self.nama_pemain.casefold()
        self.soal_terpakai.clear()
        self.soal_sudah_dijawab.clear()
        with open(self.file_riwayat_soal, "r", newline="", encoding="utf-8") as file_csv:
            for baris in csv.DictReader(file_csv):
                if (baris.get("nama") or "").strip().casefold() == nama_kunci:
                    pertanyaan = (baris.get("pertanyaan") or "").strip().casefold()
                    if pertanyaan:
                        self.soal_sudah_dijawab.add(pertanyaan)

    def catat_soal_dijawab(self, pertanyaan): #Menyimpan soal yang sudah dijawab agar tidak muncul lintas sesi
        pertanyaan_kunci = pertanyaan.strip().casefold()
        if pertanyaan_kunci in self.soal_sudah_dijawab:
            return
        with open(self.file_riwayat_soal, "a", newline="", encoding="utf-8") as file_csv:
            csv.writer(file_csv).writerow([self.nama_pemain, pertanyaan])
        self.soal_sudah_dijawab.add(pertanyaan_kunci)

    def tingkat_untuk_level(self, level): #Memetakan tiga rentang level ke kategori soal yang sesuai kurva belajar
        if level <= 3:
            return "Mudah"
        if level <= 7:
            return "Sedang"
        return "Sulit"

    def ambil_soal_unik(self, level): #Mengambil soal yang belum dipakai sesi ini atau dijawab pemain
        tingkat = self.tingkat_untuk_level(level)
        kandidat = [
            indeks
            for indeks, soal in enumerate(self.soal)
            if soal["tingkat"] == tingkat
            and indeks not in self.soal_terpakai
            and soal["pertanyaan"].casefold() not in self.soal_sudah_dijawab]
        if not kandidat:
            kandidat = [
                indeks
                for indeks, soal in enumerate(self.soal)
                if indeks not in self.soal_terpakai
                and soal["pertanyaan"].casefold() not in self.soal_sudah_dijawab]
        if not kandidat:
            return None
        indeks = random.choice(kandidat)
        self.soal_terpakai.add(indeks)
        return self.soal[indeks]

    def baca_progres(self, nama): #Mencari progres pemain dan memberi progres awal Level 1 jika belum tersimpan
        nama_kunci = nama.strip().casefold()
        hasil = {"nama": nama.strip(), "level_terbuka": 1, "skor": 0, "selesai": 0}
        with open(self.file_progres, "r", newline="", encoding="utf-8") as file_csv:
            for baris in csv.DictReader(file_csv):
                if (baris.get("nama") or "").strip().casefold() == nama_kunci:
                    hasil = {
                        "nama": baris["nama"],
                        "level_terbuka": max(1, int(baris["level_terbuka"])),
                        "skor": int(baris["skor"]), "selesai": int(baris["selesai"]),
                    }
                    break
        return hasil

    def simpan_progres(self, nama, level_terbuka, skor, selesai): #Menyimpan progres dengan menjaga level terbuka agar tidak pernah mundur
        nama_bersih = nama.strip() or "Penjelajah"
        baris_lama = []
        ditemukan = False
        with open(self.file_progres, "r", newline="", encoding="utf-8") as file_csv:
            for baris in csv.DictReader(file_csv):
                if baris["nama"].casefold() == nama_bersih.casefold():
                    baris["level_terbuka"] = str(max(int(baris["level_terbuka"]), level_terbuka))
                    baris["skor"] = str(max(int(baris["skor"]), skor))
                    baris["selesai"] = str(max(int(baris["selesai"]), selesai))
                    ditemukan = True
                baris_lama.append(baris)
        if not ditemukan:
            baris_lama.append({
                "nama": nama_bersih, "level_terbuka": str(level_terbuka),
                "skor": str(skor), "selesai": str(selesai),
            })
        with open(self.file_progres, "w", newline="", encoding="utf-8") as file_csv:
            penulis = csv.DictWriter(file_csv, ["nama", "level_terbuka", "skor", "selesai"])
            penulis.writeheader()
            penulis.writerows(baris_lama)

    def catat_skor(self, nama, level, skor): #Mencatat satu pencapaian level ke papan skor berbentuk CSV
        with open(self.file_papan, "a", newline="", encoding="utf-8") as file_csv:
            csv.writer(file_csv).writerow(
                [nama.strip() or "Penjelajah", level, skor, datetime.datetime.now().isoformat(timespec="seconds")])

    def baca_papan_skor(self, batas=15):
        """Mengurutkan catatan berdasarkan skor tertinggi dan mengembalikan Top 15."""
        hasil = []
        with open(self.file_papan, "r", newline="", encoding="utf-8") as file_csv:
            for baris in csv.DictReader(file_csv):
                try:
                    hasil.append((
                        baris["nama"], int(baris["level"]),
                        int(baris["skor"]), baris["waktu"],
                    ))
                except (KeyError, ValueError) as kesalahan:
                    raise ValueError("Catatan leaderboard.csv tidak valid: %s" % kesalahan) from kesalahan
        hasil.sort(key=lambda catatan: (-catatan[2], -catatan[1], catatan[0].casefold()))
        return hasil[:batas]

    def reset_sesi_soal(self): #Mengosongkan indeks soal terpakai hanya saat aplikasi membuat sesi baru
        self.soal_terpakai.clear()

class DungeonMap: #Memuat peta teks, jalur, kabut, musuh, dan status segel gerbang

    SIMBOL_SAH = set("#.PMBCEHTSF")

    def __init__(self, folder_peta): #Menyiapkan folder peta dan struktur data level yang sedang dimainkan
        self.folder = folder_peta
        self.level = 1
        self.grid = []
        self.ukuran = 10
        self.posisi_awal = (1, 1)
        self.posisi_keluar = (8, 8)
        self.dijelajahi = set()
        self.gerbang_terbuka = False
        os.makedirs(folder_peta, exist_ok=True)

    def _jalur_file(self, level): #Membentuk nama berkas peta berdasarkan nomor level
        return os.path.join(self.folder, "level_%d.txt" % level)

    def _buat_peta_dasar(self, level):
        """Membuat labirin DFS rapat dengan koridor tunggal dan hadiah bercabang."""
        ukuran = LEVEL_GRID[level - 1]
        grid = [["#" for _ in range(ukuran)] for _ in range(ukuran)]
        rng = random.Random(level * 7919)
        awal = (1, 1)
        grid[awal[1]][awal[0]] = "."
        dikunjungi = {awal}
        tumpukan = [awal]
        arah = ((0, -2), (2, 0), (0, 2), (-2, 0))
        while tumpukan:
            x, y = tumpukan[-1]
            kandidat_sel = [
                (x + dx, y + dy, dx, dy)
                for dx, dy in arah
                if 1 <= x + dx < ukuran - 1
                and 1 <= y + dy < ukuran - 1
                and (x + dx, y + dy) not in dikunjungi
            ]
            if not kandidat_sel:
                tumpukan.pop()
                continue
            nx, ny, dx, dy = rng.choice(kandidat_sel)
            grid[y + dy // 2][x + dx // 2] = "."
            grid[ny][nx] = "."
            dikunjungi.add((nx, ny))
            tumpukan.append((nx, ny))
        for _ in range(6 + level // 2):
            ujung_baru = [
                (x, y)
                for y in range(1, ukuran - 1)
                for x in range(1, ukuran - 1)
                if grid[y][x] == "#"
                and sum(
                    grid[y + dy][x + dx] != "#"
                    for dx, dy in ARAH_ORTOGONAL
                ) == 1
                and any(
                    grid[y + dy][x + dx] != "#"
                    and sum(
                        grid[y + dy + ddy][x + dx + ddx] != "#"
                        for ddx, ddy in ARAH_ORTOGONAL
                    ) >= 2
                    for dx, dy in ARAH_ORTOGONAL
                )
                and abs(x - 1) + abs(y - 1) > 2
                and abs(x - ukuran + 2) + abs(y - ukuran + 2) > 2
            ]
            if not ujung_baru:
                break
            x, y = rng.choice(ujung_baru)
            grid[y][x] = "."
        grid[1][1] = "P"
        grid[ukuran - 2][ukuran - 2] = "E"
        kandidat = [
            (x, y)
            for y in range(1, ukuran - 1)
            for x in range(1, ukuran - 1)
            if grid[y][x] == "."
        ]
        jumlah_musuh = min(4 + level // 2, max(2, len(kandidat) // 8))
        def derajat(titik):
            """Menghitung pintu lorong yang tersambung dari satu petak."""
            x, y = titik
            return sum(
                grid[y + dy][x + dx] != "#"
                for dx, dy in ARAH_ORTOGONAL
            )

        persimpangan = [titik for titik in kandidat if derajat(titik) >= 3]
        rng.shuffle(persimpangan)
        lokasi_monster = persimpangan[:jumlah_musuh]
        tersisa = [titik for titik in kandidat if titik not in lokasi_monster]
        rng.shuffle(tersisa)
        lokasi_monster.extend(tersisa[:jumlah_musuh - len(lokasi_monster)])
        for x, y in lokasi_monster:
            grid[y][x] = "M"
        kandidat = [titik for titik in kandidat if titik not in lokasi_monster]
        bukan_ujung = [titik for titik in kandidat if derajat(titik) > 1]
        calon_boss = bukan_ujung or kandidat
        calon_boss.sort(
            key=lambda titik: abs(titik[0] - (ukuran - 2))
            + abs(titik[1] - (ukuran - 2))
        )
        bx, by = calon_boss[0]
        kandidat.remove((bx, by))
        grid[by][bx] = "B"
        ujung_jalan = [titik for titik in kandidat if derajat(titik) == 1]
        rng.shuffle(ujung_jalan)
        lokasi_hadiah = ujung_jalan[:6]
        if len(lokasi_hadiah) < 6:
            sisa_hadiah = [titik for titik in kandidat if titik not in lokasi_hadiah]
            rng.shuffle(sisa_hadiah)
            lokasi_hadiah.extend(sisa_hadiah[:6 - len(lokasi_hadiah)])
        hadiah = ["H", "T", "S", "F", "C", "C"]
        for simbol, (x, y) in zip(hadiah, lokasi_hadiah):
            grid[y][x] = simbol
        return grid

    def _validasi_peta(self, grid, level):
        """Memeriksa ukuran, batas, jumlah simbol, dan keterhubungan semua jalan."""
        ukuran = LEVEL_GRID[level - 1]
        if len(grid) != ukuran or any(len(baris) != ukuran for baris in grid):
            return False
        if any(simbol not in self.SIMBOL_SAH for baris in grid for simbol in baris):
            return False
        if any(
            grid[0][x] != "#"
            or grid[ukuran - 1][x] != "#"
            or grid[y][0] != "#"
            or grid[y][ukuran - 1] != "#"
            for y in range(ukuran)
            for x in range(ukuran)
        ):
            return False
        gabung = "".join("".join(baris) for baris in grid)
        if gabung.count("P") != 1 or gabung.count("E") != 1:
            return False
        if gabung.count("B") != 1 or gabung.count("M") < 1:
            return False
        mulai = next(
            (x, y)
            for y, baris in enumerate(grid)
            for x, simbol in enumerate(baris)
            if simbol == "P"
        )
        terhubung = {mulai}
        antrean = [mulai]
        while antrean:
            x, y = antrean.pop()
            for nx, ny in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
                if (
                    0 <= nx < ukuran
                    and 0 <= ny < ukuran
                    and grid[ny][nx] != "#"
                    and (nx, ny) not in terhubung
                ):
                    terhubung.add((nx, ny))
                    antrean.append((nx, ny))
        return all(
            (x, y) in terhubung
            for y, baris in enumerate(grid)
            for x, simbol in enumerate(baris)
            if simbol != "#"
        )

    def _simpan_peta(self, level, grid):
        """Menuliskan susunan peta ke file teks dengan satu baris untuk setiap petak."""
        with open(self._jalur_file(level), "w", encoding="utf-8", newline="") as file_peta:
            file_peta.write("\n".join("".join(baris) for baris in grid) + "\n")

    def muat_level(self, level):
        """Membaca peta level, lalu membuat peta sah jika file belum ada atau rusak."""
        if level < 1 or level > 10:
            raise ValueError("Nomor level harus berada pada rentang 1 sampai 10.")
        self.level = level
        lokasi = self._jalur_file(level)
        grid = []
        if os.path.isfile(lokasi):
            with open(lokasi, "r", encoding="utf-8") as file_peta:
                grid = [list(baris.rstrip("\r\n")) for baris in file_peta if baris.strip()]
        if not self._validasi_peta(grid, level):
            grid = self._buat_peta_dasar(level)
            self._simpan_peta(level, grid)
        self.grid = grid
        self.ukuran = len(grid)
        self.posisi_awal = self._cari_simbol("P")
        self.posisi_keluar = self._cari_simbol("E")
        self.dijelajahi = set()
        self.gerbang_terbuka = self.hitung_musuh()[2] == 0
        self.tandai_terjelajah(*self.posisi_awal)
        return self.ukuran, self.ukuran

    def _cari_simbol(self, simbol):
        """Mengembalikan koordinat pertama suatu simbol di dalam grid peta."""
        for y, baris in enumerate(self.grid):
            for x, nilai in enumerate(baris):
                if nilai == simbol:
                    return x, y
        raise ValueError("Simbol %s tidak ditemukan pada peta." % simbol)

    def di_dalam_peta(self, x, y):
        """Memastikan koordinat berada dalam rentang grid yang sedang aktif."""
        return 0 <= x < self.ukuran and 0 <= y < self.ukuran

    def ambil_petak(self, x, y):
        """Mengambil isi petak secara aman untuk gerakan dan rendering."""
        if not self.di_dalam_peta(x, y):
            return "#"
        return self.grid[y][x]

    def bisa_dilalui(self, x, y):
        """Memeriksa jalan masuk dan memastikan portal masih terkunci bila ada musuh."""
        simbol = self.ambil_petak(x, y)
        if simbol == "#":
            return False
        if simbol == "E" and not self.gerbang_terbuka:
            return False
        return True

    def pindah_pemain(self, x_lama, y_lama, x_baru, y_baru):
        """Memindahkan penanda pemain pada grid setelah validasi jalur berhasil."""
        if not self.bisa_dilalui(x_baru, y_baru):
            return False
        if self.grid[y_lama][x_lama] == "P":
            self.grid[y_lama][x_lama] = "."
        self.tandai_terjelajah(x_baru, y_baru)
        return True

    def tandai_terjelajah(self, px, py, radius=2):
        """Mencatat petak yang masuk jangkauan pandang untuk Mini-Map dan kabut."""
        for y in range(max(0, py - radius), min(self.ukuran, py + radius + 1)):
            for x in range(max(0, px - radius), min(self.ukuran, px + radius + 1)):
                if math.hypot(x - px, y - py) <= radius + 0.4:
                    self.dijelajahi.add((x, y))

    def hapus_entitas(self, x, y):
        """Membersihkan petak musuh setelah pertarungan dimenangkan."""
        if self.di_dalam_peta(x, y) and self.grid[y][x] in ("M", "B"):
            self.grid[y][x] = "."
        self.gerbang_terbuka = self.hitung_musuh()[2] == 0

    def buka_peti(self, x, y):
        """Menghapus peti yang telah diklaim agar hadiah tidak dapat diambil dua kali."""
        if self.di_dalam_peta(x, y) and self.grid[y][x] == "C":
            self.grid[y][x] = "."

    def hitung_musuh(self):
        """Menghitung monster, boss, dan total lawan yang belum dikalahkan."""
        monster = sum(baris.count("M") for baris in self.grid)
        boss = sum(baris.count("B") for baris in self.grid)
        return monster, boss, monster + boss

    def semua_lawan_kalah(self):
        """Mengembalikan status segel gerbang dan memperbaruinya jika arena bersih."""
        self.gerbang_terbuka = self.hitung_musuh()[2] == 0
        return self.gerbang_terbuka


class Player:
    """Menyimpan semua statistik, inventaris, dan posisi karakter pemain."""

    def __init__(self, nama="Penjelajah"):
        """Membuat karakter baru dengan nilai awal yang seimbang untuk dungeon."""
        self.nama = nama
        self.x = 1
        self.y = 1
        self.hp = 5
        self.max_hp = 5
        self.skor = 0
        self.gold = 0
        self.combo = 0
        self.hint_5050 = 1
        self.shield = 0
        self.waktu_bonus = 0

    def pindah_ke(self, x, y):
        """Memperbarui koordinat pemain setelah DungeonMap mengizinkan langkah."""
        self.x = x
        self.y = y

    def mulai_level(self, x, y):
        """Memulihkan sedikit daya tahan dan memindahkan pemain ke pintu masuk."""
        self.x = x
        self.y = y
        self.hp = min(self.max_hp, self.hp + 1)
        self.combo = 0

    def jawaban_benar(self, nilai=25):
        """Menambah skor dengan bonus combo dan mengembalikan skor yang baru diperoleh."""
        self.combo += 1
        bonus = max(0, self.combo - 1) * 5
        diperoleh = nilai + bonus
        self.skor += diperoleh
        self.gold += 8 + min(self.combo, 5)
        return diperoleh

    def jawaban_salah(self):
        """Menggunakan perisai bila tersedia atau mengurangi HP satu poin."""
        self.combo = 0
        if self.shield:
            self.shield -= 1
            return "shield"
        self.hp = max(0, self.hp - 1)
        return "hp"

    def pulihkan_hp(self):
        """Memulihkan satu HP jika karakter belum mencapai batas maksimal."""
        if self.hp >= self.max_hp:
            return False
        self.hp += 1
        return True

    def tambah_hint(self):
        """Menambahkan satu kesempatan bantuan 50:50 ke inventaris."""
        self.hint_5050 += 1

    def tambah_shield(self):
        """Menambahkan satu perisai yang dapat melindungi dari jawaban salah."""
        self.shield += 1


class GameApp:
    """Mengatur GUI, eksplorasi, pertarungan, toko, dan progres sepuluh level."""

    def __init__(self, root):
        """Membangun state aplikasi, menghubungkan sumber data, lalu menggambar UI."""
        self.root = root
        self.folder = os.path.dirname(os.path.abspath(__file__))
        self.data = DataManager(self.folder)
        self.peta = DungeonMap(os.path.join(self.folder, "maps"))
        self.pemain = Player()
        self.level = 1
        self.level_terbuka = 1
        self.musuh_aktif = None
        self.soal_aktif = None
        self.timer_sisa = 0
        self.timer_maksimum = 30
        self.timer_id = None
        self.jawaban_sudah_dipilih = False
        self.kabut_aktif = tk.BooleanVar(value=True)
        self.tag_kabut = {}
        self.avatar = {}
        self.avatar_cache = {}
        self.offset_x = 0
        self.offset_y = 0
        self.ubah_ukuran_id = None
        self._fullscreen = False
        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()
        self.max_grid_size = max(LEVEL_GRID)
        self.tile_size = max(22, min(38, (self.screen_h - 150) // self.max_grid_size))
        self.status = tk.StringVar(value="Masukkan nama, lalu pilih Muat untuk memulai.")
        self.canvas_lebar = max(420, min(860, int(self.screen_w * 0.55)))
        self.canvas_tinggi = max(420, min(680, self.max_grid_size * self.tile_size + 16))
        self.ukuran_tile = self.tile_size
        self._siapkan_jendela()
        self._bangun_header()
        self._bangun_dashboard()
        self._muat_avatar()
        self._muat_pemain()
        self.mulai_level(1)
        self.root.bind("<KeyPress>", self._tangani_tombol)
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._keluar_fullscreen)
        self.canvas.bind("<Configure>", self._jadwalkan_gambar_ulang)

    def _siapkan_jendela(self):
        """Memaksimalkan jendela dan menyiapkan konfigurasi grid responsif."""
        self.root.title(JUDUL)
        self.root.configure(bg=WARNA_LATAR)
        self.root.resizable(True, True)
        self.root.geometry("%dx%d+0+0" % (self.screen_w, self.screen_h))
        self.root.minsize(min(900, self.screen_w), min(600, self.screen_h))
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        gaya = ttk.Style(self.root)
        gaya.theme_use("clam")
        gaya.configure("TCombobox", fieldbackground=WARNA_PANEL, background=WARNA_PANEL)
        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError: pass

    def _toggle_fullscreen(self, _event=None):
        """Mengaktifkan atau menonaktifkan mode fullscreen dengan tombol F11."""
        self._fullscreen = not self._fullscreen
        self.root.attributes("-fullscreen", self._fullscreen)
        return "break"

    def _keluar_fullscreen(self, _event=None):
        """Keluar dari fullscreen dengan Escape dan kembali ke jendela maksimal."""
        if self._fullscreen:
            self._fullscreen = False
            self.root.attributes("-fullscreen", False)
            try:
                self.root.state("zoomed")
            except tk.TclError:
                try:
                    self.root.attributes("-zoomed", True)
                except tk.TclError: pass
        return "break"

    def _label(self, induk, teks, warna=WARNA_TEKS, ukuran=10, tebal=False, **opsi):
        """Membuat label dengan warna dan tipografi seragam pada panel gelap."""
        font = opsi.pop("font", ("Segoe UI", ukuran, "bold" if tebal else "normal"))
        konfigurasi = {
            "bg": induk.cget("bg"),
            "fg": warna,
            "anchor": "w",
        }
        if font is not None:
            konfigurasi["font"] = font
        konfigurasi.update(opsi)
        return tk.Label(induk, text=teks, **konfigurasi)

    def _popup(self, judul, ukuran, warna=WARNA_PANEL):
        """Membuat jendela popup dengan tema dan ukuran yang konsisten."""
        popup = tk.Toplevel(self.root)
        popup.title(judul)
        popup.configure(bg=warna)
        popup.geometry(ukuran)
        return popup

    def _tombol(self, induk, teks, aksi, warna=WARNA_BORDER, lebar=None):
        """Membuat tombol berwarna dengan perilaku hover yang konsisten."""
        gaya = {
            "bg": warna, "fg": WARNA_TEKS, "activebackground": WARNA_CYAN,
            "activeforeground": WARNA_LATAR, "relief": "flat", "bd": 0,
            "padx": 9, "pady": 6, "cursor": "hand2",
            "font": ("Segoe UI", 9, "bold"), "width": lebar,
        }
        tombol = tk.Button(induk, text=teks, command=aksi, **gaya)
        tombol.bind("<Enter>", lambda _event: tombol.configure(highlightthickness=1, highlightbackground=WARNA_EMAS))
        tombol.bind("<Leave>", lambda _event: tombol.configure(highlightthickness=0))
        return tombol

    def _bangun_header(self):
        """Menyusun kontrol nama, level, fog, reset, leaderboard, dan panduan."""
        bar = tk.Frame(self.root, bg=WARNA_PANEL, padx=10, pady=6)
        bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(6, 4))
        bar.columnconfigure(0, weight=1)
        self._label(bar, JUDUL, WARNA_EMAS, 16, True).grid(
            row=0, column=0, sticky="w", pady=(0, 4))
        profil = tk.Frame(bar, bg=WARNA_PANEL)
        profil.grid(row=1, column=0, sticky="ew")
        aksi = tk.Frame(bar, bg=WARNA_PANEL)
        aksi.grid(row=2, column=0, sticky="ew", pady=(3, 0))
        self._label(profil, "Nama:").grid(row=0, column=0, sticky="w")
        self.nama_var = tk.StringVar(value="Penjelajah")
        self.nama_input = tk.Entry(
            profil,
            textvariable=self.nama_var,
            bg=WARNA_LATAR,
            fg=WARNA_TEKS,
            insertbackground=WARNA_TEKS,
            relief="flat",
            width=13,
        )
        self.nama_input.grid(row=0, column=1, padx=4)
        self._tombol(profil, "Muat", self._muat_pemain, WARNA_CYAN).grid(row=0, column=2, padx=2)
        self.level_var = tk.StringVar()
        self.pilih_level = ttk.Combobox(profil, textvariable=self.level_var, state="readonly", width=13)
        self.pilih_level.grid(row=0, column=3, padx=3)
        self.pilih_level.bind("<<ComboboxSelected>>", self._pilih_level)
        self._tombol(aksi, "Peta 10 Level", self.popup_peta_level).grid(row=0, column=0, padx=(0, 3))
        tk.Checkbutton(
            aksi,
            text="Fog of War",
            variable=self.kabut_aktif,
            command=self._perbarui_kabut,
            bg=WARNA_PANEL,
            fg=WARNA_TEKS,
            selectcolor=WARNA_LATAR,
            activebackground=WARNA_PANEL,
        ).grid(row=0, column=1, padx=3)
        self._tombol(aksi, "Reset", self.reset_permainan, WARNA_MERAH).grid(row=0, column=2, padx=3)
        self._tombol(aksi, "Leaderboard", self.popup_leaderboard).grid(row=0, column=3, padx=3)
        self._tombol(aksi, "Panduan", self.popup_panduan).grid(row=0, column=4, padx=3)

    def _bangun_dashboard(self):
        """Membuat kanvas labirin di kiri dan panel status serta arena di kanan."""
        dasar = tk.Frame(self.root, bg=WARNA_LATAR)
        dasar.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        dasar.columnconfigure(0, weight=58, uniform="dashboard")
        dasar.columnconfigure(1, weight=42, uniform="dashboard")
        dasar.rowconfigure(0, weight=1)
        kiri = tk.Frame(dasar, bg=WARNA_PANEL, highlightbackground=WARNA_BORDER, highlightthickness=1)
        kiri.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        kanan = tk.Frame(dasar, bg=WARNA_PANEL, highlightbackground=WARNA_BORDER, highlightthickness=1)
        kanan.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        kanan.columnconfigure(0, weight=1)
        kanan.rowconfigure(0, weight=1)
        kiri.rowconfigure(1, weight=1)
        kiri.columnconfigure(0, weight=1)
        self._label(kiri, "DUNGEON MAP  •  Gerakkan dengan WASD / tombol panah", WARNA_CYAN, 10, True).grid(
            row=0, column=0, sticky="w", padx=10, pady=8
        )
        self.canvas = tk.Canvas(
            kiri, width=self.canvas_lebar, height=self.canvas_tinggi,
            bg=WARNA_LATAR, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        viewport = tk.Frame(kanan, bg=WARNA_PANEL)
        viewport.grid(row=0, column=0, sticky="nsew", padx=(8, 2), pady=6)
        viewport.columnconfigure(0, weight=1)
        viewport.rowconfigure(0, weight=1)
        self.panel_scroll = tk.Canvas(
            viewport, bg=WARNA_PANEL, highlightthickness=0, yscrollincrement=24)
        self.panel_scroll.grid(row=0, column=0, sticky="nsew")
        self.panel_scrollbar = ttk.Scrollbar(
            viewport, orient="vertical", command=self.panel_scroll.yview
        )
        self.panel_scrollbar.grid(row=0, column=1, sticky="ns")
        self.panel_scroll.configure(yscrollcommand=self.panel_scrollbar.set)
        self.panel_kanan = tk.Frame(self.panel_scroll, bg=WARNA_PANEL, padx=7)
        self.panel_kanan_id = self.panel_scroll.create_window(
            (0, 0), window=self.panel_kanan, anchor="nw"
        )
        self.panel_kanan.bind("<Configure>", self._perbarui_scrollregion)
        self.panel_scroll.bind("<Configure>", self._sesuaikan_panel_kanan)
        self.panel_scroll.bind("<MouseWheel>", self._gulir_panel_kanan)
        self._buat_panel_status(self.panel_kanan)
        self._buat_panel_pertarungan(self.panel_kanan)
        self.panel_kanan.bind("<Configure>", self._sesuaikan_teks_panel, add="+")
        self._perbarui_scrollregion()
        self.status_label = self._label(
            self.root, "", WARNA_EMAS, font=None, textvariable=self.status,
            bg=WARNA_PANEL, padx=12, pady=6)
        self.status_label.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 10))

    def _buat_panel_status(self, induk):
        """Menyusun mini-map, panel statistik, dan bar visual HP serta timer."""
        induk.columnconfigure(0, weight=1)
        judul = self._label(induk, "COMMAND PANEL", WARNA_EMAS, 12, True)
        judul.grid(row=0, column=0, sticky="w", pady=(4, 5))
        ringkasan = tk.Frame(induk, bg=WARNA_PANEL)
        ringkasan.grid(row=1, column=0, sticky="ew")
        ringkasan.columnconfigure(1, weight=1)
        self.minimap = tk.Canvas(ringkasan, width=130, height=130, bg=WARNA_LATAR, highlightthickness=1, highlightbackground=WARNA_BORDER)
        self.minimap.grid(row=0, column=0, rowspan=5, padx=(0, 10), pady=2)
        self.potret_pemain = tk.Canvas(
            ringkasan, width=44, height=44, bg=WARNA_PANEL, highlightthickness=0)
        self.potret_pemain.grid(row=0, column=2, rowspan=2, padx=(8, 0), pady=2)
        self.hp_var = tk.StringVar(value="HP: 5 / 5")
        self.timer_var = tk.StringVar(value="Timer: --")
        self.score_var = tk.StringVar(value="Skor: 0")
        self.gold_var = tk.StringVar(value="Gold: 0")
        self.combo_var = tk.StringVar(value="Combo: 0")
        self.items_var = tk.StringVar(value="Hint: 1  •  Shield: 0")
        self.enemy_var = tk.StringVar(value="Musuh tersisa: 0")
        for baris, variabel in enumerate(
            (self.hp_var, self.timer_var, self.score_var, self.gold_var, self.combo_var, self.items_var, self.enemy_var)
        ):
            self._label(
                ringkasan, "", WARNA_TEKS, 9, True, textvariable=variabel
            ).grid(row=baris, column=1, sticky="ew", pady=1)
        self.hp_bar = tk.Canvas(induk, height=14, bg=WARNA_LATAR, highlightthickness=0)
        self.hp_bar.grid(row=2, column=0, sticky="ew", pady=(6, 2))
        self.hp_bar.bind("<Configure>", lambda _event: self._gambar_bar_hp())
        self.timer_bar = tk.Canvas(induk, height=12, bg=WARNA_LATAR, highlightthickness=0)
        self.timer_bar.grid(row=3, column=0, sticky="ew", pady=(2, 8))
        self.timer_bar.bind("<Configure>", lambda _event: self._gambar_bar_timer())
        self._label(induk, "MERCHANT • tukar gold", WARNA_EMAS, 10, True).grid(
            row=4, column=0, sticky="w", pady=(1, 4)
        )
        toko = tk.Frame(induk, bg=WARNA_PANEL)
        toko.grid(row=5, column=0, sticky="ew")
        for kolom in range(4):
            toko.columnconfigure(kolom, weight=1)
        barang = [
            ("+1 HP\n8g", "hp"),
            ("+1 Hint\n12g", "hint"),
            ("+1 Shield\n15g", "shield"),
            ("+15 Detik\n10g", "waktu"),
        ]
        for kolom, (teks, jenis) in enumerate(barang):
            self._tombol(toko, teks, lambda tipe=jenis: self.beli_item(tipe), WARNA_BORDER).grid(
                row=0, column=kolom, sticky="ew", padx=1, pady=1
            )

    def _buat_panel_pertarungan(self, induk):
        """Membuat arena musuh, kartu soal, pilihan jawaban, hint, dan pembahasan."""
        garis = tk.Frame(induk, bg=WARNA_BORDER, height=1)
        garis.grid(row=6, column=0, sticky="ew", pady=4)
        self._label(induk, "ARCANE TRIAL", WARNA_CYAN, 11, True).grid(
            row=7, column=0, sticky="w", pady=(0, 4)
        )
        arena = tk.Frame(induk, bg=WARNA_LATAR, padx=8, pady=6)
        arena.grid(row=8, column=0, sticky="ew")
        arena.columnconfigure(0, weight=1)
        self.musuh_label = self._label(
            arena, "Belum ada musuh", WARNA_REDUP, font=None, bg=WARNA_LATAR)
        self.musuh_label.grid(row=0, column=0, sticky="sw")
        self.tipe_label = self._label(
            arena, "Masuki petak M atau B", WARNA_REDUP, font=None, bg=WARNA_LATAR)
        self.tipe_label.grid(row=1, column=0, sticky="nw")
        area_soal = tk.Frame(induk, bg=WARNA_PANEL)
        area_soal.grid(row=9, column=0, sticky="ew", pady=(7, 5))
        area_soal.columnconfigure(1, weight=1)
        self.potret = tk.Canvas(
            area_soal, width=80, height=80, bg=WARNA_PANEL,
            highlightthickness=1, highlightbackground=WARNA_BORDER)
        self.potret.grid(row=0, column=0, padx=(0, 8))
        self.kartu_soal = self._label(
            area_soal,
            "Jelajahi dungeon dan hadapi semua lawan.\nPortal keluar terkunci sampai musuh habis.",
            justify="left", wraplength=340, anchor="nw")
        self.kartu_soal.grid(row=0, column=1, sticky="nsew")
        self.panel_opsi = tk.Frame(induk, bg=WARNA_PANEL)
        self.panel_opsi.grid(row=10, column=0, sticky="ew")
        self.tombol_opsi = []
        for indeks, huruf in enumerate("ABCD"):
            tombol = self._tombol(self.panel_opsi, huruf + "  —", lambda h=huruf: self.jawab_soal(h))
            tombol.configure(anchor="w", justify="left", wraplength=150)
            tombol.grid(row=indeks // 2, column=indeks % 2, sticky="ew", padx=2, pady=1)
            self.tombol_opsi.append(tombol)
        self.panel_opsi.columnconfigure(0, weight=1)
        self.panel_opsi.columnconfigure(1, weight=1)
        kontrol = tk.Frame(induk, bg=WARNA_PANEL)
        kontrol.grid(row=11, column=0, sticky="ew", pady=2)
        self.hint_button = self._tombol(kontrol, "Gunakan Hint 50:50", self.gunakan_hint, WARNA_CYAN)
        self.hint_button.pack(side="left", padx=(0, 5))
        self.lanjut_button = self._tombol(kontrol, "Lanjut", self.lanjut_pertarungan, WARNA_HIJAU)
        self.lanjut_button.pack(side="left")
        self.pembahasan = self._label(
            induk, "Pembahasan akan muncul setelah menjawab.", WARNA_REDUP, 9,
            justify="left", wraplength=340, anchor="nw")
        self.pembahasan.grid(row=12, column=0, sticky="ew", pady=(2, 4))

    def _perbarui_scrollregion(self, _event=None):
        """Memperbarui area gulir dan menyembunyikan scrollbar jika panel muat."""
        self.panel_scroll.configure(scrollregion=self.panel_scroll.bbox("all"))
        tinggi_isi = self.panel_kanan.winfo_reqheight()
        tinggi_layar = self.panel_scroll.winfo_height()
        if tinggi_layar > 1 and tinggi_isi <= tinggi_layar:
            self.panel_scrollbar.grid_remove()
            self.panel_scroll.yview_moveto(0)
        else:
            self.panel_scrollbar.grid()

    def _sesuaikan_panel_kanan(self, event):
        """Menjaga lebar isi HUD selalu mengikuti viewport kanan."""
        if self.panel_scroll.itemcget(self.panel_kanan_id, "width") != str(event.width):
            self.panel_scroll.itemconfigure(self.panel_kanan_id, width=event.width)

    def _gulir_panel_kanan(self, event):
        """Mendukung gulir roda mouse pada HUD di layar yang pendek."""
        if event.delta:
            self.panel_scroll.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def _sesuaikan_teks_panel(self, event):
        """Mengatur panjang baris soal dan opsi berdasarkan lebar panel aktual."""
        lebar = max(220, event.width)
        self.kartu_soal.configure(wraplength=max(120, lebar - 130))
        self.pembahasan.configure(wraplength=max(180, lebar - 30))
        lebar_opsi = max(105, (lebar - 48) // 2)
        for tombol in self.tombol_opsi:
            tombol.configure(wraplength=lebar_opsi)
        self._perbarui_scrollregion()

    def _jadwalkan_gambar_ulang(self, event):
        """Menjadwalkan penyesuaian petak setelah ukuran Canvas stabil."""
        if not self.peta.grid or self.ubah_ukuran_id is not None:
            return
        self.ubah_ukuran_id = self.root.after_idle(self._gambar_ulang_responsif)

    def _gambar_ulang_responsif(self):
        """Menggambar ulang map hanya ketika dimensi viewport berubah."""
        self.ubah_ukuran_id = None
        if not self.peta.grid or not self.root.winfo_exists():
            return
        lebar = max(1, self.canvas.winfo_width())
        tinggi = max(1, self.canvas.winfo_height())
        ukuran = max(
            16,
            min(self.tile_size, (lebar - 16) // self.peta.ukuran, (tinggi - 16) // self.peta.ukuran),
        )
        offset_x = (lebar - self.peta.ukuran * ukuran) // 2
        offset_y = (tinggi - self.peta.ukuran * ukuran) // 2
        ukuran_lama = getattr(self, "_ukuran_canvas_tergambar", None)
        keadaan_baru = (lebar, tinggi, ukuran, offset_x, offset_y)
        if ukuran_lama == keadaan_baru:
            return
        self._ukuran_canvas_tergambar = keadaan_baru
        self.ukuran_tile = ukuran
        self.offset_x = offset_x
        self.offset_y = offset_y
        self._muat_avatar()
        self.canvas.delete("all")
        self.tag_kabut.clear()
        self._gambar_peta_statis()
        self._gambar_pemain()
        self._perbarui_kabut()

    def _cari_gambar(self, nama_dasar):
        """Mencari gambar lokal dengan prioritas ekstensi PNG, JPG, lalu JPEG."""
        for ekstensi in (".png", ".jpg", ".jpeg"):
            for folder in (self.folder, os.path.join(self.folder, "assets")):
                lokasi = os.path.join(folder, nama_dasar + ekstensi)
                if os.path.exists(lokasi):
                    return lokasi
        return None

    def _muat_avatar_bulat(self, nama_dasar, ukuran, warna_bingkai):
        """Memuat avatar center-crop bulat, membingkainya, lalu menyimpan PhotoImage."""
        kunci = (nama_dasar, ukuran, warna_bingkai)
        if kunci in self.avatar_cache:
            return self.avatar_cache[kunci]
        lokasi = self._cari_gambar(nama_dasar)
        if lokasi is None:
            return None
        try:
            with Image.open(lokasi) as sumber:
                sumber = sumber.convert("RGBA")
                sisi = min(sumber.size)
                kiri = (sumber.width - sisi) // 2
                atas = (sumber.height - sisi) // 2
                gambar = sumber.crop((kiri, atas, kiri + sisi, atas + sisi))
            gambar = gambar.resize((ukuran, ukuran), Image.Resampling.LANCZOS)
            mask = Image.new("L", (ukuran, ukuran), 0)
            ImageDraw.Draw(mask).ellipse((2, 2, ukuran - 3, ukuran - 3), fill=255)
            gambar.putalpha(mask)
            warna = ImageColor.getcolor(warna_bingkai, "RGBA")
            ImageDraw.Draw(gambar).ellipse(
                (1, 1, ukuran - 2, ukuran - 2),
                outline=warna,
                width=max(2, ukuran // 20),
            )
            foto = ImageTk.PhotoImage(gambar)
            self.avatar_cache[kunci] = foto
            return foto
        except (OSError, ValueError, Image.DecompressionBombError):
            self.status.set("Foto %s tidak dapat dibaca; ikon vektor digunakan." % nama_dasar)
        return None

    def _muat_avatar(self):
        """Memuat avatar pemain, monster, dan boss sesuai ukuran petak terkini."""
        ukuran_peta = max(8, self.ukuran_tile - 4)
        self.avatar["P"] = self._muat_avatar_bulat("player", ukuran_peta, WARNA_CYAN)
        self.avatar["M"] = self._muat_avatar_bulat("monster", ukuran_peta, WARNA_MERAH)
        self.avatar["B"] = self._muat_avatar_bulat("boss", self.ukuran_tile + 4, WARNA_EMAS)
        self._gambar_potret_pemain()

    def _gambar_potret_pemain(self):
        """Menampilkan foto pemain 44 piksel atau ikon vektor sebagai fallback HUD."""
        self.potret_pemain.delete("all")
        foto = self._muat_avatar_bulat("player", 44, WARNA_CYAN)
        if foto:
            self.potret_pemain.create_image(22, 22, image=foto)
        else:
            self.potret_pemain.create_oval(
                3, 3, 41, 41, fill="#153c50", outline=WARNA_CYAN, width=3
            )
            self.potret_pemain.create_text(
                22, 22, text="@", fill=WARNA_TEKS, font=("Segoe UI", 19, "bold")
            )

    def _muat_pemain(self):
        """Memuat progres berdasarkan nama dan memperbarui pilihan level yang terbuka."""
        nama = self.nama_var.get().strip() or "Penjelajah"
        self.nama_var.set(nama)
        self.data.atur_pemain(nama)
        self.pemain = Player(nama)
        progres = self.data.baca_progres(nama)
        self.level_terbuka = min(10, max(1, progres["level_terbuka"]))
        self.pemain.skor = progres["skor"]
        self._perbarui_pilihan_level()
        self._perbarui_hud()
        if self.peta.grid:
            self.mulai_level(min(self.level, self.level_terbuka))
        self.status.set("Selamat datang, %s. Gerbang level menunggu." % nama)

    def _perbarui_pilihan_level(self):
        """Membangun daftar level dengan ikon terbuka dan terkunci sesuai progres."""
        nilai = [
            ("%s Level %d" % ("🔓" if nomor <= self.level_terbuka else "🔒", nomor))
            for nomor in range(1, 11)
        ]
        self.pilih_level.configure(values=nilai)
        self.level_var.set("🔓 Level %d" % self.level)

    def _pilih_level(self, _event=None):
        """Mengabaikan level terkunci atau memuat level yang dipilih pemain."""
        try:
            pilihan = int(self.level_var.get().split()[-1])
        except (ValueError, IndexError):
            return
        if pilihan > self.level_terbuka:
            self.status.set("Level itu masih terkunci. Selesaikan level sebelumnya dahulu.")
            self.level_var.set("🔓 Level %d" % self.level)
            return
        self.mulai_level(pilihan)

    def mulai_level(self, level):
        """Memuat data map, mengatur posisi awal, dan merender level sekali tanpa kedipan."""
        if level > self.level_terbuka:
            self.status.set("Level %d masih terkunci." % level)
            return
        self._hentikan_timer()
        self.level = level
        self.peta.muat_level(level)
        self.pemain.mulai_level(*self.peta.posisi_awal)
        self.musuh_aktif = None
        self.soal_aktif = None
        self.canvas.delete("all")
        self.tag_kabut.clear()
        lebar = self.canvas.winfo_width()
        tinggi = self.canvas.winfo_height()
        if lebar <= 1:
            lebar = self.canvas_lebar
        if tinggi <= 1:
            tinggi = self.canvas_tinggi
        self.ukuran_tile = max(
            16,
            min(self.tile_size, (lebar - 16) // self.peta.ukuran, (tinggi - 16) // self.peta.ukuran),
        )
        self.offset_x = (lebar - self.peta.ukuran * self.ukuran_tile) // 2
        self.offset_y = (tinggi - self.peta.ukuran * self.ukuran_tile) // 2
        self._ukuran_canvas_tergambar = (
            lebar,
            tinggi,
            self.ukuran_tile,
            self.offset_x,
            self.offset_y,
        )
        self._muat_avatar()
        self._gambar_peta_statis()
        self._gambar_pemain()
        self._perbarui_kabut()
        self._perbarui_hud()
        self._reset_arena("Jelajahi level %d. Kalahkan semua lawan sebelum keluar." % level)
        self._gambar_gerbang_animasi()
        self.status.set("Level %d dimulai • cari semua M dan B." % level)

    def _koordinat_pixel(self, x, y):
        """Mengubah koordinat petak menjadi pusat pixel pada kanvas utama."""
        return (
            self.offset_x + (x + 0.5) * self.ukuran_tile,
            self.offset_y + (y + 0.5) * self.ukuran_tile,
        )

    def _gambar_peta_statis(self):
        """Merender lantai, dinding bevel, lampu, item, dan lawan satu kali per level."""
        t = self.ukuran_tile
        for y, baris in enumerate(self.peta.grid):
            for x, simbol in enumerate(baris):
                x1, y1 = x * t, y * t
                x1 += self.offset_x
                y1 += self.offset_y
                x2, y2 = x1 + t, y1 + t
                if simbol == "#":
                    self.canvas.create_rectangle(x1, y1, x2, y2, fill="#293142", outline="#111722", width=2, tags=("tile", "wall"))
                    self.canvas.create_line(x1 + 3, y1 + 3, x2 - 3, y1 + 3, fill="#465168", width=2, tags=("tile", "wall"))
                    self.canvas.create_line(x1 + 3, y1 + 3, x1 + 3, y2 - 3, fill="#465168", width=2, tags=("tile", "wall"))
                    self.canvas.create_line(x1 + 3, y2 - 3, x2 - 3, y2 - 3, fill="#151a24", width=2, tags=("tile", "wall"))
                    self.canvas.create_line(x1 + 5, y1 + t * 0.52, x2 - 5, y1 + t * 0.52, fill="#202939", width=1, tags=("tile", "wall"))
                else:
                    self.canvas.create_rectangle(x1, y1, x2, y2, fill=WARNA_PANEL_DALAM, outline="#1c2431", tags=("tile", "floor"))
                    if (x + y) % 4 == 0:
                        self.canvas.create_oval(x1 + t * 0.35, y1 + t * 0.38, x1 + t * 0.42, y1 + t * 0.45, fill="#273244", outline="", tags=("tile",))
                if simbol == "E":
                    self._gambar_gerbang()
                elif simbol in ("M", "B"):
                    self._gambar_musuh(x, y, simbol)
                elif simbol == "C":
                    self._gambar_peti(x, y)
                elif simbol in SIMBOL_ITEM:
                    self._gambar_item(x, y, simbol)
                elif simbol == "P":
                    self.canvas.create_oval(x1 + 3, y1 + 3, x2 - 3, y2 - 3, fill="#0c2532", outline=WARNA_CYAN, width=2, tags=("tile",))
        self._gambar_obor()
        self.canvas.tag_lower("tile")

    def _gambar_musuh(self, x, y, tipe):
        """Menampilkan ikon monster kustom atau avatar vektor pada petak map."""
        cx, cy = self._koordinat_pixel(x, y)
        radius = self.ukuran_tile * 0.43
        warna = WARNA_MERAH if tipe == "M" else WARNA_EMAS
        self.canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius, fill="#391923", outline=WARNA_UNGU if tipe == "B" else warna, width=3, tags=("enemy", "e_%d_%d" % (x, y)))
        foto = self.avatar.get(tipe)
        if foto:
            self.canvas.create_image(cx, cy, image=foto, tags=("enemy", "e_%d_%d" % (x, y)))
        else:
            simbol = "♟" if tipe == "M" else "♛"
            self.canvas.create_text(cx, cy, text=simbol, fill=warna, font=("Segoe UI Symbol", max(13, int(radius))), tags=("enemy", "e_%d_%d" % (x, y)))
        self.canvas.create_text(cx, cy + radius - 4, text=tipe, fill=WARNA_TEKS, font=("Segoe UI", 8, "bold"), tags=("enemy", "e_%d_%d" % (x, y)))

    def _gambar_peti(self, x, y):
        """Menggambar peti emas yang memberi hadiah gold satu kali."""
        cx, cy = self._koordinat_pixel(x, y)
        self.canvas.create_rectangle(cx - 8, cy - 6, cx + 8, cy + 7, fill="#9b6b22", outline=WARNA_EMAS, width=2, tags=("chest", "c_%d_%d" % (x, y)))
        self.canvas.create_line(cx - 8, cy, cx + 8, cy, fill="#fbe79b", tags=("chest",))

    def _gambar_item(self, x, y, simbol):
        """Menggambar simbol ramuan, gulungan, perisai, atau kristal waktu."""
        cx, cy = self._koordinat_pixel(x, y)
        warna = SIMBOL_ITEM[simbol][1]
        radius = max(8, self.ukuran_tile * 0.27)
        tag = "item_%d_%d" % (x, y)
        self.canvas.create_oval(
            cx - radius, cy - radius, cx + radius, cy + radius,
            fill="#111622", outline=warna, width=2, tags=("item", tag))
        self.canvas.create_text(
            cx, cy, text=simbol, fill=warna,
            font=("Segoe UI", max(10, int(self.ukuran_tile * 0.35)), "bold"),
            tags=("item", tag))

    def _gambar_obor(self):
        """Menempatkan obor statis di dekat dinding untuk memperkuat nuansa lorong."""
        for y in range(2, self.peta.ukuran - 1, 4):
            kandidat = None
            for x in range(1, self.peta.ukuran - 1):
                if self.peta.grid[y][x] == "#":
                    continue
                if any(
                    self.peta.ambil_petak(x + dx, y + dy) == "#"
                    for dx, dy in ARAH_ORTOGONAL
                ):
                    kandidat = x
                    break
            if kandidat is None:
                continue
            cx, cy = self._koordinat_pixel(kandidat, y)
            identitas = "torch_%d_%d" % (kandidat, y)
            self.canvas.create_oval(
                cx - 8, cy - 11, cx + 8, cy + 7,
                outline="#6b3b20", width=2, tags=("torch", identitas))
            self.canvas.create_oval(
                cx - 4, cy - 6, cx + 4, cy + 3,
                fill="#ff8c42", outline=WARNA_EMAS, tags=("torch_flame", identitas))

    def _gambar_gerbang(self):
        """Menggambar gerbang besi terkunci atau cincin portal saat jalan terbuka."""
        x, y = self.peta.posisi_keluar
        cx, cy = self._koordinat_pixel(x, y)
        terbuka = self.peta.gerbang_terbuka
        warna = WARNA_HIJAU if terbuka else "#8d2534"
        self.canvas.delete("exit")
        self.canvas.create_oval(
            cx - 14, cy - 14, cx + 14, cy + 14,
            fill="#143a2a" if terbuka else "#381821",
            outline=WARNA_UNGU if terbuka else warna, width=4, tags=("exit",))
        if terbuka:
            self.canvas.create_text(cx, cy, text="✦", fill=warna, font=("Segoe UI Symbol", 17, "bold"), tags=("exit",))
        else:
            for dx in (-7, 0, 7):
                self.canvas.create_line(cx + dx, cy - 10, cx + dx, cy + 10, fill="#d3a0a8", width=2, tags=("exit",))
            self.canvas.create_line(cx - 10, cy - 4, cx + 10, cy - 4, fill="#d3a0a8", width=2, tags=("exit",))
            self.canvas.create_text(cx, cy + 2, text="🔒", fill=WARNA_TEKS, font=("Segoe UI Symbol", 8), tags=("exit",))
        self.canvas.itemconfigure("exit", state="normal")

    def _gambar_pemain(self):
        """Membuat sprite pemain yang dapat dipindah menggunakan canvas.move tanpa redraw."""
        cx, cy = self._koordinat_pixel(self.pemain.x, self.pemain.y)
        t = self.ukuran_tile
        self.canvas.delete("player")
        self.canvas.create_oval(cx - t * 0.47, cy - t * 0.47, cx + t * 0.47, cy + t * 0.47, fill="", outline="#006b81", width=2, tags=("player", "player_glow"))
        foto = self.avatar.get("P")
        if foto:
            self.canvas.create_image(cx, cy, image=foto, tags=("player",))
        else:
            self.canvas.create_oval(cx - t * 0.34, cy - t * 0.34, cx + t * 0.34, cy + t * 0.34, fill="#153c50", outline=WARNA_CYAN, width=3, tags=("player",))
            self.canvas.create_text(cx, cy, text="@", fill=WARNA_TEKS, font=("Segoe UI", max(13, int(t * 0.42)), "bold"), tags=("player",))

    def _perbarui_kabut(self):
        """Menyembunyikan atau membuka overlay kabut dan mengungkap jangkauan pemain."""
        if not hasattr(self, "canvas") or not self.peta.grid:
            return
        self.peta.tandai_terjelajah(self.pemain.x, self.pemain.y)
        if not self.kabut_aktif.get():
            self.canvas.delete("fog")
            self.tag_kabut.clear()
        else:
            for koordinat in list(self.tag_kabut):
                if koordinat in self.peta.dijelajahi:
                    self.canvas.delete(self.tag_kabut.pop(koordinat))
            for y in range(self.peta.ukuran):
                for x in range(self.peta.ukuran):
                    if (x, y) not in self.peta.dijelajahi and (x, y) not in self.tag_kabut:
                        t = self.ukuran_tile
                        identitas = self.canvas.create_rectangle(
                            self.offset_x + x * t, self.offset_y + y * t,
                            self.offset_x + (x + 1) * t,
                            self.offset_y + (y + 1) * t,
                            fill="#05070b", outline="#0b0e14", tags=("fog",))
                        self.tag_kabut[(x, y)] = identitas
            self.canvas.tag_raise("fog")
            self.canvas.tag_raise("player")
        self._gambar_minimap()

    def _gambar_gerbang_animasi(self):
        """Memperbarui kilau portal terbuka tanpa menggambar ulang lantai."""
        if self.peta.gerbang_terbuka:
            warna = random.choice((WARNA_CYAN, WARNA_HIJAU, WARNA_UNGU))
            for item_id in self.canvas.find_withtag("exit"):
                if self.canvas.type(item_id) in ("rectangle", "oval", "polygon"):
                    self.canvas.itemconfigure(item_id, outline=warna, width=random.choice((3, 4, 5)))

    def _gambar_minimap(self):
        """Menggambar peta ringkas 130 piksel dengan area eksplorasi dan posisi pemain."""
        if not self.peta.grid:
            return
        self.minimap.delete("all")
        unit = 126 / self.peta.ukuran
        for y, baris in enumerate(self.peta.grid):
            for x, simbol in enumerate(baris):
                if self.kabut_aktif.get() and (x, y) not in self.peta.dijelajahi:
                    warna = "#07090d"
                elif simbol == "#":
                    warna = "#465168"
                elif simbol == "E":
                    warna = WARNA_HIJAU if self.peta.gerbang_terbuka else WARNA_MERAH
                elif simbol in ("M", "B"):
                    warna = WARNA_EMAS if simbol == "B" else WARNA_MERAH
                else:
                    warna = "#192331"
                x1, y1 = 2 + x * unit, 2 + y * unit
                self.minimap.create_rectangle(x1, y1, x1 + unit, y1 + unit, fill=warna, outline="")
        px, py = 2 + (self.pemain.x + 0.5) * unit, 2 + (self.pemain.y + 0.5) * unit
        self.minimap.create_oval(px - 3, py - 3, px + 3, py + 3, fill=WARNA_CYAN, outline="white")

    def _tangani_tombol(self, event):
        """Menerjemahkan panah dan WASD menjadi gerakan petak ortogonal."""
        tombol = event.keysym.lower()
        arah = {
            "up": (0, -1), "w": (0, -1),
            "down": (0, 1), "s": (0, 1),
            "left": (-1, 0), "a": (-1, 0),
            "right": (1, 0), "d": (1, 0),
        }
        if tombol in arah:
            self.gerak(*arah[tombol])

    def gerak(self, dx, dy):
        """Mengolah langkah, menolak dinding, dan memicu interaksi petak tujuan."""
        if self.musuh_aktif is not None or self.pemain.hp <= 0:
            return
        nx, ny = self.pemain.x + dx, self.pemain.y + dy
        simbol = self.peta.ambil_petak(nx, ny)
        if simbol == "E" and not self.peta.gerbang_terbuka:
            self.status.set("Gerbang TERSEGEL. Kalahkan semua Monster dan Boss dahulu.")
            self._floating_text(self.pemain.x, self.pemain.y, "🔒 TERSEGEL", WARNA_MERAH)
            return
        if not self.peta.bisa_dilalui(nx, ny):
            return
        x_lama, y_lama = self.pemain.x, self.pemain.y
        if not self.peta.pindah_pemain(x_lama, y_lama, nx, ny):
            return
        self.pemain.pindah_ke(nx, ny)
        self.canvas.move("player", dx * self.ukuran_tile, dy * self.ukuran_tile)
        self.canvas.tag_raise("player")
        self._perbarui_kabut()
        if simbol in ("M", "B"):
            self._mulai_pertarungan(nx, ny, simbol)
        elif simbol == "C":
            self._ambil_peti(nx, ny)
        elif simbol in SIMBOL_ITEM:
            self._ambil_item(nx, ny, simbol)
        elif simbol == "E" and self.peta.gerbang_terbuka:
            self._selesaikan_level()
        self._perbarui_hud()

    def _ambil_peti(self, x, y):
        """Memberikan gold dari peti lalu memperbarui peta dan indikator inventaris."""
        self.pemain.gold += 12
        self.peta.buka_peti(x, y)
        self.canvas.delete("c_%d_%d" % (x, y))
        self._floating_text(x, y, "+12 GOLD", WARNA_EMAS)
        self.status.set("Peti dibuka: +12 gold. Gunakan panel Merchant untuk membeli item.")

    def _ambil_item(self, x, y, simbol):
        """Klaim hadiah peta sekali, mengonsumsi simbolnya, dan melayang teks hadiah."""
        if not self.peta.di_dalam_peta(x, y) or self.peta.grid[y][x] != simbol:
            return
        hadiah = {
            "H": ("Ramuan kesehatan", WARNA_HIJAU),
            "T": ("Gulungan petunjuk", WARNA_CYAN),
            "S": ("Perisai", WARNA_UNGU),
            "F": ("Waktu +15 detik", WARNA_CYAN),
        }
        nama, warna = hadiah[simbol]
        if simbol == "H":
            berhasil = self.pemain.pulihkan_hp()
            if berhasil:
                teks = "+1 HP"
            else:
                self.pemain.gold += 5
                teks = "HP PENUH • +5 GOLD"
        elif simbol == "T":
            self.pemain.tambah_hint()
            teks = "+1 HINT"
        elif simbol == "S":
            self.pemain.tambah_shield()
            teks = "+1 SHIELD"
        else:
            self.pemain.waktu_bonus += 15
            teks = "+15s"
        self.peta.grid[y][x] = "."
        self.canvas.delete("item_%d_%d" % (x, y))
        self._floating_text(x, y, teks, warna)
        self.status.set("%s ditemukan: %s." % (nama, teks))

    def _mulai_pertarungan(self, x, y, tipe): #Menandai lawan aktif dan memuat soal sesuai kurva tingkat level
        self.musuh_aktif = (x, y, tipe)
        self.jawaban_sudah_dipilih = False
        self._muat_potret_pertarungan(tipe)
        self.tipe_label.configure(text="BOSS" if tipe == "B" else "MONSTER")
        self.musuh_label.configure(text="Boss penjaga" if tipe == "B" else "Monster dungeon", fg=WARNA_EMAS if tipe == "B" else WARNA_MERAH)
        self._kilat_pertarungan(tipe)
        self._muat_soal()

    def _muat_potret_pertarungan(self, tipe): #Menampilkan potret musuh 72 piksel dengan bingkai sesuai tipenya
        self.potret.delete("all")
        warna = WARNA_EMAS if tipe == "B" else WARNA_MERAH
        self.potret.create_oval(4, 4, 76, 76, fill="#341823", outline=warna, width=2)
        nama = "boss" if tipe == "B" else "monster"
        foto = self._muat_avatar_bulat(nama, 72, warna)
        if foto:
            self.potret.create_image(40, 40, image=foto)
        else:
            self.potret.create_text(40, 40, text="♛" if tipe == "B" else "♟", fill=warna, font=("Segoe UI Symbol", 34))
        self.potret.create_oval(4, 4, 76, 76, outline=warna, width=2)

    def _kilat_pertarungan(self, tipe): #Memberi kilatan bingkai map sesaat tanpa menggambar ulang kanvas statis
        warna = WARNA_EMAS if tipe == "B" else WARNA_MERAH
        self.canvas.configure(highlightthickness=4, highlightbackground=warna)
        self.root.after(220, lambda: self.canvas.configure(highlightthickness=0))

    def _muat_soal(self): #Mengambil soal baru yang belum pernah tampil dan mengaktifkan hitung mundur
        self._hentikan_timer()
        self.soal_aktif = self.data.ambil_soal_unik(self.level)
        self.jawaban_sudah_dipilih = False
        if self.soal_aktif is None:
            self._reset_arena("Tidak ada soal baru tersisa untuk pemain ini.")
            messagebox.showwarning("Bank soal habis", "Tambahkan soal unik ke bank_soal.csv untuk melanjutkan.")
            self.musuh_aktif = None
            return
        soal = self.soal_aktif
        self.kartu_soal.configure(
            text="LEVEL %d • %s\n\n%s" % (self.level, soal["tingkat"], soal["pertanyaan"]),
            fg=WARNA_TEKS,
        )
        for indeks, huruf in enumerate("ABCD"):
            self.tombol_opsi[indeks].configure(
                text="%s  %s" % (huruf, soal["opsi_" + huruf.lower()]),
                state="normal",
                bg=WARNA_BORDER,
            )
        self.pembahasan.configure(text="Pilih jawaban sebelum waktu habis.", fg=WARNA_REDUP)
        self.hint_button.configure(
            state="normal" if self.pemain.hint_5050 > 0 else "disabled"
        )
        self.lanjut_button.configure(state="disabled")
        self.timer_sisa = 30 + self.pemain.waktu_bonus
        self.timer_maksimum = self.timer_sisa
        self.pemain.waktu_bonus = 0
        self._gambar_bar_timer()
        self.timer_id = self.root.after(1000, self._detak_timer)

    def _detak_timer(self): #Mengurangi timer satu detik dan menandai jawaban salah saat waktu habis
        self.timer_id = None
        if self.musuh_aktif is None or self.jawaban_sudah_dipilih:
            return
        self.timer_sisa -= 1
        self._gambar_bar_timer()
        if self.timer_sisa <= 0:
            self.jawab_soal(None)
        else:
            self.timer_id = self.root.after(1000, self._detak_timer)

    def _hentikan_timer(self): #Membatalkan callback timer yang masih menunggu saat arena ditutup
        if self.timer_id is not None:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

    def _gambar_bar_timer(self): #Merender bar mundur dengan warna merah ketika batas waktu hampir habis
        self.timer_bar.delete("all")
        lebar = max(1, self.timer_bar.winfo_width())
        rasio = max(0, min(1, self.timer_sisa / max(1, self.timer_maksimum)))
        warna = WARNA_MERAH if self.timer_sisa <= 8 else WARNA_CYAN
        self.timer_bar.create_rectangle(0, 0, lebar * rasio, 12, fill=warna, outline="")
        self.timer_var.set("Timer: %d detik" % max(0, self.timer_sisa))

    def _gambar_bar_hp(self): #Merender indikator HP sebagai bar berwarna dengan ukuran kanvas aktual
        self.hp_bar.delete("all")
        lebar = max(1, self.hp_bar.winfo_width())
        rasio = self.pemain.hp / max(1, self.pemain.max_hp)
        warna = WARNA_HIJAU if rasio > 0.45 else WARNA_MERAH
        self.hp_bar.create_rectangle(0, 0, lebar * rasio, 14, fill=warna, outline="")

    def jawab_soal(self, pilihan): #Memeriksa jawaban, menghitung hadiah atau penalti, dan menampilkan pembahasan
        if self.soal_aktif is None or self.jawaban_sudah_dipilih or self.musuh_aktif is None:
            return
        self.jawaban_sudah_dipilih = True
        self._hentikan_timer()
        kunci = self.soal_aktif["kunci"]
        benar = pilihan == kunci
        self.data.catat_soal_dijawab(self.soal_aktif["pertanyaan"])
        for indeks, huruf in enumerate("ABCD"):
            self.tombol_opsi[indeks].configure(state="disabled")
            if huruf == kunci:
                self.tombol_opsi[indeks].configure(bg="#1d6942")
            elif huruf == pilihan:
                self.tombol_opsi[indeks].configure(bg="#812b37")
        if benar:
            nilai = self.pemain.jawaban_benar(40 if self.musuh_aktif[2] == "B" else 25)
            x, y, tipe = self.musuh_aktif
            self.peta.hapus_entitas(x, y)
            self.canvas.delete("e_%d_%d" % (x, y))
            self._floating_text(x, y, "+%d  COMBO x%d!" % (nilai, self.pemain.combo), WARNA_EMAS)
            self.pembahasan.configure(text="BENAR! +%d skor, gold bertambah.\n%s" % (nilai, self.soal_aktif["pembahasan"]), fg=WARNA_HIJAU)
            self.status.set("Lawan dikalahkan. %d musuh masih tersisa." % self.peta.hitung_musuh()[2])
            self.musuh_aktif = None
            if self.peta.semua_lawan_kalah():
                self._gambar_gerbang()
                self._gambar_gerbang_animasi()
                self.status.set("Semua lawan kalah! Portal keluar kini TERBUKA.")
        else:
            hasil = self.pemain.jawaban_salah()
            if hasil == "shield":
                penalti = "Shield menyerap jawaban salah."
                warna = WARNA_CYAN
            else:
                penalti = "-1 HP."
                warna = WARNA_MERAH
            self.pembahasan.configure(
                text="SALAH%s Jawaban benar: %s.\n%s\n%s"
                % (" / WAKTU HABIS." if pilihan is None else ".", kunci, penalti, self.soal_aktif["pembahasan"]),
                fg=warna,
            )
            self._floating_text(self.pemain.x, self.pemain.y, penalti, warna)
            self.status.set("Jawaban salah. Lawan masih bertahan; lanjut untuk mencoba lagi.")
            if self.pemain.hp <= 0:
                self._game_over()
        self.lanjut_button.configure(state="normal" if self.pemain.hp > 0 else "disabled")
        self.hint_button.configure(state="disabled")
        self._perbarui_hud()
        self._gambar_minimap()

    def lanjut_pertarungan(self): #Memuat pertanyaan baru untuk lawan tersisa atau menutup arena yang telah menang
        if self.jawaban_sudah_dipilih and self.musuh_aktif is not None and self.pemain.hp > 0:
            self._muat_soal()
        elif self.musuh_aktif is None:
            self._reset_arena("Pertarungan selesai. Lanjutkan penjelajahan.")

    def gunakan_hint(self): #Menghapus dua opsi salah dan mengonsumsi satu hint dari inventaris
        if self.soal_aktif is None or self.pemain.hint_5050 <= 0 or self.jawaban_sudah_dipilih:
            return
        kunci = self.soal_aktif["kunci"]
        salah = [huruf for huruf in "ABCD" if huruf != kunci]
        for huruf in random.sample(salah, 2):
            self.tombol_opsi["ABCD".index(huruf)].configure(state="disabled", text=huruf + "  —")
        self.pemain.hint_5050 -= 1
        self.hint_button.configure(state="disabled")
        self._perbarui_hud()
        self.status.set("Hint 50:50 digunakan. Dua opsi salah dieliminasi.")

    def beli_item(self, jenis): #Menukar gold dengan HP, hint, shield, atau waktu tambahan pada soal aktif
        harga = {"hp": 8, "hint": 12, "shield": 15, "waktu": 10}
        if jenis not in harga:
            raise ValueError("Jenis item toko tidak dikenal.")
        if self.pemain.gold < harga[jenis]:
            self.status.set("Gold belum cukup untuk membeli item tersebut.")
            return
        if jenis == "hp" and self.pemain.hp >= self.pemain.max_hp:
            self.status.set("HP sudah penuh; simpan gold untuk item lain.")
            return
        if jenis == "waktu" and (self.soal_aktif is None or self.jawaban_sudah_dipilih):
            self.status.set("Waktu tambahan hanya dapat dibeli sebelum menjawab soal aktif.")
            return
        self.pemain.gold -= harga[jenis]
        if jenis == "hp":
            self.pemain.pulihkan_hp()
        elif jenis == "hint":
            self.pemain.tambah_hint()
        elif jenis == "shield":
            self.pemain.tambah_shield()
        else:
            if self.soal_aktif is not None and not self.jawaban_sudah_dipilih:
                self.timer_sisa += 15
                self.timer_maksimum += 15
            else:
                self.pemain.waktu_bonus += 15
            self._gambar_bar_timer()
        self.status.set("Item %s dibeli seharga %d gold." % (jenis, harga[jenis]))
        self._perbarui_hud()

    def _selesaikan_level(self): #Membuka level berikutnya, menyimpan progres, dan mencatat skor level tamat
        if not self.peta.gerbang_terbuka:
            self.status.set("Portal masih tersegel.")
            return
        selesai = max(self.level, self.level_terbuka - 1)
        self.level_terbuka = min(10, max(self.level_terbuka, self.level + 1))
        self.data.simpan_progres(self.pemain.nama, self.level_terbuka, self.pemain.skor, selesai)
        self.data.catat_skor(self.pemain.nama, self.level, self.pemain.skor)
        self._perbarui_pilihan_level()
        if self.level == 10:
            messagebox.showinfo("Dungeon ditaklukkan", "Hebat! Semua 10 Arcane Trials telah diselesaikan.")
            self.status.set("Seluruh dungeon ditaklukkan. Skor akhir: %d." % self.pemain.skor)
        else:
            messagebox.showinfo(
                "Level selesai",
                "Level %d selesai!\nLevel %d sekarang terbuka." % (self.level, self.level + 1),
            )
            self.status.set("Level %d terbuka. Pilih level berikutnya pada header." % (self.level + 1))
    def _game_over(self): #Menghentikan timer dan memberi pilihan memulai ulang level setelah HP habis
        self._hentikan_timer()
        self.musuh_aktif = None
        self.soal_aktif = None
        self._reset_arena("HP habis. Ulangi level untuk mencoba kembali.")
        self.status.set("GAME OVER • progres level tetap tersimpan; tekan Reset untuk mengulang.")
        messagebox.showwarning("Game Over", "HP habis. Progres yang telah tersimpan tidak hilang.")

    def _reset_arena(self, pesan): #Mengembalikan panel soal ke keadaan eksplorasi tanpa menghentikan sesi
        self._hentikan_timer()
        self.kartu_soal.configure(text=pesan, fg=WARNA_TEKS)
        self.pembahasan.configure(text="Pembahasan akan muncul setelah menjawab.", fg=WARNA_REDUP)
        self.musuh_label.configure(text="Belum ada musuh", fg=WARNA_REDUP)
        self.tipe_label.configure(text="Masuki petak M atau B", fg=WARNA_REDUP)
        self.potret.delete("all")
        for tombol in self.tombol_opsi:
            tombol.configure(text="—", state="disabled", bg=WARNA_BORDER)
        self.hint_button.configure(state="disabled")
        self.lanjut_button.configure(state="disabled")
        self.timer_sisa = 0
        self.timer_maksimum = 30
        self._gambar_bar_timer()

    def _perbarui_hud(self):
        """Menyegarkan teks skor, gold, combo, HP, inventaris, dan jumlah lawan."""
        _, _, jumlah = self.peta.hitung_musuh() if self.peta.grid else (0, 0, 0)
        self.hp_var.set("HP: %d / %d" % (self.pemain.hp, self.pemain.max_hp))
        self.score_var.set("Skor: %d" % self.pemain.skor)
        self.gold_var.set("Gold: %d" % self.pemain.gold)
        self.combo_var.set("Combo: x%d" % self.pemain.combo)
        self.items_var.set("Hint: %d  •  Shield: %d" % (self.pemain.hint_5050, self.pemain.shield))
        self.enemy_var.set("Musuh tersisa: %d" % jumlah)
        if self.soal_aktif is not None:
            aktif = self.musuh_aktif is not None and not self.jawaban_sudah_dipilih
            self.hint_button.configure(
                state="normal" if aktif and self.pemain.hint_5050 > 0 else "disabled"
            )
        self._gambar_bar_hp()

    def _floating_text(self, x, y, teks, warna): #Memunculkan angka hadiah yang naik dan memudar secara bertahap
        cx, cy = self._koordinat_pixel(x, y)
        item = self.canvas.create_text(
            cx, cy - 8, text=teks, fill=warna,
            font=("Segoe UI", 10, "bold"), tags=("float",),
        )
        self.canvas.tag_raise("float")
        self._animasikan_teks(item, 0, warna)

    def _animasikan_teks(self, item, bingkai, warna_awal): #Menggeser label hadiah ke atas lalu menghapusnya setelah enam frame
        if bingkai >= 6:
            self.canvas.delete(item)
            return
        gradasi = {
            WARNA_EMAS: (WARNA_EMAS, "#dfb83a", "#c89f38", "#aa8734", "#826d3c", WARNA_REDUP),
            WARNA_HIJAU: (WARNA_HIJAU, "#15966c", "#228362", "#36745e", "#536b61", WARNA_REDUP),
            WARNA_CYAN: (WARNA_CYAN, "#19b8c5", "#329da8", "#43868e", "#5a7378", WARNA_REDUP),
            WARNA_UNGU: (WARNA_UNGU, "#914bcd", "#8147b1", "#744e94", "#6e627b", WARNA_REDUP),
            WARNA_MERAH: (WARNA_MERAH, "#d94c53", "#bd5559", "#a26164", "#806d6e", WARNA_REDUP),
        }
        warna = gradasi.get(warna_awal, gradasi[WARNA_EMAS])[bingkai]
        self.canvas.move(item, 0, -2)
        self.canvas.itemconfigure(item, fill=warna)
        self.root.after(110, lambda: self._animasikan_teks(item, bingkai + 1, warna_awal))

    def reset_permainan(self): #Mengembalikan pemain ke Level 1 setelah konfirmasi tanpa menghapus skor CSV
        if not messagebox.askyesno("Reset permainan", "Mulai ulang eksplorasi dari Level 1? Progres tersimpan tetap ada."):
            return
        self.pemain = Player(self.nama_var.get().strip() or "Penjelajah")
        self.level_terbuka = max(1, self.data.baca_progres(self.pemain.nama)["level_terbuka"])
        self.data.reset_sesi_soal()
        self.mulai_level(1)
        self.status.set("Sesi baru dimulai. Progres permanen tetap tersimpan.")

    def popup_leaderboard(self): #Menampilkan tabel sepuluh besar pemain menggunakan ttk.Treeview
        popup = self._popup("Leaderboard • Top 15", "650x430")
        self._label(popup, "LEADERBOARD • TOP 15", WARNA_EMAS, 15, True).pack(pady=12)
        kolom = ("peringkat", "nama", "level", "skor", "waktu")
        tabel = ttk.Treeview(popup, columns=kolom, show="headings", height=14)
        judul = ("#", "Nama pemain", "Level", "Skor", "Waktu")
        lebar = (45, 170, 65, 85, 235)
        for key, label, ukuran in zip(kolom, judul, lebar):
            tabel.heading(key, text=label)
            tabel.column(key, width=ukuran, anchor="center")
        for nomor, catatan in enumerate(self.data.baca_papan_skor(15), 1):
            tabel.insert("", "end", values=(nomor,) + catatan)
        tabel.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def popup_peta_level(self): #Menampilkan 10 level dalam grid visual dan status kunci tiap level
        popup = self._popup("Peta Progres 10 Level", "650x390", WARNA_LATAR)
        self._label(popup, "PETA PROGRES • ARCANE TRIALS", WARNA_EMAS, 16, True).pack(pady=15)
        panel = tk.Frame(popup, bg=WARNA_LATAR)
        panel.pack(fill="both", expand=True, padx=16, pady=12)
        for nomor in range(1, 11):
            terbuka = nomor <= self.level_terbuka
            warna = "#173b2b" if terbuka else WARNA_PANEL
            teks = "🔓\nLEVEL %d\n%d×%d" % (nomor, LEVEL_GRID[nomor - 1], LEVEL_GRID[nomor - 1]) if terbuka else "🔒\nLEVEL %d\nTERKUNCI" % nomor
            aksi = lambda n=nomor: (popup.destroy(), self.mulai_level(n))
            tombol = self._tombol_level(panel, teks, aksi, warna, terbuka)
            tombol.grid(row=(nomor - 1) // 5, column=(nomor - 1) % 5, sticky="nsew", padx=5, pady=5)
            panel.columnconfigure((nomor - 1) % 5, weight=1)
        panel.rowconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)

    def _tombol_level(self, induk, teks, aksi, warna, terbuka):
        """Membuat kartu level yang tampilannya berubah sesuai status kunci."""
        return tk.Button(
            induk, text=teks, state="normal" if terbuka else "disabled",
            command=aksi, bg=warna, fg=WARNA_TEKS,
            disabledforeground="#647084", relief="flat", width=14, height=4,
            font=("Segoe UI", 10, "bold"))

    def popup_panduan(self): #Membuka ringkasan kontrol, syarat portal, sistem soal, item, dan file data
        popup = self._popup("Panduan MATH DUNGEON", "600x500")
        isi = """TUJUAN
Kalahkan semua Monster (M) dan Boss (B), lalu berjalan menuju gerbang E.

KONTROL
Gunakan tombol panah atau WASD untuk bergerak satu petak. Peti C memberi gold.

PERTARUNGAN
Jawab soal pilihan ganda sebelum timer habis. Soal Easy/Mudah untuk Level 1–3, \
Sedang untuk Level 4–7, dan Sulit untuk Level 8–10. Soal yang sudah dijawab tidak \
berulang untuk pemain yang sama, termasuk lintas level dan sesi.

ITEM TOKO
+1 HP (8 gold), Hint 50:50 (12 gold), Shield (15 gold), atau +15 detik (10 gold).

PROGRES
Selesaikan level untuk membuka level berikutnya. Progress.csv menyimpan level dan \
skor; leaderboard.csv menyimpan catatan penyelesaian.

FOTO
Letakkan monster.png/jpg atau boss.png/jpg di folder proyek atau assets/. \
Pillow digunakan bila tersedia; tanpa Pillow, PNG memakai Tkinter."""
        self._label(
            popup, isi, justify="left", anchor="nw", wraplength=550,
            padx=20, pady=20).pack(fill="both", expand=True)

    def tutup(self): #Menghentikan callback waktu aktif sebelum aplikasi ditutup
        self._hentikan_timer()
        self.root.destroy()


def main(): #Membuat jendela Tk utama dan menjalankan event loop aplikasi
    root = tk.Tk()
    try:
        aplikasi = GameApp(root)
    except (OSError, ValueError, csv.Error) as kesalahan:
        root.withdraw()
        messagebox.showerror("Gagal memulai", str(kesalahan))
        root.destroy()
        return
    root.protocol("WM_DELETE_WINDOW", aplikasi.tutup)
    root.mainloop()


if __name__ == "__main__":
    main()

r"""03_mazda.py – uruchamianie programu MaZda 4.x z Pythona (Windows): makra, opcje, postęp, diagnostyka.

Sterowanie odbywa się komunikatami Windows (WM_COMMAND, WM_SETTEXT, BM_CLICK) przez ctypes – bez myszy
i klawiatury, bez dodatkowych pakietów; działa też przy zablokowanym ekranie (nie działa wtedy tylko zrzut).

Tryby:
  python 03_mazda.py znajdz                    – szuka MaZda.exe, zapisuje ścieżkę w mazda/sciezka_mazda.txt
  python 03_mazda.py okna                      – uruchamia MaZda, zapisuje okna, menu i zrzut ekranu (diagnostyka)
  python 03_mazda.py opcje-domyslne            – Analysis → Save options… → mazda/opcje_domyslne.ini
  python 03_mazda.py test [--zbior A]          – makro testowe (3 obrazy) + analiza raportów + cechy wzorcowe
  python 03_mazda.py uruchom [--zbior A] [--partia 250] [--max-partii N]
                                               – wszystkie brakujące .par, partiami, z wznawianiem
  python 03_mazda.py makro PLIK.txt [--limit 600] – dowolne makro (File → Run macro…), czekanie na koniec
  python 03_mazda.py postep [--zbior A]        – liczba gotowych raportów .par
  python 03_mazda.py pokaz [--zbior A]         – MaZda z wczytanym kadrem po analizie: zrzut okna programu
                                                 i okna raportu do sprawozdania (sprawozdanie/rysunki/mazda_*.png)
  python 03_mazda.py zrzut                     – zrzut ekranu do qc/zrzuty/
Ścieżka do MaZda.exe: zmienna MAZDA_EXE albo plik mazda/sciezka_mazda.txt (tworzy go tryb `znajdz`).
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import makra as M
import wspolne as W

LOG = W.QC / "mazda_log.csv"
ZRZUTY = W.QC / "zrzuty"

# ======================================================================================= warstwa Windows (ctypes)
WM_COMMAND, WM_SETTEXT, WM_GETTEXT, WM_GETTEXTLENGTH, WM_CLOSE, BM_CLICK = 0x0111, 0x000C, 0x000D, 0x000E, 0x0010, 0x00F5
MF_BYPOSITION, SMTO_ABORTIFHUNG = 0x0400, 0x0002
IDOK, IDCANCEL, IDYES, IDNO = 1, 2, 6, 7
KLASY_KOMUNIKATOW = ("#32770", "TMessageForm")

if os.name == "nt":
    from ctypes import wintypes as _wt

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _ENUM = ctypes.WINFUNCTYPE(_wt.BOOL, _wt.HWND, _wt.LPARAM)
    for _n, _a, _r in [
        ("EnumWindows", [_ENUM, _wt.LPARAM], _wt.BOOL),
        ("EnumChildWindows", [_wt.HWND, _ENUM, _wt.LPARAM], _wt.BOOL),
        ("GetWindowThreadProcessId", [_wt.HWND, ctypes.POINTER(_wt.DWORD)], _wt.DWORD),
        ("IsWindowVisible", [_wt.HWND], _wt.BOOL),
        ("IsWindow", [_wt.HWND], _wt.BOOL),
        ("GetClassNameW", [_wt.HWND, _wt.LPWSTR, ctypes.c_int], ctypes.c_int),
        ("GetWindowTextW", [_wt.HWND, _wt.LPWSTR, ctypes.c_int], ctypes.c_int),
        ("GetMenu", [_wt.HWND], _wt.HMENU),
        ("GetMenuItemCount", [_wt.HMENU], ctypes.c_int),
        ("GetMenuStringW", [_wt.HMENU, _wt.UINT, _wt.LPWSTR, ctypes.c_int, _wt.UINT], ctypes.c_int),
        ("GetMenuItemID", [_wt.HMENU, ctypes.c_int], _wt.UINT),
        ("GetSubMenu", [_wt.HMENU, ctypes.c_int], _wt.HMENU),
        ("PostMessageW", [_wt.HWND, _wt.UINT, _wt.WPARAM, _wt.LPARAM], _wt.BOOL),
        ("SendMessageTimeoutW", [_wt.HWND, _wt.UINT, _wt.WPARAM, _wt.LPARAM, _wt.UINT, _wt.UINT,
                                 ctypes.POINTER(ctypes.c_size_t)], ctypes.c_size_t),
        ("GetDlgItem", [_wt.HWND, ctypes.c_int], _wt.HWND),
        ("GetDlgCtrlID", [_wt.HWND], ctypes.c_int),
        ("GetParent", [_wt.HWND], _wt.HWND),
        ("GetWindowRect", [_wt.HWND, ctypes.POINTER(_wt.RECT)], _wt.BOOL),
    ]:
        _f = getattr(_u32, _n)
        _f.argtypes, _f.restype = _a, _r
    try:   # współrzędne okien w pikselach fizycznych (zgodne ze zrzutem ekranu przy skalowaniu 125–150%)
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            _u32.SetProcessDPIAware()
        except Exception:
            pass


def _wymagaj_windows():
    if os.name != "nt":
        raise SystemExit("Ten tryb działa tylko w systemie Windows (MaZda 4.x jest programem dla Windows).")


def okna_procesu(pid: int, tylko_widoczne: bool = True) -> list[int]:
    wynik = []

    def cb(h, _):
        p = _wt.DWORD()
        _u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and (not tylko_widoczne or _u32.IsWindowVisible(h)):
            wynik.append(h)
        return True

    _u32.EnumWindows(_ENUM(cb), 0)
    return wynik


def dzieci(h: int) -> list[int]:
    wynik = []

    def cb(c, _):
        wynik.append(c)
        return True

    _u32.EnumChildWindows(h, _ENUM(cb), 0)
    return wynik


def klasa(h: int) -> str:
    b = ctypes.create_unicode_buffer(256)
    _u32.GetClassNameW(h, b, 256)
    return b.value


def tytul(h: int) -> str:
    b = ctypes.create_unicode_buffer(512)
    _u32.GetWindowTextW(h, b, 512)
    return b.value


def _wyslij(h: int, msg: int, w: int = 0, l: int = 0, limit_ms: int = 5000) -> int:
    wynik = ctypes.c_size_t()
    _u32.SendMessageTimeoutW(h, msg, w, l, SMTO_ABORTIFHUNG, limit_ms, ctypes.byref(wynik))
    return wynik.value


def tekst_kontrolki(h: int) -> str:
    """Tekst kontrolki z innego procesu (WM_GETTEXT jest przenoszony między procesami przez system)."""
    n = _wyslij(h, WM_GETTEXTLENGTH)
    b = ctypes.create_unicode_buffer(max(int(n), 0) + 2)
    _wyslij(h, WM_GETTEXT, len(b), ctypes.addressof(b))
    return b.value


def ustaw_tekst(h: int, tekst: str) -> None:
    b = ctypes.create_unicode_buffer(tekst)
    _wyslij(h, WM_SETTEXT, 0, ctypes.addressof(b))


def _norm(t: str) -> str:
    t = t.split("\t")[0].replace("&", "").replace("…", "").replace("...", "")
    return re.sub(r"\s+", " ", t).strip().lower()


def drzewo_menu(hmenu: int, poziom: int = 0) -> list[tuple[int, str, int]]:
    """[(poziom, tekst, id)] – id = -1 dla podmenu."""
    out = []
    for i in range(max(_u32.GetMenuItemCount(hmenu), 0)):
        b = ctypes.create_unicode_buffer(256)
        _u32.GetMenuStringW(hmenu, i, b, 256, MF_BYPOSITION)
        sub = _u32.GetSubMenu(hmenu, i)
        ident = -1 if sub else int(_u32.GetMenuItemID(hmenu, i))
        out.append((poziom, b.value, ident))
        if sub:
            out += drzewo_menu(sub, poziom + 1)
    return out


def id_pozycji_menu(hwnd: int, sciezka: list[str]) -> int:
    hmenu = _u32.GetMenu(hwnd)
    if not hmenu:
        raise RuntimeError("Okno nie ma menu")
    for j, szukany in enumerate(sciezka):
        cel = _norm(szukany)
        n = _u32.GetMenuItemCount(hmenu)
        znaleziono = None
        teksty = []
        for i in range(n):
            b = ctypes.create_unicode_buffer(256)
            _u32.GetMenuStringW(hmenu, i, b, 256, MF_BYPOSITION)
            teksty.append(b.value)
            if _norm(b.value).startswith(cel):
                znaleziono = i
                break
        if znaleziono is None:
            raise RuntimeError(f"Nie znaleziono pozycji menu „{szukany}” wśród {teksty} "
                               "(uruchom `python 03_mazda.py okna` i sprawdź qc/mazda_okna.txt)")
        if j < len(sciezka) - 1:
            hmenu = _u32.GetSubMenu(hmenu, znaleziono)
        else:
            return int(_u32.GetMenuItemID(hmenu, znaleziono))
    raise RuntimeError("pusta ścieżka menu")


def zrzut_ekranu(nazwa: str, okno: int | None = None) -> Path | None:
    """Zrzut całego ekranu albo (okno=uchwyt) tylko prostokąta okna; qc/zrzuty/RRRRMMDD_GGMMSS_nazwa.png."""
    try:
        from PIL import ImageGrab
        ZRZUTY.mkdir(parents=True, exist_ok=True)
        p = ZRZUTY / f"{datetime.now():%Y%m%d_%H%M%S}_{nazwa}.png"
        if okno:
            r = _wt.RECT()
            _u32.GetWindowRect(okno, ctypes.byref(r))
            ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True).save(p)
        else:
            ImageGrab.grab(all_screens=True).save(p)
        return p
    except Exception as e:  # ekran zablokowany, brak pulpitu itp.
        print(f"  (zrzut ekranu niemożliwy: {e})")
        return None


# ======================================================================================= sesja programu MaZda
def sciezka_mazda() -> Path:
    if os.environ.get("MAZDA_EXE"):
        p = Path(os.environ["MAZDA_EXE"])
    elif W.PLIK_SCIEZKI_MAZDA.exists():
        p = Path(W.PLIK_SCIEZKI_MAZDA.read_text(encoding="utf-8").strip())
    else:
        raise SystemExit("Nie wskazano MaZda.exe – uruchom `python 03_mazda.py znajdz` albo ustaw MAZDA_EXE.")
    if not p.exists():
        raise SystemExit(f"Nie istnieje: {p}")
    return p


class Sesja:
    """Jeden proces MaZda.exe sterowany komunikatami Windows."""

    def __init__(self, exe: Path | None = None):
        _wymagaj_windows()
        self.exe = Path(exe or sciezka_mazda())
        self.proc = subprocess.Popen([str(self.exe)], cwd=str(self.exe.parent))
        self.pid = self.proc.pid
        self.h = None
        self.obsluzone: set[int] = set()

    # --- stan
    def zyje(self) -> bool:
        return self.proc.poll() is None

    def zabij(self) -> None:
        if self.zyje():
            self.proc.kill()
            try:
                self.proc.wait(10)
            except Exception:
                pass

    def komunikaty(self) -> list[int]:
        """Widoczne okna dialogowe/komunikaty procesu (bez głównego okna)."""
        return [h for h in okna_procesu(self.pid) if h != self.h and klasa(h) in KLASY_KOMUNIKATOW]

    def opis_okna(self, h: int) -> str:
        teksty = [tekst_kontrolki(c) for c in dzieci(h) if klasa(c) in ("Static", "TLabel", "TMemo", "Edit")]
        return f"[{klasa(h)}] {tytul(h)}: " + " | ".join(t for t in teksty if t.strip())

    # --- start
    def zamknij_zbedne(self) -> None:
        """Zamyka ekran powitalny (TForm1, zasób PMS_INTRO) i komunikaty (np. przy pierwszym uruchomieniu)."""
        for h in okna_procesu(self.pid):
            if h == self.h or h in self.obsluzone:
                continue
            k = klasa(h)
            if k in KLASY_KOMUNIKATOW:
                self.obsluzone.add(h)
                print("  komunikat MaZda (zamykam):", self.opis_okna(h))
                self.nacisnij(h, (IDOK, IDYES))
            elif k == "TForm1" and not _u32.GetMenu(h):
                _u32.PostMessageW(h, WM_CLOSE, 0, 0)
        time.sleep(0.3)

    def start(self) -> None:
        t0 = time.time()
        while time.time() - t0 < W.LIMIT_STARTU_S:
            if not self.zyje():
                raise RuntimeError("MaZda zakończyła działanie zaraz po starcie")
            for h in okna_procesu(self.pid):
                if _u32.GetMenu(h):
                    self.h = h
                    break
            if self.h:
                break
            if time.time() - t0 > 5:
                self.zamknij_zbedne()       # komunikat modalny przed pokazaniem głównego okna
            time.sleep(0.5)
        if not self.h:
            zrzut_ekranu("brak_okna_mazda")
            raise RuntimeError(f"Nie pojawiło się główne okno MaZda w {W.LIMIT_STARTU_S} s")
        time.sleep(2.0)
        self.zamknij_zbedne()

    # --- akcje
    def menu(self, sciezka: list[str]) -> None:
        ident = id_pozycji_menu(self.h, sciezka)
        _u32.PostMessageW(self.h, WM_COMMAND, ident & 0xFFFF, 0)

    def czekaj_na_dialog(self, przed: set[int], limit_s: float = 30) -> int:
        t0 = time.time()
        while time.time() - t0 < limit_s:
            nowe = [h for h in self.komunikaty() if h not in przed]
            if nowe:
                time.sleep(0.3)
                return nowe[0]
            time.sleep(0.2)
        zrzut_ekranu("brak_dialogu")
        raise RuntimeError("Nie pojawiło się okno dialogowe (wyboru pliku)")

    def wpisz_nazwe_pliku(self, dlg: int, sciezka: str) -> None:
        """Pole „Nazwa pliku” okna Otwórz/Zapisz (cmb13 = 0x47C z polem Edit albo edt1 = 0x480)."""
        cel = None
        cmb = _u32.GetDlgItem(dlg, 0x47C)
        if cmb:
            if klasa(cmb) == "Edit":
                cel = cmb
            else:
                for c in dzieci(cmb):
                    if klasa(c) == "Edit":
                        cel = c
                        break
        if not cel:
            cel = _u32.GetDlgItem(dlg, 0x480) or None
        if not cel:
            edity = [c for c in dzieci(dlg) if klasa(c) == "Edit" and _u32.IsWindowVisible(c)]
            cel = edity[0] if edity else None
        if not cel:
            zrzut_ekranu("brak_pola_nazwy")
            opis = self.opis_okna(dlg)
            self.nacisnij(dlg, (IDOK, IDYES))
            raise RuntimeError(f"Nowe okno nie jest oknem wyboru pliku (brak pola nazwy): {opis}")
        ustaw_tekst(cel, sciezka)
        if cmb and cmb != cel:
            ustaw_tekst(cmb, sciezka)
        time.sleep(0.2)
        if tekst_kontrolki(cel).strip().lower() != sciezka.strip().lower():
            print(f"  UWAGA: pole nazwy pliku zawiera {tekst_kontrolki(cel)!r} zamiast {sciezka!r}")

    def nacisnij(self, dlg: int, przyciski=(IDOK,)) -> None:
        """Zatwierdzenie okna: WM_COMMAND(id przycisku, BN_CLICKED) do okna dialogowego – nie wymaga aktywacji."""
        if klasa(dlg) == "#32770":
            for ident in przyciski:
                b = _u32.GetDlgItem(dlg, ident)
                if b:
                    _u32.PostMessageW(dlg, WM_COMMAND, ident, b)
                    return
            _u32.PostMessageW(dlg, WM_COMMAND, przyciski[0], 0)
            return
        # okno komunikatu VCL (TMessageForm): przycisk OK/Tak/Yes, inaczej zamknięcie
        for c in dzieci(dlg):
            if klasa(c) in ("TButton", "Button") and _norm(tekst_kontrolki(c)) in ("ok", "yes", "tak", "да"):
                _wyslij(c, BM_CLICK)
                return
        _u32.PostMessageW(dlg, WM_CLOSE, 0, 0)

    def otworz_plik_przez_menu(self, sciezka_menu: list[str], plik: Path) -> None:
        dlg = None
        for proba in range(1, 4):           # okno powitalne/komunikat może przechwycić pierwsze polecenie menu
            self.zamknij_zbedne()
            przed = set(self.komunikaty())
            self.menu(sciezka_menu)
            try:
                dlg = self.czekaj_na_dialog(przed, limit_s=15)
                break
            except RuntimeError:
                if proba == 3:
                    raise
                print(f"  brak okna wyboru pliku po „{' → '.join(sciezka_menu)}” – ponawiam ({proba}/3)")
        self.wpisz_nazwe_pliku(dlg, str(Path(plik).resolve()))
        self.nacisnij(dlg, (IDOK,))
        t0 = time.time()
        while _u32.IsWindow(dlg) and _u32.IsWindowVisible(dlg) and time.time() - t0 < 15:
            time.sleep(0.2)
        if _u32.IsWindow(dlg) and _u32.IsWindowVisible(dlg):
            zrzut_ekranu("dialog_nie_zamkniety")
            raise RuntimeError("Okno wyboru pliku nie zamknęło się (sprawdź zrzut w qc/zrzuty/)")

    def uruchom_makro(self, makro: Path) -> None:
        self.otworz_plik_przez_menu(["File", "Run macro"], makro)

    def zapisz_opcje(self, plik: Path) -> None:
        if plik.exists():
            plik.unlink()
        self.otworz_plik_przez_menu(["Analysis", "Save options"], plik)


# ======================================================================================= partia (jedno makro)
def _loguj(wiersz: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    nowy = not LOG.exists()
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(wiersz))
        if nowy:
            w.writeheader()
        w.writerow(wiersz)


def wykonaj_makro(makro: Path, oczekiwane: list[Path], limit_bez_postepu: float = W.LIMIT_BEZ_POSTEPU_S,
                  fabryka=None, opis: str = "") -> dict:
    """Uruchamia MaZda, makro (File → Run macro…), czeka na Exit; pilnuje postępu i komunikatów."""
    fabryka = fabryka or Sesja
    s = fabryka()
    t0 = time.time()
    komunikaty: list[str] = []
    status = "ok"
    try:
        s.start()
        s.uruchom_makro(makro)
        ostatni, gotowe_prev = time.time(), -1
        while True:
            time.sleep(1.0)
            gotowe = sum(1 for p in oczekiwane if p.exists())
            if gotowe != gotowe_prev:
                if gotowe_prev >= 0 and gotowe > gotowe_prev:
                    ostatni = time.time()
                gotowe_prev = gotowe
                if oczekiwane:
                    tempo = (time.time() - t0) / max(gotowe, 1)
                    print(f"\r  {opis} {gotowe}/{len(oczekiwane)}  ({tempo:.1f} s/obraz)   ", end="", flush=True)
            for h in s.komunikaty():
                if h in s.obsluzone:
                    continue
                s.obsluzone.add(h)
                txt = s.opis_okna(h)
                komunikaty.append(txt)
                zrzut_ekranu("komunikat")
                print(f"\n  KOMUNIKAT MaZda: {txt}")
                if "overwrit" in txt.lower():
                    s.nacisnij(h, (IDOK, IDYES))
                else:
                    s.nacisnij(h, (IDOK, IDYES))
                    status = "komunikat"
            if not s.zyje():
                break
            if oczekiwane and gotowe == len(oczekiwane) and time.time() - ostatni > 30:
                status = "brak_exit"          # wszystko zapisane, a program nie kończy pracy
                break
            if time.time() - ostatni > limit_bez_postepu:
                status = "zawieszenie"
                zrzut_ekranu("zawieszenie")
                break
    except Exception as e:
        status = f"blad: {e}"
        print(f"\n  BŁĄD: {e}")
    finally:
        s.zabij()
    print()
    gotowe = sum(1 for p in oczekiwane if p.exists())
    return dict(status=status, gotowe=gotowe, oczekiwane=len(oczekiwane), czas_s=round(time.time() - t0, 1),
                komunikaty=komunikaty)


# ======================================================================================= tryby
def tryb_znajdz() -> None:
    home = Path.home()
    miejsca = [(W.ROOT, 3), (W.ROOT.parent, 3), (home / "Desktop", 4), (home / "Pulpit", 4),
               (home / "Downloads", 4), (home / "Pobrane", 4), (home / "Documents", 4),
               (home / "OneDrive", 5), (Path("C:/MaZda"), 2), (Path("C:/Program Files"), 3),
               (Path("C:/Program Files (x86)"), 3), (Path("C:/"), 2), (Path("D:/"), 3)]
    if os.environ.get("MAZDA_DIR"):
        miejsca.insert(0, (Path(os.environ["MAZDA_DIR"]), 4))
    pomijane = {"windows", "$recycle.bin", "appdata", "programdata", "node_modules", ".git", ".venv",
                "system volume information", "zbiory", "dane", "qc"}
    znalezione, archiwa = [], []
    for start, glebokosc in miejsca:
        if not start.exists():
            continue
        baza = len(start.parts)
        for kat, podkat, pliki in os.walk(start):
            if len(Path(kat).parts) - baza >= glebokosc:
                podkat[:] = []
            podkat[:] = [d for d in podkat if d.lower() not in pomijane]
            for f in pliki:
                fl = f.lower()
                if fl == "mazda.exe":
                    znalezione.append(Path(kat) / f)
                elif fl.startswith("mazda") and fl.endswith(".zip"):
                    archiwa.append(Path(kat) / f)
    znalezione = sorted(set(znalezione), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in znalezione:
        print("  MaZda.exe:", p, f"({p.stat().st_size} B, {datetime.fromtimestamp(p.stat().st_mtime):%Y-%m-%d})")
    for p in sorted(set(archiwa)):
        print("  archiwum:", p)
    if not znalezione:
        raise SystemExit("Nie znaleziono MaZda.exe – patrz ZADANIE_LAB3.md p. 4.3 (pobranie pakietu MaZda 4.6).")
    W.PLIK_SCIEZKI_MAZDA.parent.mkdir(parents=True, exist_ok=True)
    W.PLIK_SCIEZKI_MAZDA.write_text(str(znalezione[0]), encoding="utf-8")
    print(f"Zapisano: {W.PLIK_SCIEZKI_MAZDA} → {znalezione[0]}")


def tryb_okna() -> None:
    s = Sesja()
    try:
        s.start()
        time.sleep(1.0)
        w = [f"MaZda: {s.exe}", f"PID {s.pid}", "", "Okna procesu (widoczne i ukryte):"]
        for h in okna_procesu(s.pid, tylko_widoczne=False):
            r = _wt.RECT()
            _u32.GetWindowRect(h, ctypes.byref(r))
            w.append(f"  {h:#x} [{klasa(h)}] „{tytul(h)}” widoczne={bool(_u32.IsWindowVisible(h))} "
                     f"({r.left},{r.top})-({r.right},{r.bottom}) menu={bool(_u32.GetMenu(h))}")
        w += ["", "Menu głównego okna (poziom, tekst, id):"]
        w += [f"  {'  ' * p}{t!r} id={i}" for p, t, i in drzewo_menu(_u32.GetMenu(s.h))]
        p = W.QC / "mazda_okna.txt"
        W.zapisz_txt(p, "\n".join(w) + "\n")
        print("\n".join(w))
        z = zrzut_ekranu("okna")
        print(f"\nZapisano {p}" + (f" i zrzut {z}" if z else ""))
    finally:
        s.zabij()


def tryb_opcje_domyslne() -> None:
    s = Sesja()
    try:
        s.start()
        s.zapisz_opcje(W.PLIK_OPCJI_DOMYSLNYCH)
        t0 = time.time()
        while not W.PLIK_OPCJI_DOMYSLNYCH.exists() and time.time() - t0 < 15:
            time.sleep(0.3)
        for h in s.komunikaty():
            print("  komunikat:", s.opis_okna(h))
    finally:
        time.sleep(0.5)
        s.zabij()
    if not W.PLIK_OPCJI_DOMYSLNYCH.exists():
        raise SystemExit("Nie powstał plik opcji – sprawdź zrzuty w qc/zrzuty/ i `python 03_mazda.py okna`.")
    print(f"Zapisano opcje domyślne: {W.PLIK_OPCJI_DOMYSLNYCH}\n")
    print(W.PLIK_OPCJI_DOMYSLNYCH.read_text(encoding="cp1250", errors="replace"))


def _przenies_niepoprawne(niepop: dict) -> None:
    if not niepop:
        return
    cel = W.QC / "par_niepoprawne" / f"{datetime.now():%Y%m%d_%H%M%S}"
    cel.mkdir(parents=True, exist_ok=True)
    for p, powod in niepop.items():
        p = Path(p)
        if p.exists():
            shutil.move(str(p), str(cel / f"{p.parent.name}__{p.name}"))
        print(f"  przeniesiono niepoprawny raport ({powod}): {p.name} → {cel}")


def tryb_test(kod: str, fabryka=None) -> None:
    import numpy as np
    zad = M.przygotuj_test(kod)
    opcje = M.opcje_do_makra()
    makro = M.zapisz_makro(W.MAKRA / "test.txt", M.tresc_makra(zad, opcje, opis=f"TEST – {len(zad)} obrazów"))
    print(f"Makro testowe: {makro} (opcje: {opcje.name if opcje else 'bieżące w programie'})")
    wyn = wykonaj_makro(makro, [z["par"] for z in zad], fabryka=fabryka, opis="test")
    print(f"Status: {wyn['status']}, raporty {wyn['gotowe']}/{wyn['oczekiwane']}, czas {wyn['czas_s']} s")
    if wyn["gotowe"] < len(zad):
        raise SystemExit("Test nieudany – sprawdź komunikaty powyżej i zrzuty w qc/zrzuty/.")
    leg = W.czytaj_csv(W.plik_legendy(kod)).set_index(["klasa", "nr"])
    raport, listy = [], []
    for z in zad:
        r = W.czytaj_par(z["par"])
        listy.append(list(r["cechy"]))
        grupy = {}
        for n in r["cechy"]:
            grupy[W.grupa_cechy(n)] = grupy.get(W.grupa_cechy(n), 0) + 1
        l = leg.loc[(z["klasa"], z["nr"])]
        mean = r["cechy"].get("Mean")
        raport.append(dict(plik=str(z["par"].relative_to(W.ROOT)), bok_px=z["bok"], cech=len(r["cechy"]),
                           grupy=grupy, kolumny_roi=r["kolumny_roi"], duplikaty=r["duplikaty"],
                           nieskonczone=[n for n, v in r["cechy"].items() if not np.isfinite(v)],
                           mean_par=mean, mean_bmp=float(l["jasnosc_srednia"]),
                           roznica_mean=None if mean is None else round(mean - float(l["jasnosc_srednia"]), 6),
                           naglowek=r["naglowek"], nierozpoznane=r["nierozpoznane"][:15]))
    for x in raport:
        print(f"\n== {x['plik']}  ({x['bok_px']} px): {x['cech']} cech, kolumn ROI: {x['kolumny_roi']}")
        print("   grupy:", x["grupy"], "| oczekiwane:", W.OCZEKIWANE_GRUPY)
        print("   Mean z .par:", x["mean_par"], " średnia jasności BMP:", x["mean_bmp"], " różnica:", x["roznica_mean"])
        if x["nieskonczone"]:
            print("   NIESKOŃCZONE/NaN:", x["nieskonczone"][:10])
        if x["duplikaty"]:
            print("   DUPLIKATY nazw:", x["duplikaty"][:10])
        print("   nagłówek:", {k: v for k, v in list(x["naglowek"].items())[:14]})
        if x["nierozpoznane"]:
            print("   wiersze nierozpoznane (pierwsze):", x["nierozpoznane"][:5])
    najdluzsza = max(listy, key=len)
    zgodne = all(W.lista_cech_zgodna(l, najdluzsza) for l in listy)
    W.zapisz_json(W.QC / "test_mazda.json", dict(status=wyn, raporty=raport, listy_cech_zgodne=zgodne,
                                                  czas_na_obraz_s=round(wyn["czas_s"] / len(zad), 2)))
    if zgodne and najdluzsza:
        W.zapisz_txt(W.PLIK_CECH_WZORCOWYCH, "\n".join(najdluzsza) + "\n")
        print(f"\nLista cech ({len(najdluzsza)}) zapisana jako wzorcowa: {W.PLIK_CECH_WZORCOWYCH}"
              f"  (skale falkowe w raportach: {sorted({W.skale_falkowe(l) for l in listy})})")
    else:
        print("\nUWAGA: listy cech w raportach testowych różnią się – sprawdź opcje i parser (wspolne.czytaj_par).")
    print(f"Podsumowanie testu: {W.QC / 'test_mazda.json'}")
    print(f"Miniatura struktury do próby skryptu prowadzącego: {M.KATALOG_TESTU} (klasaK/N.bmp + klasaK-par/klasaK-N.par)")


PLIK_POMINIETYCH = W.QC / "mazda_pominiete.csv"


def tryb_uruchom(kod: str, partia: int, max_partii: int | None, limit: float = W.LIMIT_BEZ_POSTEPU_S,
                 fabryka=None) -> None:
    wz = W.cechy_wzorcowe()
    if wz is None:
        raise SystemExit("Brak mazda/cechy_wzorcowe.txt – najpierw `python 03_mazda.py test` (ZADANIE p. 6).")
    # komputer nie zaśnie i ekran nie zgaśnie w trakcie przebiegu (tylko na czas działania tego procesu; ustawienia
    # systemu bez zmian). ES_DISPLAY_REQUIRED jest konieczne na laptopach z Modern Standby: zgaszony ekran = uśpienie
    # aplikacji (26.10 dwa „zawieszenia” MaZda przy czarnym ekranie – DECYZJE.md, wznowienie 08.11).
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)  # CONTINUOUS|SYSTEM|DISPLAY
    opcje = M.opcje_do_makra()
    nr = 0
    proby: dict[tuple, int] = {}
    pominiete: dict[tuple, str] = {}
    t_start = time.time()
    while True:
        brak, niepop = M.brakujace(kod)
        _przenies_niepoprawne(niepop)
        brak = [z for z in brak if (z["klasa"], z["nr"]) not in pominiete]
        if not brak or (max_partii is not None and nr >= max_partii):
            break
        nr += 1
        part = brak[:partia]
        makro = M.zapisz_makro(W.MAKRA / f"{kod}_auto_{nr:03d}.txt",
                               M.tresc_makra(part, opcje, opis=f"zbiór {kod}, partia automatyczna {nr}"))
        print(f"Partia {nr}: {len(part)} obrazów (pozostało {len(brak)}), makro {makro.name}")
        wyn = wykonaj_makro(makro, [z["par"] for z in part], limit_bez_postepu=limit, fabryka=fabryka,
                            opis=f"partia {nr}")
        poprawne = sum(1 for z in part if M.par_poprawny(z["par"], wz)[0])
        _loguj(dict(czas=f"{datetime.now():%Y-%m-%d %H:%M:%S}", zbior=kod, partia=nr, makro=makro.name,
                    obrazy=len(part), zapisane=wyn["gotowe"], poprawne=poprawne, status=wyn["status"],
                    czas_s=wyn["czas_s"], s_na_obraz=round(wyn["czas_s"] / max(len(part), 1), 2),
                    komunikaty=" || ".join(wyn["komunikaty"])[:500]))
        print(f"  → status {wyn['status']}, poprawne {poprawne}/{len(part)}, {wyn['czas_s']} s")
        if poprawne == 0:
            if wyn["status"].startswith("blad"):
                raise SystemExit("Błąd sterowania programem MaZda (nie dotyczy konkretnego obrazu) – STOP. "
                                 "Uruchom `python 03_mazda.py okna`, obejrzyj qc/zrzuty/ i qc/mazda_okna.txt.")
            klucz = (part[0]["klasa"], part[0]["nr"])
            proby[klucz] = proby.get(klucz, 0) + 1
            if proby[klucz] >= 2:
                pominiete[klucz] = f"{wyn['status']}; {' || '.join(wyn['komunikaty'])[:300]}"
                print(f"  Obraz klasa {klucz[0]} nr {klucz[1]} pominięty po 2 nieudanych próbach.")
                with open(PLIK_POMINIETYCH, "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["klasa", "nr", "powod"])
                    w.writerows([[k, n, p] for (k, n), p in pominiete.items()])
                if len(pominiete) > 5:
                    raise SystemExit(f"Ponad 5 obrazów nie daje się przeanalizować ({PLIK_POMINIETYCH}) – STOP.")
    brak, _ = M.brakujace(kod)
    wszystkie = len(M.zadania(kod))
    print(f"Gotowe raporty: {wszystkie - len(brak)}/{wszystkie} (czas łączny {time.time() - t_start:.0f} s)")
    if pominiete:
        print(f"Pominięte obrazy: {len(pominiete)} – szczegóły w {PLIK_POMINIETYCH} (opisz w DECYZJE.md).")
    if brak and len(brak) > len(pominiete):
        print(f"Brakuje {len(brak)} – uruchom ponownie `python 03_mazda.py uruchom --zbior {kod}`.")


def tryb_pokaz(kod: str) -> None:
    """Zrzuty do sprawozdania: okno MaZda z kadrem (ROI = cały obraz) i okno raportu po analizie."""
    leg = W.czytaj_csv(W.plik_legendy(kod)).sort_values("szer_px").reset_index(drop=True)
    r = leg.iloc[len(leg) // 2]
    bmp = W.katalog_zbioru(kod) / r.plik_bmp
    opcje = M.opcje_do_makra()
    tresc = "// pokaz - kadr do zrzutu ekranu (bez zapisu i bez Exit)\n"
    if opcje:
        tresc += f"LoadOptions {W.sciezka_w_makrze(opcje)}\n"
    tresc += f"LoadImage {W.sciezka_w_makrze(bmp)}\nRunAnalysis\n"
    makro = M.zapisz_makro(W.MAKRA / "pokaz.txt", tresc)
    s = Sesja()
    zrzuty = []
    try:
        s.start()
        s.uruchom_makro(makro)
        time.sleep(10)
        for h in s.komunikaty():
            print("  komunikat:", s.opis_okna(h))
        zrzuty.append(("mazda_okno.png", zrzut_ekranu("mazda_okno", okno=s.h)))
        try:
            def okna_raportu():
                return [h for h in okna_procesu(s.pid) if h != s.h and
                        ("report" in tytul(h).lower() or "report" in klasa(h).lower())]
            if not okna_raportu():                 # View → Report pokazuje okno raportu (Ctrl+R)
                s.menu(["View", "Report"])
                time.sleep(2.5)
            raport = okna_raportu()
            zrzuty.append(("mazda_raport.png", zrzut_ekranu("mazda_raport", okno=raport[0] if raport else None)))
        except Exception as e:
            print("  (okno raportu: ", e, ")")
    finally:
        s.zabij()
    W.RYSUNKI.mkdir(parents=True, exist_ok=True)
    for nazwa, p in zrzuty:
        if p:
            shutil.copy2(p, W.RYSUNKI / nazwa)
            print(f"  {p} → {W.RYSUNKI / nazwa}")
    print(f"Kadr: {r.plik_bmp} ({int(r.szer_px)} px). Obejrzyj zrzuty (Read) – jeśli nieczytelne, pomiń je w sprawozdaniu.")


def tryb_postep(kod: str) -> None:
    zad = M.zadania(kod)
    wg = {}
    for z in zad:
        d = wg.setdefault(z["klasa"], [0, 0])
        d[0] += 1
        d[1] += int(z["par"].exists())
    for k, (n, g) in sorted(wg.items()):
        print(f"  klasa {k}: {g}/{n}")
    print(f"Razem: {sum(g for _, g in wg.values())}/{len(zad)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tryb", choices=["znajdz", "okna", "opcje-domyslne", "test", "uruchom", "makro", "postep",
                                     "pokaz", "zrzut"])
    ap.add_argument("plik", nargs="?")
    ap.add_argument("--zbior", default="A", choices=sorted(W.ZBIORY_LAB2))
    ap.add_argument("--partia", type=int, default=W.PARTIA)
    ap.add_argument("--max-partii", type=int, default=None)
    ap.add_argument("--limit", type=float, default=W.LIMIT_BEZ_POSTEPU_S)
    a = ap.parse_args()
    if a.tryb == "znajdz":
        tryb_znajdz()
    elif a.tryb == "okna":
        tryb_okna()
    elif a.tryb == "opcje-domyslne":
        tryb_opcje_domyslne()
    elif a.tryb == "test":
        tryb_test(a.zbior)
    elif a.tryb == "uruchom":
        tryb_uruchom(a.zbior, a.partia, a.max_partii, a.limit)
    elif a.tryb == "makro":
        if not a.plik:
            raise SystemExit("Podaj plik makra.")
        print(wykonaj_makro(Path(a.plik), [], limit_bez_postepu=a.limit, opis="makro"))
    elif a.tryb == "postep":
        tryb_postep(a.zbior)
    elif a.tryb == "pokaz":
        tryb_pokaz(a.zbior)
    elif a.tryb == "zrzut":
        print(zrzut_ekranu("reczny"))


if __name__ == "__main__":
    main()

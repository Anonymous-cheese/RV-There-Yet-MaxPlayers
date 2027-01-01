import codecs
import os
import re
import stat
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Tuple

import tkinter as tk
from tkinter import ttk

from rv_theme import ACCENT, BACKGROUND, CARD, FIELD, MUTED, TEXT, WARN, configure_theme

MIN_PLAYERS = 4
MAX_PLAYERS = 50

SECTION_HEADER = "[/script/engine.gamesession]"
KEY = "MaxPlayers"


def run_attrib(flag: str, path: str) -> bool:
    try:
        modes = {"+R": stat.S_IREAD, "-R": stat.S_IREAD | stat.S_IWRITE}
        os.chmod(path, modes[flag])
        return bool(os.stat(path).st_file_attributes & stat.FILE_ATTRIBUTE_READONLY) == (flag == "+R")
    except OSError:
        return False


def read_config(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def decode_config(data: bytes) -> tuple[str, str, bytes]:
    for bom, encoding in ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF16_LE, "utf-16-le"),
                          (codecs.BOM_UTF16_BE, "utf-16-be"), (b"", "utf-8")):
        if data.startswith(bom):
            text = data[len(bom):].decode(encoding)
            if "\x00" in text:
                raise ValueError("Game.ini contains null characters. Use UTF-8 or UTF-16 with a byte-order mark.")
            return text, encoding, bom


SECTION = re.compile(r"^[ \t]*(\[[^\]\r\n]+\])[ \t]*(?:[;#].*)?$")
SETTING = re.compile(r"^([ \t]*MaxPlayers[ \t]*=[ \t]*)([^;#]*?)([ \t]*)([;#].*)?$", re.I)


def scan_settings(lines: list[str]) -> tuple[int | None, dict[int, re.Match]]:
    first_section = None
    in_session = False
    entries = {}
    for i, line in enumerate(lines):
        body = line.rstrip("\r\n")
        header = SECTION.fullmatch(body)
        if header:
            in_session = header[1].lower() == SECTION_HEADER
            if in_session and first_section is None:
                first_section = i
        elif in_session and (setting := SETTING.fullmatch(body)):
            entries[i] = setting
    return first_section, entries


def saved_count(entries: dict[int, re.Match]) -> int | None:
    if len(entries) == 1:
        raw = next(iter(entries.values()))[2]
        if re.fullmatch(r"[0-9]{1,2}", raw) and MIN_PLAYERS <= int(raw) <= MAX_PLAYERS:
            return int(raw)
    return None


def ensure_maxplayers(contents: str, value: int) -> Tuple[str, bool]:
    lines = contents.splitlines(keepends=True)
    first_section, entries = scan_settings(lines)
    if entries:
        first_key = next(iter(entries))
        for i, match in entries.items():
            ending = lines[i][match.end():]
            if i == first_key:
                lines[i] = f"{match[1]}{value}{match[3]}{match[4] or ''}{ending}"
            elif match[4]:
                indent = lines[i][:len(lines[i]) - len(lines[i].lstrip(" \t"))]
                lines[i] = indent + match[4] + ending
            else:
                lines[i] = ""
    else:
        first_break = re.search(r"\r\n|\r|\n", contents)
        newline = first_break[0] if first_break else "\r\n"
        key = f"{KEY}={value}"
        if first_section is None:
            if contents and not contents.endswith(("\n", "\r")):
                lines.append(newline)
            lines.append(SECTION_HEADER + newline + key + newline)
        else:
            header = lines[first_section]
            ending = header[len(header.rstrip("\r\n")):]
            addition = key + ending if ending else newline + key
            lines.insert(first_section + 1, addition)
    updated = "".join(lines)
    return updated, contents != updated


def find_target_config_folder() -> str:
    localappdata = os.environ.get("LOCALAPPDATA", "")
    if not localappdata:
        raise RuntimeError("LOCALAPPDATA is not set.")

    base = os.path.join(localappdata, "Ride", "Saved", "Config")
    if not os.path.isdir(base):
        raise FileNotFoundError(f"Config base folder not found: {base}")

    candidates = []
    for name in ("Windows", "WindowsGDK"):
        p = os.path.join(base, name)
        if os.path.isdir(p):
            candidates.append(p)

    if not candidates:
        candidates = [
            os.path.join(base, d)
            for d in os.listdir(base)
            if os.path.isdir(os.path.join(base, d))
        ]

    if not candidates:
        raise FileNotFoundError(f"No config subfolders found under: {base}")

    return max(candidates, key=lambda p: os.path.getmtime(p))


def backup_file(path: Path, original: bytes | None) -> str | None:
    if original is None:
        return None
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup = path.with_name(f"{path.name}.bak_{ts}")
    with backup.open("xb") as file:
        file.write(original)
    return str(backup)


def apply_maxplayers(value: int) -> Tuple[str, bool, str | None, bool, bool]:
    """
    Returns:
      (game_ini_path, changed, backup_path, ro_removed_ok, ro_set_ok)
    """
    if not MIN_PLAYERS <= value <= MAX_PLAYERS:
        raise ValueError("Choose 4–50 players.")
    target = find_target_config_folder()
    game_ini = Path(target) / "Game.ini"

    original = read_config(game_ini)
    current, encoding, bom = decode_config(original or b"")
    updated, changed = ensure_maxplayers(current, value)
    expected = bom + updated.encode(encoding)
    backup_path = backup_file(game_ini, original)
    if changed:
        locked = bool(backup_path and os.stat(game_ini).st_file_attributes & stat.FILE_ATTRIBUTE_READONLY)
        with tempfile.NamedTemporaryFile(dir=target, delete=False, mode="wb") as temp:
            try:
                temp.write(expected)
            except BaseException:
                temp.close()
                os.unlink(temp.name)
                raise
        try:
            if read_config(game_ini) != original:
                raise OSError("Game.ini changed during setup. Refresh and apply again.")
            if locked and not run_attrib("-R", game_ini):
                raise PermissionError("Windows could not unlock Game.ini.")
            os.replace(temp.name, game_ini)
        finally:
            if os.path.exists(temp.name):
                os.unlink(temp.name)
                if locked:
                    run_attrib("+R", game_ini)
    ro_set_ok = run_attrib("+R", game_ini)
    saved = game_ini.read_bytes()
    saved_text, _, _ = decode_config(saved)
    _, entries = scan_settings(saved_text.splitlines(keepends=True))
    if saved != expected or saved_count(entries) != value:
        raise OSError("The saved Game.ini value could not be verified.")
    return str(game_ini), changed, backup_path, True, ro_set_ok


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("RV There Yet? Max Player Mod")
        self.configure(bg=BACKGROUND)
        self.resizable(False, False)
        assets = Path(__file__).resolve().parent / "assets"
        self.iconbitmap(str(assets / "camper.ico"))
        self.badge = tk.PhotoImage(file=str(assets / "camper.png"))
        self.tile_images = configure_theme(self)
        self.choice = tk.StringVar(self, "8")
        self.custom = tk.StringVar(self, "8")
        self.target = None

        header = tk.Frame(self, bg=BACKGROUND, padx=28, pady=21)
        header.pack(fill="x")
        tk.Label(header, image=self.badge, bg=BACKGROUND, bd=0).grid(row=0, column=0, rowspan=2, padx=(0, 15))
        self.label(header, "RV THERE YET?", 9, ACCENT, bold=True).grid(row=0, column=1, sticky="sw")
        self.label(header, "Max Player Mod", 21, bold=True).grid(row=1, column=1, sticky="nw")
        header.columnconfigure(1, weight=1)
        self.label(header, "Windows", 10, bold=True).grid(row=0, column=2, sticky="se")
        self.label(header, "Config tool 2.1.1", 9, MUTED).grid(row=1, column=2, sticky="ne", pady=(2,0))
        tk.Frame(self, height=1, bg="#2c383d").pack(fill="x")
        body = tk.Frame(self, bg=BACKGROUND, padx=28, pady=19)
        body.pack(fill="both", expand=True)

        self.label(body, "Game configuration", 12, bold=True).pack(anchor="w")
        location = tk.Frame(body, bg=BACKGROUND)
        location.pack(fill="x", pady=(7, 0))
        field = ttk.Frame(location, style="Field.TFrame", padding=(11, 8))
        field.pack(side="left", fill="both", expand=True)
        self.path = tk.StringVar(self)
        tk.Entry(field, textvariable=self.path, state="readonly", readonlybackground=FIELD, fg=TEXT,
                 relief="flat", bd=0, highlightthickness=0, width=28, font=("Segoe UI", 9)).pack(fill="both", expand=True)
        ttk.Button(location, text="Refresh", command=self.refresh, style="Secondary.TButton").pack(side="right", padx=(9,0))
        self.found = self.label(body, "", 9, MUTED)
        self.found.pack(anchor="w", pady=(5, 18))

        summary = tk.Frame(body, bg=BACKGROUND)
        summary.pack(fill="x")
        self.label(summary, "Total players", 12, bold=True).pack(side="left")
        self.who = self.label(summary, "", 10, MUTED)
        self.who.pack(side="right")
        tiles = tk.Frame(body, bg=BACKGROUND)
        tiles.pack(fill="x", pady=(7, 0))
        for col, value in enumerate(("4", "6", "8", "12", "16", "Custom")):
            tiles.columnconfigure(col, weight=1, uniform="count")
            button = ttk.Radiobutton(tiles, text=value, variable=self.choice, value=value,
                                     command=self.choose, style="Count.TRadiobutton", takefocus=True)
            button.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 3, 0 if col == 5 else 3))

        self.extra = tk.Frame(body, bg=BACKGROUND)
        self.label(self.extra, "Custom count", 10, MUTED).pack(side="left", padx=(0, 9))
        self.editor = tk.Entry(self.extra, width=5, textvariable=self.custom, bg=FIELD, fg=TEXT,
                               insertbackground=TEXT, highlightbackground="#546b73", highlightcolor=ACCENT,
                               highlightthickness=1, relief="flat", font=("Segoe UI", 11))
        self.editor.pack(side="left", ipady=2)
        self.hint = self.label(body, "", 9, MUTED)
        self.hint.pack(anchor="w", pady=(6, 16))

        card = ttk.Frame(body, style="Card.TFrame", padding=(15,12))
        card.pack(fill="x")
        self.status_title = self.label(card, "", 10, ACCENT, bg=CARD, bold=True)
        self.status_title.pack(anchor="w")
        self.detail = self.label(card, "", 10, "#cfdadb", bg=CARD)
        self.detail.configure(wraplength=480, justify="left", anchor="w")
        self.detail.pack(fill="x", pady=(2,0))
        actions = tk.Frame(body, bg=BACKGROUND)
        actions.pack(fill="x", pady=(18, 0))
        self.apply_button = ttk.Button(actions, text="Apply player limit", style="Primary.TButton", command=self.on_apply)
        self.apply_button.pack(side="right")
        self.custom.trace_add("write", lambda *_: self.update_count())
        self.bind("<Return>", lambda _: self.on_apply() if self.apply_button.instate(["!disabled"]) else None)
        self.minsize(570, 0)
        self.refresh()

    @staticmethod
    def label(parent, text, size, color=TEXT, *, bg=BACKGROUND, bold=False):
        return tk.Label(parent, text=text, bg=bg, fg=color, bd=0, padx=0, pady=0,
                        font=("Segoe UI", size, "bold" if bold else "normal"))

    def show_status(self, title, text, warning=False):
        self.status_title.configure(text=title, fg=WARN if warning else ACCENT)
        self.detail.configure(text=text)

    def selected_count(self):
        value = self.custom.get().strip() if self.choice.get() == "Custom" else self.choice.get()
        if not re.fullmatch(r"[0-9]{1,2}", value):
            return None
        count = int(value)
        return count if MIN_PLAYERS <= count <= MAX_PLAYERS else None

    def choose(self, focus=True):
        if self.choice.get() == "Custom":
            self.extra.pack(fill="x", before=self.hint, pady=(9,0))
            if focus:
                self.editor.focus_set()
                self.editor.selection_range(0, "end")
        else:
            self.extra.pack_forget()
            self.custom.set(self.choice.get())
        self.update_count()

    def update_count(self):
        count = self.selected_count()
        self.who.configure(text=f"1 host + {count - 1} guests" if count else "")
        self.hint.configure(text="Choose Custom for any count from 4 to 50." if count else "Enter a whole number from 4 to 50.",
                            fg=MUTED if count else WARN)
        self.apply_button.state(["!disabled"] if self.target and count else ["disabled"])

    def refresh(self):
        try:
            path = Path(find_target_config_folder()) / "Game.ini"
            current, _, _ = decode_config(read_config(path) or b"")
            _, entries = scan_settings(current.splitlines(keepends=True))
            saved = saved_count(entries)
            if saved is not None:
                self.choice.set(str(saved) if saved in (4,6,8,12,16) else "Custom")
                self.custom.set(str(saved))
            self.target = path
            self.path.set(str(Path("%LOCALAPPDATA%") / path.relative_to(os.environ["LOCALAPPDATA"])))
            self.found.configure(text=f"{path.parent.name} configuration folder detected.", fg=ACCENT)
            if len(entries) > 1:
                self.show_status("Multiple player limits found", "Choose the limit to keep, then click Apply player limit.", True)
            else:
                self.show_status("Ready to apply", "Close the game first. Setup backs up an existing Game.ini and sets the saved configuration to read-only.")
        except (OSError, UnicodeError, RuntimeError, ValueError) as error:
            self.target = None
            self.path.set(r"%LOCALAPPDATA%\Ride\Saved\Config")
            self.found.configure(text="Waiting for the game configuration.", fg=WARN)
            if isinstance(error, FileNotFoundError):
                self.show_status("Launch the game once", "Start RV There Yet?, close it, then click Refresh.", True)
            else:
                self.show_status("Could not read Game.ini", str(error), True)
        self.choose(focus=False)

    def on_apply(self):
        count = self.selected_count()
        if not self.target or count is None:
            return
        try:
            if Path(find_target_config_folder()) / "Game.ini" != self.target:
                self.refresh()
                self.show_status("Configuration folder changed", "Check the detected folder and apply again.", True)
                return
            _, _, backup, _, locked = apply_maxplayers(count)
        except (OSError, UnicodeError, RuntimeError, ValueError) as error:
            self.show_status("Could not apply settings", str(error), True)
            return
        if not locked:
            self.show_status("Player limit saved", "Windows could not set Game.ini to read-only. Check its file properties before restarting the game.", True)
            return
        detail = "Restart the game and host a new lobby."
        if backup:
            detail += f" Backup saved beside Game.ini as {Path(backup).name}."
        self.show_status(f"Settings verified  •  {count} slots", detail)


if __name__ == "__main__":
    App().mainloop()

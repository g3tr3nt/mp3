"""Pulse Player Mobile — Android (Flet)."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

import flet as ft

AUDIO_EXT = {".mp3", ".flac", ".ogg", ".opus", ".wav", ".m4a", ".aac", ".wma"}
BG = "#141a24"
PANEL = "#1a2130"
SURFACE = "#1e2636"
BORDER = "#2a3348"
ACCENT = "#3dd6c6"
MUTED = "#8b93a7"


@dataclass
class Track:
    path: str
    title: str = ""
    artist: str = ""
    album: str = ""
    duration_ms: int = 0

    def __post_init__(self) -> None:
        p = Path(self.path)
        if not self.title:
            self.title = p.stem
        if not self.artist:
            self.artist = "Невідомий виконавець"


@dataclass
class Playlist:
    name: str
    tracks: list[Track] = field(default_factory=list)
    music_folder: str = ""


def parse_audio(path: Path) -> Track:
    t = Track(path=str(path.resolve()), title=path.stem, artist="Невідомий")
    try:
        from mutagen import File as MF

        a = MF(path, easy=True)
        if a and a.tags:
            if "title" in a.tags:
                t.title = str(a.tags["title"][0])
            if "artist" in a.tags:
                t.artist = str(a.tags["artist"][0])
            if "album" in a.tags:
                t.album = str(a.tags["album"][0])
        if a and a.info and getattr(a.info, "length", None):
            t.duration_ms = int(a.info.length * 1000)
    except Exception:
        pass
    return t


def find_cover_path(audio_path: str) -> str | None:
    p = Path(audio_path)
    folder = p.parent
    names = [p.stem, "cover", "folder", "front", "album", "artwork"]
    exts = [".jpg", ".jpeg", ".png", ".webp"]
    for base in names:
        for ext in exts:
            c = folder / f"{base}{ext}"
            if c.is_file():
                return str(c)
    imgs = [f for f in folder.iterdir() if f.suffix.lower() in exts and f.is_file()]
    if len(imgs) == 1:
        return str(imgs[0])
    if imgs:
        return str(max(imgs, key=lambda x: x.stat().st_size))
    return None


def scan_folder(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        (p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXT),
        key=lambda x: x.name.lower(),
    )


def fmt_ms(ms: int) -> str:
    s = max(0, ms) // 1000
    return f"{s // 60}:{s % 60:02d}"


class PulseMobile:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.playlists = [Playlist(name="Музика")]
        self.pl_idx = 0
        self.track_idx = -1
        self.shuffle = False
        self.repeat = "off"
        self._accent = ACCENT
        self._pending_play = False

        page.title = "Pulse Player"
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = BG
        page.padding = 10
        page.window.width = 400
        page.window.height = 800

        self.audio = ft.Audio(autoplay=False, volume=1.0)
        page.overlay.append(self.audio)

        self.file_picker = ft.FilePicker(on_result=self._on_files_picked)
        self.dir_picker = ft.FilePicker(on_result=self._on_dir_picked)
        page.overlay.extend([self.file_picker, self.dir_picker])

        self.cover_img = ft.Container(
            width=72,
            height=72,
            border_radius=8,
            bgcolor=SURFACE,
            alignment=ft.alignment.center,
            content=ft.Icon(ft.Icons.MUSIC_NOTE, color=MUTED, size=32),
        )
        self.lbl_title = ft.Text("Оберіть трек", size=15, weight=ft.FontWeight.BOLD, color="white")
        self.lbl_artist = ft.Text("—", size=12, color=MUTED)

        self.lbl_pos = ft.Text("0:00", size=11, weight=ft.FontWeight.W_600, color="white")
        self.lbl_dur = ft.Text("0:00", size=11, weight=ft.FontWeight.W_600, color="white")
        self.progress = ft.ProgressBar(value=0, bar_height=48, color=self._accent, bgcolor=BORDER, expand=True)

        self.wave_stack = ft.Stack(
            expand=True,
            height=52,
            controls=[
                self.progress,
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(self.lbl_pos, padding=ft.padding.only(left=8)),
                        ft.Container(self.lbl_dur, padding=ft.padding.only(right=8)),
                    ],
                ),
            ],
        )

        self.btn_shuffle = ft.IconButton(
            icon=ft.Icons.SHUFFLE,
            icon_color=MUTED,
            tooltip="Перемішати",
            on_click=self._toggle_shuffle,
        )
        self.btn_repeat = ft.IconButton(
            icon=ft.Icons.REPEAT,
            icon_color=MUTED,
            tooltip="Повтор",
            on_click=self._toggle_repeat,
        )

        self.search = ft.TextField(
            hint_text="Швидкий пошук…",
            prefix_icon=ft.Icons.SEARCH,
            on_change=self._refresh_list,
            bgcolor=SURFACE,
            border_color=BORDER,
            focused_border_color=ACCENT,
            text_size=13,
        )
        self.tabs = ft.Tabs(selected_index=0, on_change=self._on_tab_change, expand=True)
        self.track_list = ft.ListView(expand=True, spacing=2, padding=4)

        page.add(
            ft.Row(
                [
                    ft.Icon(ft.Icons.GRAPHIC_EQ, color=self._accent, size=22),
                    ft.Text("Pulse", size=17, weight=ft.FontWeight.BOLD, color=self._accent),
                ]
            ),
            ft.Container(
                bgcolor=PANEL,
                border=ft.border.all(1, BORDER),
                border_radius=10,
                padding=12,
                content=ft.Column(
                    [
                        ft.Row([self.cover_img, ft.Column([self.lbl_title, self.lbl_artist], expand=True)]),
                        ft.Container(
                            content=self.wave_stack,
                            border_radius=8,
                            bgcolor=SURFACE,
                            border=ft.border.all(1, BORDER),
                            padding=0,
                            on_hover=self._wave_hover,
                        ),
                        ft.Row(
                            alignment=ft.MainAxisAlignment.CENTER,
                            controls=[
                                self.btn_shuffle,
                                ft.IconButton(ft.Icons.SKIP_PREVIOUS, icon_color=MUTED, on_click=self._prev),
                                ft.IconButton(ft.Icons.STOP, icon_color=MUTED, on_click=self._stop),
                                ft.IconButton(ft.Icons.PLAY_ARROW, icon_color=ACCENT, icon_size=34, on_click=self._play),
                                ft.IconButton(ft.Icons.PAUSE, icon_color=MUTED, on_click=self._pause),
                                ft.IconButton(ft.Icons.SKIP_NEXT, icon_color=MUTED, on_click=self._next),
                                self.btn_repeat,
                            ],
                        ),
                    ],
                    spacing=10,
                ),
            ),
            self.search,
            self.tabs,
            ft.Container(
                content=self.track_list,
                expand=True,
                bgcolor=PANEL,
                border=ft.border.all(1, BORDER),
                border_radius=10,
                padding=4,
            ),
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_EVENLY,
                controls=[
                    ft.IconButton(ft.Icons.ADD, icon_color=MUTED, tooltip="Файли", on_click=lambda _: self.file_picker.pick_files(allow_multiple=True)),
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=MUTED, tooltip="Папка", on_click=lambda _: self.dir_picker.get_directory_path()),
                    ft.IconButton(ft.Icons.REFRESH, icon_color=MUTED, tooltip="Оновити", on_click=self._rescan),
                    ft.IconButton(ft.Icons.PLAYLIST_ADD, icon_color=MUTED, tooltip="Плейлист", on_click=self._new_playlist),
                ],
            ),
        )

        self._refresh_tabs()
        self._refresh_list()
        self._start_progress_timer()

    def _start_progress_timer(self) -> None:
        import threading

        def loop() -> None:
            while True:
                try:
                    dur = getattr(self.audio, "duration", None) or 0
                    pos = getattr(self.audio, "position", None) or 0
                    if self.audio.src and dur and dur > 0:
                        self.progress.value = pos / dur
                        self.lbl_pos.value = fmt_ms(int(pos * 1000))
                        self.lbl_dur.value = fmt_ms(int(dur * 1000))
                        self.page.update()
                except Exception:
                    pass
                threading.Event().wait(0.4)

        threading.Thread(target=loop, daemon=True).start()

    def _wave_hover(self, e: ft.ControlEvent) -> None:
        show = not e.data
        self.lbl_pos.visible = show
        self.lbl_dur.visible = show
        self.page.update()

    @property
    def pl(self) -> Playlist:
        return self.playlists[self.pl_idx]

    @property
    def tracks(self) -> list[Track]:
        return self.pl.tracks

    def _refresh_tabs(self) -> None:
        self.tabs.tabs = [ft.Tab(text=p.name) for p in self.playlists]
        self.tabs.selected_index = self.pl_idx
        self.page.update()

    def _refresh_list(self, _e=None) -> None:
        q = (self.search.value or "").strip().lower()
        self.track_list.controls.clear()
        for i, t in enumerate(self.tracks):
            if q and q not in f"{t.title} {t.artist} {t.album}".lower():
                continue
            self.track_list.controls.append(
                ft.Container(
                    content=ft.ListTile(
                        leading=ft.Text(str(i + 1), color=MUTED, width=22, size=12),
                        title=ft.Text(t.title, size=14, color="white"),
                        subtitle=ft.Text(t.artist, size=12, color=MUTED),
                        trailing=ft.Text(fmt_ms(t.duration_ms) if t.duration_ms else "—", size=11, color=MUTED),
                        on_click=lambda e, idx=i: self._load(idx, play=True),
                    ),
                    bgcolor=ft.Colors.with_opacity(0.12, self._accent) if i == self.track_idx else None,
                    border_radius=6,
                )
            )
        self.page.update()

    def _update_shuffle_ui(self) -> None:
        if self.shuffle:
            self.btn_shuffle.icon_color = self._accent
            self.btn_shuffle.bgcolor = ft.Colors.with_opacity(0.2, self._accent)
            self.btn_shuffle.style = ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8))
        else:
            self.btn_shuffle.icon_color = MUTED
            self.btn_shuffle.bgcolor = None

    def _update_repeat_ui(self) -> None:
        if self.repeat == "off":
            self.btn_repeat.icon = ft.Icons.REPEAT
            self.btn_repeat.icon_color = MUTED
            self.btn_repeat.bgcolor = None
        else:
            self.btn_repeat.icon = ft.Icons.REPEAT_ONE if self.repeat == "one" else ft.Icons.REPEAT
            self.btn_repeat.icon_color = self._accent
            self.btn_repeat.bgcolor = ft.Colors.with_opacity(0.2, self._accent)

    def _on_tab_change(self, e: ft.ControlEvent) -> None:
        self.pl_idx = e.control.selected_index
        self.track_idx = -1
        self._refresh_list()

    def _on_files_picked(self, e: ft.FilePickerResultEvent) -> None:
        if not e.files:
            return
        existing = {t.path for t in self.tracks}
        for f in e.files:
            p = Path(f.path)
            if p.suffix.lower() in AUDIO_EXT and str(p.resolve()) not in existing:
                self.tracks.append(parse_audio(p))
                existing.add(str(p.resolve()))
        self._refresh_list()

    def _on_dir_picked(self, e: ft.FilePickerResultEvent) -> None:
        if e.path:
            self.pl.music_folder = e.path
            self._add_paths(scan_folder(Path(e.path)))

    def _add_paths(self, paths: list[Path]) -> None:
        existing = {t.path for t in self.tracks}
        for p in paths:
            s = str(p.resolve())
            if s not in existing:
                self.tracks.append(parse_audio(p))
                existing.add(s)
        self._refresh_list()

    def _rescan(self, _e=None) -> None:
        if self.pl.music_folder:
            self._add_paths(scan_folder(Path(self.pl.music_folder)))

    def _new_playlist(self, _e=None) -> None:
        self.playlists.append(Playlist(name=f"Плейлист {len(self.playlists) + 1}"))
        self.pl_idx = len(self.playlists) - 1
        self._refresh_tabs()
        self._refresh_list()

    def _show_cover(self, path: str) -> None:
        cover = find_cover_path(path)
        if cover:
            self.cover_img.content = ft.Image(src=cover, width=72, height=72, fit=ft.ImageFit.COVER, border_radius=8)
        else:
            self.cover_img.content = ft.Icon(ft.Icons.MUSIC_NOTE, color=MUTED, size=32)

    def _load(self, index: int, play: bool = False) -> None:
        if not (0 <= index < len(self.tracks)):
            return
        self.track_idx = index
        t = self.tracks[index]
        self.lbl_title.value = t.title
        sub = t.artist + (f" — {t.album}" if t.album else "")
        self.lbl_artist.value = sub
        self._show_cover(t.path)
        self.audio.src = t.path
        self.progress.value = 0
        self.lbl_pos.value = "0:00"
        self.lbl_dur.value = fmt_ms(t.duration_ms) if t.duration_ms else "0:00"
        self._pending_play = play
        if play:
            self.audio.play()
        self._refresh_list()
        self.page.update()
        if play:
            self.page.run_task(self._delayed_play)

    async def _delayed_play(self) -> None:
        import asyncio

        await asyncio.sleep(0.15)
        if self._pending_play:
            self.audio.play()
            self._pending_play = False
            self.page.update()

    def _play(self, _e=None) -> None:
        if self.track_idx < 0 and self.tracks:
            self._load(0, play=True)
        else:
            self.audio.play()

    def _pause(self, _e=None) -> None:
        self._pending_play = False
        self.audio.pause()

    def _stop(self, _e=None) -> None:
        self._pending_play = False
        self.audio.pause()
        self.progress.value = 0
        self.lbl_pos.value = "0:00"
        self.page.update()

    def _prev(self, _e=None) -> None:
        if not self.tracks:
            return
        self._load(max(0, self.track_idx - 1), play=True)

    def _next(self, _e=None) -> None:
        if not self.tracks:
            return
        if self.repeat == "one" and self.track_idx >= 0:
            self._load(self.track_idx, play=True)
            return
        if self.shuffle and len(self.tracks) > 1:
            opts = [i for i in range(len(self.tracks)) if i != self.track_idx]
            self._load(random.choice(opts), play=True)
            return
        nxt = self.track_idx + 1
        if nxt >= len(self.tracks):
            nxt = 0 if self.repeat == "all" else self.track_idx
        if nxt != self.track_idx:
            self._load(nxt, play=True)

    def _toggle_shuffle(self, _e=None) -> None:
        self.shuffle = not self.shuffle
        self._update_shuffle_ui()
        self.page.update()

    def _toggle_repeat(self, _e=None) -> None:
        order = ["off", "all", "one"]
        self.repeat = order[(order.index(self.repeat) + 1) % 3]
        self._update_repeat_ui()
        self.page.update()

    def _on_seek(self, e: ft.ControlEvent) -> None:
        if self.audio.duration:
            self.audio.seek(int(float(e.data) * self.audio.duration))


def main(page: ft.Page) -> None:
    PulseMobile(page)


if __name__ == "__main__":
    ft.app(target=main)

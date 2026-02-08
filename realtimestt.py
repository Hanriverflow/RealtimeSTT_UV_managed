"""
RealtimeSTT Voice Recorder — System Tray Application (v2)
==========================================================
Target Environment:
  - GPU: NVIDIA GeForce RTX 5070 Ti (Blackwell, sm_120)
  - PyTorch: 2.10.0+cu128
  - Python: 3.12.x / UV virtual environment
  - OS: Windows 11

Usage:
  uv run python realtimestt_v2.py              # show mode selection dialog
  uv run python realtimestt_v2.py -m manual    # manual mode
  uv run python realtimestt_v2.py -m auto      # auto-VAD mode
  uv run python realtimestt_v2.py -m realtime  # realtime mode

Hotkeys:
  - Ctrl+Space    : Toggle recording
  - Alt+Shift+L   : Cycle language
"""

import argparse
import multiprocessing
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

import keyboard
import pyautogui
import pyperclip
import pystray
from PIL import Image, ImageDraw, ImageFont
from RealtimeSTT import AudioToTextRecorder


# ──────────────────────────────────────────────
#  Configuration
# ──────────────────────────────────────────────
LANGUAGES = [
    ("ko", "한국어", "KR"),
    ("en", "English", "EN"),
    ("ja", "日本語", "JP"),
    ("zh", "中文", "CH"),
    ("vi", "Tiếng Việt", "VN"),
]

WHISPER_MODEL = "large-v3-turbo"
REALTIME_MODEL = "tiny"
COMPUTE_TYPE = "float16"

ICON_SIZE = 256
FONT_SIZE = 140
COLOR_REC = (255, 50, 50)
COLOR_IDLE = (0, 122, 255)
COLOR_TRANSCRIBING = (255, 165, 0)
COLOR_LISTENING = (0, 180, 100)

MODE_MANUAL = "manual"
MODE_AUTO = "auto"
MODE_REALTIME = "realtime"


# ──────────────────────────────────────────────
#  Startup Mode Selector
# ──────────────────────────────────────────────
def select_mode():
    selected = [None]

    root = tk.Tk()
    root.title("RealtimeSTT — 모드 선택")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    w, h = 480, 380
    sx = root.winfo_screenwidth() // 2 - w // 2
    sy = root.winfo_screenheight() // 2 - h // 2
    root.geometry(f"{w}x{h}+{sx}+{sy}")

    frame = ttk.Frame(root, padding=20)
    frame.pack(fill="both", expand=True)

    ttk.Label(
        frame,
        text="음성 인식 모드를 선택하세요",
        font=("맑은 고딕", 14, "bold"),
    ).pack(pady=(0, 15))

    modes = [
        (
            MODE_MANUAL,
            "수동 모드 (Manual)",
            "Ctrl+Space로 녹음 시작/중지\n중지 시 변환 결과를 한 번에 붙여넣기",
        ),
        (
            MODE_AUTO,
            "자동 감지 모드 (Auto-VAD)",
            "Ctrl+Space로 ON/OFF 토글\n말이 끝나면 자동으로 변환 후 붙여넣기\n계속 대기하며 반복 인식",
        ),
        (
            MODE_REALTIME,
            "실시간 모드 (Realtime)",
            "Ctrl+Space로 ON/OFF 토글\n말하는 중 실시간 텍스트 표시\n문장 완성 시 자동 붙여넣기",
        ),
    ]

    def on_select(mode):
        selected[0] = mode
        root.destroy()

    def on_close():
        selected[0] = None
        root.destroy()

    for mode_id, title, desc in modes:
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill="x", pady=5)

        btn = ttk.Button(
            btn_frame,
            text=title,
            width=20,
            command=lambda m=mode_id: on_select(m),
        )
        btn.pack(side="left", padx=(0, 10))

        lbl = ttk.Label(
            btn_frame,
            text=desc,
            font=("맑은 고딕", 9),
            foreground="gray",
            justify="left",
        )
        lbl.pack(side="left", fill="x")

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.after(100, lambda: root.lift())
    root.after(100, lambda: root.focus_force())
    root.mainloop()

    if selected[0] is None:
        sys.exit(0)
    return selected[0]


# ──────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────
def _make_lang_action(app, code):
    def action(icon, item):
        app.set_language(code)

    return action


def _safe_strip(text):
    if isinstance(text, str):
        return text.strip()
    return ""


# ──────────────────────────────────────────────
#  Main Application
# ──────────────────────────────────────────────
class VoiceRecorderApp:
    def __init__(self, mode):
        self._lock = threading.Lock()
        self.mode = mode
        self.is_active = False
        self.is_transcribing = False
        self.lang_idx = 0

        self._realtime_text = ""
        self._realtime_prev_len = 0
        self._continuous_thread = None

        self.recorder = self._create_recorder()

        self._font = self._load_font()
        self.icon = pystray.Icon("voice_recorder")
        self._update_icon()

        keyboard.add_hotkey("ctrl+space", self._on_hotkey_toggle)
        keyboard.add_hotkey("alt+shift+l", self._on_hotkey_lang)

    # ── Recorder Factory ──────────────────────
    def _make_recorder(self, **kwargs):
        return AudioToTextRecorder(
            model=WHISPER_MODEL,
            language=self.lang[0],
            compute_type=COMPUTE_TYPE,
            device="cuda",
            spinner=False,
            no_log_file=True,
            **kwargs,
        )

    def _create_recorder(self):
        if self.mode == MODE_MANUAL:
            return self._make_recorder()
        if self.mode == MODE_AUTO:
            return self._make_recorder(
                silero_sensitivity=0.4,
                webrtc_sensitivity=3,
                post_speech_silence_duration=0.5,
                min_length_of_recording=0.5,
                min_gap_between_recordings=0.3,
                silero_deactivity_detection=True,
                silero_use_onnx=True,
            )

        return self._make_recorder(
            silero_sensitivity=0.4,
            webrtc_sensitivity=3,
            post_speech_silence_duration=0.5,
            min_length_of_recording=0.5,
            min_gap_between_recordings=0.3,
            silero_deactivity_detection=True,
            silero_use_onnx=True,
            enable_realtime_transcription=True,
            realtime_model_type=REALTIME_MODEL,
            realtime_processing_pause=0.05,
            on_realtime_transcription_stabilized=self._on_realtime_update,
            beam_size=5,
            beam_size_realtime=3,
        )

    # ── Properties ────────────────────────────
    @property
    def lang(self):
        return LANGUAGES[self.lang_idx]

    @property
    def mode_label(self):
        return {
            MODE_MANUAL: "수동",
            MODE_AUTO: "자동 감지",
            MODE_REALTIME: "실시간",
        }[self.mode]

    # ── Font ──────────────────────────────────
    @staticmethod
    def _load_font():
        for name in (
            "arialbd.ttf",
            "arial.ttf",
            "malgunbd.ttf",
            "malgun.ttf",
            "DejaVuSans-Bold.ttf",
        ):
            try:
                return ImageFont.truetype(name, FONT_SIZE)
            except (IOError, OSError):
                continue
        return ImageFont.load_default()

    # ── Icon ──────────────────────────────────
    def _create_image(self):
        img = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        if self.is_transcribing:
            bg = COLOR_TRANSCRIBING
        elif self.is_active and self.mode != MODE_MANUAL:
            bg = COLOR_LISTENING
        elif self.is_active:
            bg = COLOR_REC
        else:
            bg = COLOR_IDLE

        draw.rectangle([0, 0, ICON_SIZE, ICON_SIZE], fill=bg)

        badge = self.lang[2]
        bbox = draw.textbbox((0, 0), badge, font=self._font)
        x = (ICON_SIZE - bbox[2] + bbox[0]) // 2
        y = (ICON_SIZE - bbox[3] + bbox[1]) // 2 - 10
        draw.text((x, y), badge, fill="white", font=self._font)
        return img

    def _build_menu(self):
        lang_items = [
            pystray.MenuItem(
                f"{'✓ ' if i == self.lang_idx else '   '}{name}",
                _make_lang_action(self, code),
            )
            for i, (code, name, _) in enumerate(LANGUAGES)
        ]

        if self.mode == MODE_MANUAL:
            if self.is_transcribing:
                toggle_label = "⏳ 변환 중..."
            elif self.is_active:
                toggle_label = "🔴 녹음 중지"
            else:
                toggle_label = "🎤 녹음 시작"
        else:
            if self.is_active:
                toggle_label = "🟢 인식 중지"
            else:
                toggle_label = "🎤 인식 시작"

        return pystray.Menu(
            pystray.MenuItem(
                toggle_label,
                self._on_menu_toggle,
                enabled=not self.is_transcribing,
            ),
            pystray.MenuItem(
                "단축키: Ctrl+Space",
                None,
                enabled=False,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "언어 (Alt+Shift+L)",
                pystray.Menu(*lang_items),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                f"모드: {self.mode_label} | {WHISPER_MODEL} ({COMPUTE_TYPE})",
                None,
                enabled=False,
            ),
            pystray.MenuItem(
                "종료",
                self._on_menu_quit,
            ),
        )

    def _update_icon(self):
        if self.is_transcribing:
            prefix = "[변환중] "
        elif self.is_active:
            prefix = "[인식중] " if self.mode != MODE_MANUAL else "[녹음중] "
        else:
            prefix = ""
        self.icon.icon = self._create_image()
        self.icon.title = f"{prefix}음성 인식 ({self.mode_label}) - {self.lang[1]}"
        self.icon.menu = self._build_menu()

    # ── Menu Callbacks ────────────────────────
    def _on_menu_toggle(self, icon, item):
        self.toggle()

    def _on_menu_quit(self, icon, item):
        self.quit()

    # ── Hotkey Wrappers ───────────────────────
    def _on_hotkey_toggle(self):
        threading.Thread(target=self.toggle, daemon=True).start()

    def _on_hotkey_lang(self):
        threading.Thread(target=self.cycle_language, daemon=True).start()

    # ── Helpers ───────────────────────────────
    def _copy_and_paste(self, text):
        pyperclip.copy(text)
        time.sleep(0.05)
        pyautogui.hotkey("ctrl", "v")

    def _get_recorder_text(self):
        return _safe_strip(self.recorder.text())

    # ── Toggle Dispatcher ─────────────────────
    def toggle(self):
        if self.mode == MODE_MANUAL:
            self._toggle_manual()
        else:
            self._toggle_continuous()

    # ── Manual Mode ───────────────────────────
    def _toggle_manual(self):
        with self._lock:
            if self.is_transcribing:
                return
            if self.is_active:
                self.is_active = False
                self.is_transcribing = True
                self._update_icon()
                threading.Thread(target=self._manual_transcribe, daemon=True).start()
            else:
                self.is_active = True
                self._update_icon()
                self.recorder.start()

    def _manual_transcribe(self):
        try:
            self.recorder.stop()
            text = self._get_recorder_text()
            if text:
                self._copy_and_paste(text)
        except Exception as e:
            print(f"[RealtimeSTT] Transcription error: {e}", file=sys.stderr)
        finally:
            with self._lock:
                self.is_transcribing = False
                self._update_icon()

    # ── Auto-VAD / Realtime Continuous Mode ───
    def _toggle_continuous(self):
        with self._lock:
            if self.is_active:
                self._stop_continuous()
            else:
                self._start_continuous()

    def _start_continuous(self):
        self.is_active = True
        self._update_icon()
        self._continuous_thread = threading.Thread(
            target=self._continuous_loop,
            daemon=True,
        )
        self._continuous_thread.start()

    def _stop_continuous(self):
        self.is_active = False
        self._realtime_text = ""
        self._realtime_prev_len = 0
        try:
            self.recorder.abort()
        except Exception as e:
            print(f"[RealtimeSTT] Abort error: {e}", file=sys.stderr)
        self._update_icon()

    def _continuous_loop(self):
        try:
            while self.is_active:
                text = self._get_recorder_text()
                if text and self.is_active:
                    self._paste_final_text(text)
                    self._realtime_text = ""
                    self._realtime_prev_len = 0
                else:
                    time.sleep(0.01)
        except Exception as e:
            if self.is_active:
                print(f"[RealtimeSTT] Continuous loop error: {e}", file=sys.stderr)

    def _on_realtime_update(self, text):
        if not self.is_active:
            return

        text = _safe_strip(text)
        if not text:
            return

        if self._realtime_prev_len > 0:
            pyautogui.press("backspace", presses=self._realtime_prev_len)
            time.sleep(0.01)

        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        self._realtime_prev_len = len(text)
        self._realtime_text = text

    def _paste_final_text(self, text):
        if self.mode == MODE_REALTIME and self._realtime_prev_len > 0:
            pyautogui.press("backspace", presses=self._realtime_prev_len)
            time.sleep(0.01)
            self._realtime_prev_len = 0

        self._copy_and_paste(text)

    # ── Language Control ──────────────────────
    def set_language(self, code):
        with self._lock:
            idx = next((i for i, (c, *_) in enumerate(LANGUAGES) if c == code), None)
            if idx is None:
                return

            self.lang_idx = idx
            self.recorder.language = code
            self._update_icon()

    def cycle_language(self):
        with self._lock:
            self.lang_idx = (self.lang_idx + 1) % len(LANGUAGES)
            self.recorder.language = self.lang[0]
            self._update_icon()

    # ── Lifecycle ─────────────────────────────
    def quit(self):
        self.is_active = False

        try:
            keyboard.unhook_all()
        except Exception as e:
            print(f"[RealtimeSTT] Hotkey cleanup error: {e}", file=sys.stderr)

        try:
            self.recorder.shutdown()
        except Exception as e:
            print(f"[RealtimeSTT] Recorder shutdown error: {e}", file=sys.stderr)

        self.icon.stop()

    def run(self):
        print(f"[RealtimeSTT] Mode: {self.mode_label}")
        print(f"[RealtimeSTT] Model: {WHISPER_MODEL} | Compute: {COMPUTE_TYPE}")
        print(f"[RealtimeSTT] Language: {self.lang[1]}")
        print(f"[RealtimeSTT] Hotkeys: Ctrl+Space (toggle) | Alt+Shift+L (language)")
        print("[RealtimeSTT] System tray icon active. Ready.")
        self.icon.run()


# ──────────────────────────────────────────────
#  Entry Point
# ──────────────────────────────────────────────
if __name__ == "__main__":
    multiprocessing.freeze_support()

    parser = argparse.ArgumentParser(description="RealtimeSTT Voice Recorder")
    parser.add_argument(
        "-m",
        "--mode",
        choices=["manual", "auto", "realtime"],
        default=None,
        help="Recording mode: manual, auto, realtime (skip selection dialog)",
    )
    args = parser.parse_args()

    if args.mode:
        mode = args.mode
    else:
        mode = select_mode()

    app = VoiceRecorderApp(mode)
    app.run()

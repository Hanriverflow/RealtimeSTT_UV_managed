# AGENTS.md — RealtimeSTT Voice Recorder

> Guidelines for AI coding agents working in this repository.

## Project Overview

Voice-to-Text System Tray application for Windows 11 with NVIDIA GPU (CUDA).
Uses RealtimeSTT/faster-whisper for speech recognition with real-time transcription support.

**Target Environment:**
- OS: Windows 11
- Python: 3.12.x (strict: >=3.12, <3.13)
- GPU: NVIDIA RTX series with CUDA 12.8 support
- Package Manager: UV

## Project Structure

```
realtimestt/
├── realtimestt.py      # Main application (system tray, hotkeys, modes)
├── transcribe_file.py  # Audio file transcription utility
├── main.py             # Entry point placeholder
├── pyproject.toml      # UV/pip dependencies
├── uv.lock             # Locked dependencies
└── requirements.txt    # Legacy requirements
```

---

## Build / Run Commands

### Environment Setup
```bash
# Install dependencies (use UV)
uv sync

# Install with CUDA 12.8 PyTorch
uv sync  # PyTorch index configured in pyproject.toml
```

### Running the Application
```bash
# Show mode selection dialog
uv run python realtimestt.py

# Run with specific mode
uv run python realtimestt.py -m manual     # Manual: Ctrl+Space to start/stop
uv run python realtimestt.py -m auto       # Auto-VAD: continuous listening
uv run python realtimestt.py -m realtime   # Realtime: live transcription

# Transcribe audio file
uv run python transcribe_file.py "audio.mp3"
uv run python transcribe_file.py "audio.wav" -l en
uv run python transcribe_file.py "audio.m4a" -l ja -o result.txt
```

### Testing
```bash
# No test suite exists yet
# When adding tests, use pytest:
uv run pytest
uv run pytest tests/test_module.py::test_function -v  # Single test
```

### Linting / Formatting (Not Configured)
```bash
# Recommended to add:
uv run ruff check .
uv run ruff format .
```

---

## Code Style Guidelines

### Imports

Order: standard library → third-party → local modules. No relative imports.

```python
# Standard library
import argparse
import sys
import threading
import time

# Third-party
from RealtimeSTT import AudioToTextRecorder
import pystray
from PIL import Image, ImageDraw, ImageFont
import keyboard

# Local (if any)
from .module import function  # NOT USED in this project
```

### String Quotes

Use **double quotes** for strings. Single quotes acceptable for dict keys.

```python
WHISPER_MODEL = "large-v3-turbo"
print(f"[Transcriber] Loading: {MODEL}")
```

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| Classes | PascalCase | `VoiceRecorderApp` |
| Functions/Methods | snake_case | `cycle_language()` |
| Private | underscore prefix | `_create_recorder()`, `_lock` |
| Constants | SCREAMING_SNAKE_CASE | `WHISPER_MODEL`, `COLOR_REC` |
| Module-level config | SCREAMING_SNAKE_CASE | `COMPUTE_TYPE = "float16"` |

### Type Hints

**Not currently used.** If adding, use modern Python 3.12 syntax:

```python
def transcribe(file_path: str, language: str | None = None) -> None:
    ...
```

### Docstrings

Module-level docstrings with usage examples at file top:

```python
"""
Audio File Transcriber
======================
Usage:
  uv run python transcribe_file.py "audio.mp3"
  uv run python transcribe_file.py "audio.wav" -l en
"""
```

### Section Dividers

Use Unicode box-drawing characters for visual separation:

```python
# ──────────────────────────────────────────────
#  Configuration
# ──────────────────────────────────────────────
LANGUAGES = [...]
```

### Constants / Configuration

Define at module top level, after imports:

```python
WHISPER_MODEL = "large-v3-turbo"
REALTIME_MODEL = "tiny"
COMPUTE_TYPE = "float16"

ICON_SIZE = 256
COLOR_REC = (255, 50, 50)
COLOR_IDLE = (0, 122, 255)
```

### Error Handling

Print to stderr, continue gracefully:

```python
try:
    self.recorder.stop()
    text = self.recorder.text().strip()
except Exception as e:
    print(f"[RealtimeSTT] Transcription error: {e}", file=sys.stderr)
finally:
    self.is_transcribing = False
```

### Threading

Use daemon threads with `threading.Lock` for synchronization:

```python
self._lock = threading.Lock()

def toggle(self):
    with self._lock:
        if self.is_active:
            self._stop()
        else:
            self._start()

# Hotkey handlers spawn daemon threads
def _on_hotkey_toggle(self):
    threading.Thread(target=self.toggle, daemon=True).start()
```

### UI Text

Korean language for UI strings. English for logs/debug:

```python
# UI (Korean)
toggle_label = "🎤 녹음 시작"
ttk.Label(frame, text="음성 인식 모드를 선택하세요")

# Logs (English)
print(f"[RealtimeSTT] Mode: {self.mode_label}")
```

---

## Architecture Notes

### Main Application (`realtimestt.py`)

- `VoiceRecorderApp`: Main class managing system tray, hotkeys, and recording
- Three modes: `manual`, `auto` (VAD), `realtime`
- Hotkeys: `Ctrl+Space` (toggle), `Alt+Shift+L` (cycle language)
- Uses `pystray` for system tray icon with dynamic updates
- Threading model: main thread runs tray, worker threads handle recording

### Audio Processing

- **RealtimeSTT**: Wrapper around faster-whisper with VAD support
- **faster-whisper**: CTranslate2-based Whisper inference
- Model: `large-v3-turbo` (main), `tiny` (realtime preview)
- CUDA acceleration with float16 compute type

### Clipboard Integration

Text is pasted via:
1. `pyperclip.copy(text)` - Copy to clipboard
2. `pyautogui.hotkey("ctrl", "v")` - Simulate paste

---

## Dependencies

Core dependencies (see `pyproject.toml`):
- `RealtimeSTT>=0.3.7` - Speech-to-text engine
- `torch>=2.7.0` / `torchaudio>=2.7.0` - CUDA 12.8 from PyTorch index
- `pystray>=0.19.5` - System tray
- `keyboard>=0.13.5` - Global hotkeys
- `PyAutoGUI>=0.9.54` - GUI automation
- `pyperclip>=1.9.0` - Clipboard
- `Pillow>=10.0.0` - Icon generation

---

## Common Tasks

### Add New Language
1. Add tuple to `LANGUAGES` in `realtimestt.py`
2. Format: `(code, display_name, badge)`

### Change Whisper Model
1. Update `WHISPER_MODEL` constant
2. Available: `tiny`, `base`, `small`, `medium`, `large-v3`, `large-v3-turbo`

### Add New Recording Mode
1. Add constant: `MODE_NEW = "newmode"`
2. Update `_create_recorder()` with mode-specific config
3. Update `toggle()` dispatcher
4. Add to `select_mode()` dialog

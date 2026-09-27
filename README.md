# RealtimeSTT Voice Recorder

<p align="right">
  <a href="./README.md"><img alt="lang English" src="https://img.shields.io/badge/lang-English-blue"></a>
  <a href="./README.ko.md"><img alt="lang 한국어" src="https://img.shields.io/badge/lang-한국어-orange"></a>
</p>

Windows 11 system tray voice-to-text app using `RealtimeSTT` and `faster-whisper`.

## What this project does

- Runs as a tray app with hotkeys.
- Converts speech to text and pastes it into the active window.
- Supports three modes: `manual`, `auto` (VAD), and `realtime`.
- Includes a separate CLI tool for transcribing audio files.

## Key files

- `realtimestt.py`: main tray app (current version)
- `realtimestt.bat`: quick launcher for auto mode
- `transcribe_file.py`: improved audio file transcriber CLI
- `pyproject.toml`: dependency and `uv` index configuration
- `AGENTS.md`: coding-agent guidance

## Requirements

- OS: Windows 11
- Python: `>=3.12, <3.13`
- NVIDIA GPU recommended
- Package manager: `uv`

## Quick start

```bash
git clone https://github.com/Hanriverflow/RealtimeSTT_UV_managed.git
cd RealtimeSTT_UV_managed
uv python install 3.12
uv sync
uv run python realtimestt.py
```

## Run modes

```bash
uv run python realtimestt.py -m manual
uv run python realtimestt.py -m auto
uv run python realtimestt.py -m realtime
```

Hotkeys:

- `Ctrl+Space`: start/stop recognition
- `Alt+Shift+L`: switch language

## Batch launcher (`realtimestt.bat`)

The committed batch file contains a machine-specific working directory. It is not a portable installer or launcher. Prefer running this from the cloned repository root:

```powershell
uv run python realtimestt.py -m auto
```

If you use the batch file, first edit its `cd /d` line to your own local repository path. This documentation change does not modify the batch file.

## Audio file transcription (`transcribe_file.py`)

Basic:

```bash
uv run python transcribe_file.py "audio.mp3"
uv run python transcribe_file.py "audio.wav" -l en
uv run python transcribe_file.py "audio.m4a" -l ja -o result.txt
```

Advanced:

```bash
uv run python transcribe_file.py "audio.wav" --device auto --compute-type float16 --beam-size 5
uv run python transcribe_file.py "audio.wav" -o result.txt --force
uv run python transcribe_file.py "audio.wav" --device cpu --no-vad
```

Useful options:

- `--device auto|cuda|cpu`: inference device
- `--compute-type`: precision mode (`float16`, `int8`, `int8_float16`, ...)
- `--beam-size`: decoding beam size
- `--no-vad`: disable VAD filter
- `--force`: overwrite output file if it already exists

## GPU and CUDA setup

This project uses a CUDA 12.8 index (`cu128`) via `pyproject.toml`:

```toml
[[tool.uv.index]]
name = "pytorch-cu128"
url = "https://download.pytorch.org/whl/cu128"
explicit = true
```

Important rule: compatibility depends mainly on **driver/runtime support**, not just GPU name.

- RTX 5070 Ti: keep `cu128`
- RTX 3080 Ti laptop: usually works with `cu128` when NVIDIA driver is updated

Verify CUDA:

```bash
uv run python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO CUDA')"
```

If CUDA is unavailable, update NVIDIA driver and run `uv sync` again.

## How to update when better Whisper/RealtimeSTT versions are released

This project depends on upstream packages (`RealtimeSTT`, `faster-whisper`), so update in a controlled flow.

### 1) Check current state

```bash
uv lock --check
uv run python -c "import importlib.metadata as m; print('RealtimeSTT', m.version('RealtimeSTT'))"
uv run python -c "import importlib.metadata as m; print('faster-whisper', m.version('faster-whisper'))"
uv tree --package RealtimeSTT --outdated
uv tree --package faster-whisper --outdated
```

### 2) Create a dedicated update branch

```bash
git checkout -b chore/update-stt-stack
```

### 3) Upgrade dependencies safely

Upgrade only RealtimeSTT first:

```bash
uv lock --upgrade-package RealtimeSTT
uv sync
```

If needed, upgrade all locked packages:

```bash
uv lock --upgrade
uv sync
```

### 4) Update model constants in code

Keep these files aligned:

- `realtimestt.py`
  - `WHISPER_MODEL`
  - `REALTIME_MODEL`
  - `COMPUTE_TYPE`
- `transcribe_file.py`
  - `MODEL`
  - `COMPUTE_TYPE`

### 5) Validate after update

```bash
uv run python -m py_compile realtimestt.py transcribe_file.py
uv run python transcribe_file.py "sample.wav" -l ko
uv run python realtimestt.py -m manual
uv run python realtimestt.py -m auto
uv run python realtimestt.py -m realtime
```

Check:

- model loads without runtime errors
- hotkeys and tray flow work
- copy/paste behavior works in target apps
- realtime preview and final text are stable

### 6) Rollback if update fails

```bash
git restore pyproject.toml uv.lock realtimestt.py transcribe_file.py
uv sync --frozen
```

## Validation status

This repository does not include a `tests/` directory or the previously illustrated test module. `pytest` and `ruff` are not declared in `pyproject.toml`; no test or lint pass is claimed here.

The audio filenames above are examples: supply your own local audio file. No sample audio or installer is included. Runtime, microphone, hotkey and GPU behavior must be checked on your own Windows environment.

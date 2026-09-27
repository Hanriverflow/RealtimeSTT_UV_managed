# RealtimeSTT Voice Recorder

<p align="right">
  <a href="./README.md"><img alt="lang English" src="https://img.shields.io/badge/lang-English-blue"></a>
  <a href="./README.ko.md"><img alt="lang 한국어" src="https://img.shields.io/badge/lang-한국어-orange"></a>
</p>

`RealtimeSTT` + `faster-whisper` 기반의 Windows 11 시스템 트레이 음성 인식 앱입니다.

## 프로젝트 개요

- 트레이 앱으로 상시 실행 가능
- 음성을 텍스트로 변환 후 활성 창에 붙여넣기
- `manual`, `auto`(VAD), `realtime` 3가지 모드 지원
- 오디오 파일 전사용 CLI 도구 포함

## 주요 파일

- `realtimestt.py`: 현재 메인 트레이 앱
- `realtimestt.bat`: 자동 감지 모드 빠른 실행 배치
- `transcribe_file.py`: 개선된 파일 전사 CLI
- `pyproject.toml`: 의존성 및 `uv` 인덱스 설정
- `AGENTS.md`: 코딩 에이전트 작업 가이드

## 요구 사항

- OS: Windows 11
- Python: `>=3.12, <3.13`
- NVIDIA GPU 권장
- 패키지 매니저: `uv`

## 빠른 시작

```bash
git clone https://github.com/Hanriverflow/RealtimeSTT_UV_managed.git
cd RealtimeSTT_UV_managed
uv python install 3.12
uv sync
uv run python realtimestt.py
```

## 모드 실행

```bash
uv run python realtimestt.py -m manual
uv run python realtimestt.py -m auto
uv run python realtimestt.py -m realtime
```

핫키:

- `Ctrl+Space`: 인식 시작/중지
- `Alt+Shift+L`: 언어 전환

## 배치 파일 실행 (`realtimestt.bat`)

현재 배치 파일에는 특정 PC의 작업 경로가 들어 있습니다. 범용 설치 프로그램이나 경로 독립 실행기가 아니므로, 클론한 저장소 루트에서 다음 명령으로 실행하는 방식을 권장합니다.

```powershell
uv run python realtimestt.py -m auto
```

배치 파일을 사용하려면 먼저 `cd /d` 행을 본인의 로컬 저장소 경로로 수정하세요. 이번 문서 수정은 배치 파일의 동작을 변경하지 않습니다.

## 오디오 파일 전사 (`transcribe_file.py`)

기본 사용:

```bash
uv run python transcribe_file.py "audio.mp3"
uv run python transcribe_file.py "audio.wav" -l en
uv run python transcribe_file.py "audio.m4a" -l ja -o result.txt
```

고급 사용:

```bash
uv run python transcribe_file.py "audio.wav" --device auto --compute-type float16 --beam-size 5
uv run python transcribe_file.py "audio.wav" -o result.txt --force
uv run python transcribe_file.py "audio.wav" --device cpu --no-vad
```

자주 쓰는 옵션:

- `--device auto|cuda|cpu`: 추론 장치 선택
- `--compute-type`: 연산 타입 (`float16`, `int8`, `int8_float16` 등)
- `--beam-size`: 디코딩 빔 크기
- `--no-vad`: VAD 필터 비활성화
- `--force`: 출력 파일 덮어쓰기 허용

## GPU/CUDA 설정

현재 프로젝트는 `pyproject.toml`에서 CUDA 12.8 인덱스(`cu128`)를 사용합니다.

```toml
[[tool.uv.index]]
name = "pytorch-cu128"
url = "https://download.pytorch.org/whl/cu128"
explicit = true
```

핵심 원칙: GPU 모델명보다 **드라이버/런타임 호환성**이 더 중요합니다.

- RTX 5070 Ti: `cu128` 유지 권장
- RTX 3080 Ti Laptop: 드라이버 최신이면 `cu128` 사용 가능

CUDA 인식 확인:

```bash
uv run python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO CUDA')"
```

`False`가 나오면 NVIDIA 드라이버 업데이트 후 `uv sync`를 다시 실행하세요.

## Whisper/RealtimeSTT 업데이트 방법 (상세)

이 프로젝트는 업스트림 라이브러리(`RealtimeSTT`, `faster-whisper`)에 의존하므로,
업데이트는 반드시 단계적으로 진행하는 것이 안전합니다.

### 1) 현재 상태 점검

```bash
uv lock --check
uv run python -c "import importlib.metadata as m; print('RealtimeSTT', m.version('RealtimeSTT'))"
uv run python -c "import importlib.metadata as m; print('faster-whisper', m.version('faster-whisper'))"
uv tree --package RealtimeSTT --outdated
uv tree --package faster-whisper --outdated
```

### 2) 작업 브랜치 생성

```bash
git checkout -b chore/update-stt-stack
```

### 3) 안전한 의존성 업그레이드

먼저 `RealtimeSTT`만 업그레이드:

```bash
uv lock --upgrade-package RealtimeSTT
uv sync
```

필요 시 전체 업그레이드:

```bash
uv lock --upgrade
uv sync
```

### 4) 코드 모델 상수 동기화

두 파일을 같이 맞춰야 운영이 안정적입니다.

- `realtimestt.py`
  - `WHISPER_MODEL`
  - `REALTIME_MODEL`
  - `COMPUTE_TYPE`
- `transcribe_file.py`
  - `MODEL`
  - `COMPUTE_TYPE`

### 5) 업데이트 후 검증

```bash
uv run python -m py_compile realtimestt.py transcribe_file.py
uv run python transcribe_file.py "sample.wav" -l ko
uv run python realtimestt.py -m manual
uv run python realtimestt.py -m auto
uv run python realtimestt.py -m realtime
```

검증 포인트:

- 모델 로딩 실패 없는지
- 트레이/핫키 동작 정상인지
- 붙여넣기 동작이 안정적인지
- 실시간 미리보기와 최종 문장 반영이 자연스러운지

### 6) 문제 발생 시 롤백

```bash
git restore pyproject.toml uv.lock realtimestt.py transcribe_file.py
uv sync --frozen
```

## 검증 상태

현재 저장소에는 `tests/` 디렉터리와 기존 예제의 테스트 모듈이 없습니다. `pytest`와 `ruff`는 `pyproject.toml`에 선언되어 있지 않으며, 여기서는 테스트나 린트 통과를 주장하지 않습니다.

위 오디오 파일명은 예시이므로 본인의 로컬 파일로 바꾸세요. 샘플 오디오와 설치 프로그램은 포함되어 있지 않습니다. 실행, 마이크, 단축키 및 GPU 동작은 본인의 Windows 환경에서 확인해야 합니다.

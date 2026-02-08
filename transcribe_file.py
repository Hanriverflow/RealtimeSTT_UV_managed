"""
Audio File Transcriber
======================
Usage:
  uv run python transcribe_file.py "녹음파일.mp3"
  uv run python transcribe_file.py "녹음파일.wav" -l en
  uv run python transcribe_file.py "녹음파일.m4a" -l ja -o result.txt

Supported formats: mp3, wav, m4a, flac, ogg, wma, aac, etc.
"""

import argparse
import sys
import time
from pathlib import Path

from faster_whisper import WhisperModel

MODEL = "large-v3-turbo"
COMPUTE_TYPE = "float16"
DEFAULT_DEVICE = "cuda"
DEFAULT_BEAM_SIZE = 5

SUPPORTED_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".m4a",
    ".flac",
    ".ogg",
    ".wma",
    ".aac",
}


def _fmt(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def _safe_text(value):
    if isinstance(value, str):
        return value.strip()
    return ""


def _resolve_device(device):
    if device in ("cuda", "cpu"):
        return device

    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return DEFAULT_DEVICE


def _validate_input(file_path):
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"입력 파일을 찾을 수 없습니다: {path}")

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        print(
            f"[Transcriber] 경고: 확장자 {path.suffix} 는 일반적으로 테스트되지 않았습니다.",
            file=sys.stderr,
        )

    return path


def _prepare_output_path(output, force):
    if output is None:
        return None

    output_path = Path(output)
    if output_path.exists() and not force:
        raise FileExistsError(
            f"출력 파일이 이미 존재합니다: {output_path} (덮어쓰려면 --force 사용)"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path


def transcribe(
    file_path,
    language=None,
    output=None,
    force=False,
    device="auto",
    compute_type=COMPUTE_TYPE,
    beam_size=DEFAULT_BEAM_SIZE,
    vad_filter=True,
):
    try:
        input_path = _validate_input(file_path)
        output_path = _prepare_output_path(output, force)
        resolved_device = _resolve_device(device)

        print(
            f"[Transcriber] 모델 로딩: {MODEL} ({compute_type}) / device={resolved_device}"
        )
        model = WhisperModel(MODEL, device=resolved_device, compute_type=compute_type)

        print(f"[Transcriber] 파일 변환 중: {input_path}")
        start = time.time()

        segments, info = model.transcribe(
            str(input_path),
            language=language,
            beam_size=beam_size,
            vad_filter=vad_filter,
        )

        detected_lang = getattr(info, "language", "unknown")
        language_prob = getattr(info, "language_probability", 0.0)
        duration = getattr(info, "duration", 0.0)

        print(
            f"[Transcriber] 감지된 언어: {detected_lang} (확률: {float(language_prob):.1%})"
        )
        print(f"[Transcriber] 전체 길이: {float(duration):.1f}초")
        print("-" * 60)

        lines = []
        for segment in segments:
            text = _safe_text(getattr(segment, "text", ""))
            start_ts = _fmt(getattr(segment, "start", 0))
            end_ts = _fmt(getattr(segment, "end", 0))
            line = f"[{start_ts} -> {end_ts}]  {text}"
            print(line)
            lines.append(line)

        elapsed = time.time() - start
        print("-" * 60)
        print(f"[Transcriber] 완료 ({elapsed:.1f}초 소요)")

        if output_path:
            with output_path.open("w", encoding="utf-8") as handle:
                handle.write(f"파일: {input_path}\n")
                handle.write(f"언어: {detected_lang}\n")
                handle.write(f"길이: {float(duration):.1f}초\n")
                handle.write("-" * 60 + "\n")
                handle.write("\n".join(lines) + "\n")
            print(f"[Transcriber] 저장됨: {output_path}")

        return 0
    except Exception as e:
        print(f"[Transcriber] 오류: {e}", file=sys.stderr)
        return 1


def main():
    parser = argparse.ArgumentParser(description="Audio File Transcriber")
    parser.add_argument("file", help="변환할 오디오 파일 경로")
    parser.add_argument(
        "-l",
        "--language",
        default=None,
        help="언어 코드 (ko, en, ja, zh, vi 등). 미지정 시 자동 감지",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="결과를 저장할 텍스트 파일 경로",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="출력 파일이 이미 있을 때 덮어쓰기",
    )
    parser.add_argument(
        "--device",
        choices=["auto", "cuda", "cpu"],
        default="auto",
        help="추론 장치 선택 (기본: auto)",
    )
    parser.add_argument(
        "--compute-type",
        default=COMPUTE_TYPE,
        help="연산 타입 (예: float16, int8, int8_float16)",
    )
    parser.add_argument(
        "--beam-size",
        type=int,
        default=DEFAULT_BEAM_SIZE,
        help="beam size (기본: 5)",
    )
    parser.add_argument(
        "--no-vad",
        action="store_true",
        help="VAD 필터 비활성화",
    )
    args = parser.parse_args()

    return transcribe(
        file_path=args.file,
        language=args.language,
        output=args.output,
        force=args.force,
        device=args.device,
        compute_type=args.compute_type,
        beam_size=args.beam_size,
        vad_filter=not args.no_vad,
    )


if __name__ == "__main__":
    sys.exit(main())

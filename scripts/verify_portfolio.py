from __future__ import annotations

import re
import subprocess
from pathlib import Path

PRESENTATION_FILE = "docs/presentation/team-thevera-final-presentation.pdf"
PRESENTATION_IMAGES = {
    "docs/presentation/heat-shelter-candidate-grid.png",
    "docs/presentation/heat-shelter-need-score.png",
    "docs/presentation/heat-shelter-haeundae-result.png",
    "docs/presentation/heat-shelter-gangseo-result.png",
    "docs/presentation/heat-shelter-facility-review.png",
}
ALLOWED_FILES = {"README.md", ".gitattributes", ".gitignore", "requirements.txt", "LICENSE", PRESENTATION_FILE, *PRESENTATION_IMAGES}
ALLOWED_PREFIXES = ("src/", "scripts/", "docs/public/")
MAX_PUBLIC_BYTES = 2 * 1024 * 1024
MAX_PRESENTATION_BYTES = 50 * 1024 * 1024
SECRET_PATTERN = re.compile(r"(?i)(api[_-]?key|client[_-]?secret|password|passwd|private[_-]?key|authorization)\s*[:=]")


def public_candidates() -> list[Path]:
    result = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], check=True, text=True, capture_output=True)
    return [Path(line) for line in result.stdout.splitlines() if line]


def is_allowed(path: Path) -> bool:
    normalized = path.as_posix()
    return normalized in ALLOWED_FILES or normalized.startswith(ALLOWED_PREFIXES)


def max_bytes(path: Path) -> int:
    return MAX_PRESENTATION_BYTES if path.as_posix() == PRESENTATION_FILE else MAX_PUBLIC_BYTES


def main() -> None:
    failures: list[str] = []
    for path in public_candidates():
        if not is_allowed(path):
            failures.append(f"공개 허용 경로 밖의 파일: {path}")
            continue
        if path.stat().st_size > max_bytes(path):
            failures.append(f"공개 파일 크기 초과({max_bytes(path) // (1024 * 1024)}MB): {path}")
            continue
        if path.suffix.lower() in {".py", ".md", ".txt", ".yml", ".yaml", ".json"}:
            try:
                if SECRET_PATTERN.search(path.read_text(encoding="utf-8")):
                    failures.append(f"비밀 문자열 후보: {path}")
            except UnicodeDecodeError:
                failures.append(f"UTF-8로 읽을 수 없는 공개 텍스트 파일: {path}")
    if failures:
        print("GitHub 공개 점검 실패:", *failures, sep="\n- ")
        raise SystemExit(1)
    print("GitHub 공개 점검 통과: 공개 후보가 허용 경로·용량·문자열 기준을 만족합니다.")


if __name__ == "__main__":
    main()

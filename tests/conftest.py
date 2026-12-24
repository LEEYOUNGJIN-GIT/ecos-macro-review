"""pytest 공통 설정 — 저장소 루트와 scripts/ 를 import 경로에 추가."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

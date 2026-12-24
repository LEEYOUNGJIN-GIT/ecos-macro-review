"""
scripts/check_kosis_status.py
KOSIS 수집 성공률 확인 (워크플로 Step 1b-check).

kosis_fetch.py 가 보존 가드(drop_failed)를 적용하기 전 원본 결과를
data/kosis_collection_result.json 에 남긴다. 이 스크립트는 그 원본 기준으로
성공/전체 건수를 집계해, KOSIS 가 0건인데 "0/0 성공"으로 통과하는 일을 막는다.
(2026-12-24: 종전에는 drop_failed 후 kosis_latest.csv 가 헤더 1줄(0행)이 되어
0/0 이 [OK] 로 통과됐다.)

종료 코드:
  0 : 정상(N/M == 전체) 또는 부분 실패(::warning:: 만)
  1 : 전량 실패(0/M) · 0/0 집계 불가 · 오늘자 결과 파일이 아님
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

_KST = ZoneInfo("Asia/Seoul")

DATA_DIR = Path(__file__).parent.parent / "data"
RESULT_JSON = DATA_DIR / "kosis_collection_result.json"
KOSIS_CSV = DATA_DIR / "kosis_latest.csv"
MIN_SERIES_KOSIS = 8


def _load_result() -> dict | None:
    if not RESULT_JSON.exists():
        return None
    try:
        return json.loads(RESULT_JSON.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"  [WARN] {RESULT_JSON.name} 파싱 실패 — kosis_latest.csv 로 대체 집계: {exc}")
        return None


def read_raw_counts() -> tuple[int, int]:
    """보존 가드 이전 KOSIS 원본 성공/전체 건수 (결과 JSON 우선, 없으면 CSV 대체 집계)."""
    payload = _load_result()
    if payload is not None:
        return int(payload.get("success", 0)), int(payload.get("total", 0))
    if KOSIS_CSV.exists():
        df = pd.read_csv(KOSIS_CSV, encoding="utf-8-sig")
        if "value" in df.columns:
            return int(df["value"].notna().sum()), len(df)
    return 0, 0


def main() -> None:
    payload = _load_result()
    if payload is not None:
        result_date = payload.get("date")
        today = datetime.now(_KST).strftime("%Y-%m-%d")
        if result_date and result_date != today:
            print(f"::error::KOSIS 수집 결과 파일이 오늘({today}) 것이 아님 "
                  f"(date={result_date}) — 오늘 kosis_fetch 실행이 결과를 남기지 못했습니다.")
            sys.exit(1)

    ok, total = read_raw_counts()
    print(f"KOSIS 수집(원본 기준): {ok}/{total} 지표 성공")
    if total == 0:
        print("::error::KOSIS 원본 수집 결과 0/0 — 집계 파일(kosis_collection_result.json)이 "
              "없거나 비어 있습니다. 0/0 은 성공이 아닙니다.")
        sys.exit(1)
    if ok == 0:
        print(f"::error::KOSIS 수집 0/{total} 전량 실패 — kosis.kr 연결 이슈. "
              "기존 kosis_latest.csv·md 는 보존됨.")
        sys.exit(1)
    if ok < MIN_SERIES_KOSIS:
        print(f"::warning::KOSIS 수집 {ok}/{total} — 최소 {MIN_SERIES_KOSIS}개 미달 "
              "(kosis.kr 연결 이슈 가능). 실패 지표는 직전값으로 보존, ECOS 데이터로 계속 진행.")
    else:
        print("[OK] KOSIS 수집 기준 통과")


if __name__ == "__main__":
    main()

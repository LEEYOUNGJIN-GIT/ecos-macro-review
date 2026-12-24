"""kosis_fetch.py 전량·부분 실패 보존 가드 회귀 테스트 (2026-12-24).

- 0/12 전량 실패: 기존 kosis_latest.csv·kosis_latest.md 를 덮어쓰지 않고 exit 1
- 부분 실패: 실패 시리즈 행을 직전 kosis_latest.csv 값으로 보존, ::warning:: 출력
- 직전 행이 없는 실패 시리즈: 결측 행을 남기고 note 에 표시
- 원본 집계 JSON(kosis_collection_result.json) 기록
"""

import json
import sys

import pandas as pd
import pytest

import kosis_fetch as kf

COLS = ["series_id", "label", "value", "date", "unit", "stat_code",
        "period", "chg_prev", "chg_mid", "chg_yoy", "note"]


def _df(pairs):
    rows = []
    for sid, val in pairs:
        ok = val is not None
        rows.append({
            "series_id": sid,
            "label": f"label {sid}",
            "value": val,
            "date": "202611" if ok else "N/A",
            "unit": "%",
            "stat_code": "TBL_ITM",
            "period": "M",
            "chg_prev": 0.1 if ok else None,
            "chg_mid": 0.2 if ok else None,
            "chg_yoy": 0.3 if ok else None,
            "note": f"note {sid}",
        })
    return pd.DataFrame(rows, columns=COLS)


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setattr(kf, "DATA_DIR", d)
    monkeypatch.setattr(kf, "STATUS_LOG_CSV", d / "kosis_status_log.csv")
    monkeypatch.setattr(kf, "COLLECTION_RESULT_JSON", d / "kosis_collection_result.json")
    monkeypatch.setattr(kf, "API_KEY", "test-key")
    monkeypatch.setattr(sys, "argv", ["kosis_fetch.py"])
    return d


def test_total_failure_preserves_files_and_exits_1(data_dir, monkeypatch, capsys):
    csv_path = data_dir / "kosis_latest.csv"
    md_path = data_dir / "kosis_latest.md"
    _df([("KOSIS_CPI_YOY", 2.83), ("KOSIS_CORE_CPI_YOY", 2.94)]).to_csv(
        csv_path, index=False, encoding="utf-8-sig")
    md_path.write_text("# GOOD MD", encoding="utf-8")
    before_csv = csv_path.read_bytes()
    before_md = md_path.read_bytes()

    monkeypatch.setattr(kf, "collect_all", lambda: _df(
        [("KOSIS_CPI_YOY", None), ("KOSIS_CORE_CPI_YOY", None)]))

    with pytest.raises(SystemExit) as ei:
        kf.main()

    assert ei.value.code == 1
    # 기존 파일을 절대 덮어쓰지 않는다
    assert csv_path.read_bytes() == before_csv
    assert md_path.read_bytes() == before_md

    result = json.loads((data_dir / "kosis_collection_result.json").read_text(encoding="utf-8"))
    assert result["success"] == 0
    assert result["total"] == 2
    assert result["status"] == "total_failure"
    assert result["failed"] == ["KOSIS_CPI_YOY", "KOSIS_CORE_CPI_YOY"]

    log = pd.read_csv(data_dir / "kosis_status_log.csv", encoding="utf-8-sig")
    assert int(log.iloc[-1]["success"]) == 0
    assert int(log.iloc[-1]["total"]) == 2

    out = capsys.readouterr().out
    assert "::error::" in out
    assert "0/2" in out


def test_partial_failure_carries_forward_previous_values(data_dir, monkeypatch, capsys):
    _df([("KOSIS_CPI_YOY", 2.5), ("KOSIS_CORE_CPI_YOY", 2.8), ("KOSIS_UNEMP_RATE", 2.0)]).to_csv(
        data_dir / "kosis_latest.csv", index=False, encoding="utf-8-sig")

    monkeypatch.setattr(kf, "collect_all", lambda: _df(
        [("KOSIS_CPI_YOY", 2.83), ("KOSIS_CORE_CPI_YOY", None), ("KOSIS_UNEMP_RATE", 2.1)]))

    kf.main()  # SystemExit 없음

    out = capsys.readouterr().out
    assert "::warning::" in out

    df = pd.read_csv(data_dir / "kosis_latest.csv", encoding="utf-8-sig")
    assert len(df) == 3  # 실패 시리즈 행이 사라지지 않는다
    core = df.loc[df["series_id"] == "KOSIS_CORE_CPI_YOY"].iloc[0]
    assert float(core["value"]) == 2.8  # 직전값 보존
    assert float(core["date"]) == 202611
    assert "수집 실패·직전값 유지" in core["note"]
    assert float(df.loc[df["series_id"] == "KOSIS_CPI_YOY", "value"].iloc[0]) == 2.83

    result = json.loads((data_dir / "kosis_collection_result.json").read_text(encoding="utf-8"))
    assert result["success"] == 2
    assert result["total"] == 3
    assert result["status"] == "partial"
    assert result["failed"] == ["KOSIS_CORE_CPI_YOY"]
    assert result["carried_forward"] == ["KOSIS_CORE_CPI_YOY"]


def test_partial_failure_without_previous_keeps_placeholder_row(data_dir, monkeypatch, capsys):
    _df([("KOSIS_CPI_YOY", 2.5)]).to_csv(
        data_dir / "kosis_latest.csv", index=False, encoding="utf-8-sig")

    monkeypatch.setattr(kf, "collect_all", lambda: _df(
        [("KOSIS_CPI_YOY", 2.83), ("KOSIS_CORE_CPI_YOY", None)]))

    kf.main()

    df = pd.read_csv(data_dir / "kosis_latest.csv", encoding="utf-8-sig")
    assert len(df) == 2
    core = df.loc[df["series_id"] == "KOSIS_CORE_CPI_YOY"].iloc[0]
    assert pd.isna(core["value"])
    assert "수집 실패·결측" in core["note"]

    result = json.loads((data_dir / "kosis_collection_result.json").read_text(encoding="utf-8"))
    assert result["missing"] == ["KOSIS_CORE_CPI_YOY"]
    assert result["carried_forward"] == []


def test_carry_marker_is_not_stacked_across_days(data_dir, monkeypatch):
    # 전날 직전값 보존 표시가 붙은 행을 다시 보존해도 표시는 하나만 남는다
    prev = _df([("KOSIS_CPI_YOY", 2.5), ("KOSIS_UNEMP_RATE", 2.0)])
    prev.loc[0, "note"] = "note KOSIS_CPI_YOY [⚠ 2026-12-23 수집 실패·직전값 유지]"
    prev.to_csv(data_dir / "kosis_latest.csv", index=False, encoding="utf-8-sig")

    monkeypatch.setattr(kf, "collect_all", lambda: _df(
        [("KOSIS_CPI_YOY", None), ("KOSIS_UNEMP_RATE", 2.1)]))
    kf.main()

    df = pd.read_csv(data_dir / "kosis_latest.csv", encoding="utf-8-sig")
    note = df.iloc[0]["note"]
    assert note.count("수집 실패·직전값 유지") == 1
    assert "2026-12-24" in note


def test_all_success_writes_csv_and_result(data_dir, monkeypatch):
    monkeypatch.setattr(kf, "collect_all", lambda: _df(
        [("KOSIS_CPI_YOY", 2.83), ("KOSIS_CORE_CPI_YOY", 2.94)]))
    kf.main()
    df = pd.read_csv(data_dir / "kosis_latest.csv", encoding="utf-8-sig")
    assert len(df) == 2
    result = json.loads((data_dir / "kosis_collection_result.json").read_text(encoding="utf-8"))
    assert result["success"] == 2 and result["total"] == 2
    assert result["status"] == "ok"

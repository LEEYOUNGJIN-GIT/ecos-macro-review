"""merge_macro.py · validate_macro.py · check_kosis_status.py 방어 가드 회귀 테스트 (2026-12-24)."""

import json

import pandas as pd
import pytest

import check_kosis_status as ck
import merge_macro as mm
import validate_macro as vm

COLS = ["series_id", "label", "value", "date", "unit", "stat_code",
        "period", "chg_prev", "chg_mid", "chg_yoy", "note"]


def _rows(ids, prefix="l"):
    return [{
        "series_id": sid,
        "label": f"{prefix} {sid}",
        "value": 1.5,
        "date": "202611",
        "unit": "%",
        "stat_code": "S_I",
        "period": "M",
        "chg_prev": 0.1,
        "chg_mid": 0.2,
        "chg_yoy": 0.3,
        "note": f"note {sid}",
    } for sid in ids]


def _df(ids, prefix="l"):
    return pd.DataFrame(_rows(ids, prefix), columns=COLS)


def _write(path, df):
    df.to_csv(path, index=False, encoding="utf-8-sig")


# ── merge_macro.py ──────────────────────────────────────────────────────────
@pytest.fixture
def merge_env(tmp_path, monkeypatch):
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setattr(mm, "DATA_DIR", d)
    monkeypatch.setattr(mm, "ECOS_CSV", d / "ecos_latest.csv")
    monkeypatch.setattr(mm, "KOSIS_CSV", d / "kosis_latest.csv")
    monkeypatch.setattr(mm, "OUTPUT_CSV", d / "macro_latest.csv")
    return d


def test_merge_keeps_previous_kosis_rows_when_kosis_input_empty(merge_env, capsys):
    ecos = _df(["GOV_BOND_3Y", "BOK_BASE_RATE"], "e").assign(source="ecos")
    kosis_prev = _df(["KOSIS_CPI_YOY", "KOSIS_UNEMP_RATE"], "k").assign(source="kosis")
    _write(merge_env / "macro_latest.csv", pd.concat([ecos, kosis_prev], ignore_index=True))
    _write(merge_env / "ecos_latest.csv", _df(["GOV_BOND_3Y", "BOK_BASE_RATE"], "e"))
    # 헤더만 있는 kosis_latest.csv (전량 실패 시나리오)
    _write(merge_env / "kosis_latest.csv", _df([]))

    out = mm.merge()

    k = out[out["source"] == "kosis"]
    assert set(k["series_id"]) == {"KOSIS_CPI_YOY", "KOSIS_UNEMP_RATE"}
    assert float(k.loc[k["series_id"] == "KOSIS_CPI_YOY", "value"].iloc[0]) == 1.5
    assert "::warning::" in capsys.readouterr().out


def test_merge_fills_missing_kosis_series_from_previous_macro(merge_env, capsys):
    ecos = _df(["GOV_BOND_3Y"], "e").assign(source="ecos")
    kosis_prev = _df(["KOSIS_CPI_YOY", "KOSIS_UNEMP_RATE", "KOSIS_CLI_LEADING"], "k").assign(source="kosis")
    kosis_prev.loc[kosis_prev["series_id"] == "KOSIS_CLI_LEADING", "value"] = 9.99
    _write(merge_env / "macro_latest.csv", pd.concat([ecos, kosis_prev], ignore_index=True))
    _write(merge_env / "ecos_latest.csv", _df(["GOV_BOND_3Y"], "e"))
    # 이번 실행 kosis_latest.csv 는 2개만 (CLI_LEADING 급감)
    _write(merge_env / "kosis_latest.csv", _df(["KOSIS_CPI_YOY", "KOSIS_UNEMP_RATE"], "k"))

    out = mm.merge()
    k = out[out["source"] == "kosis"]
    assert set(k["series_id"]) == {"KOSIS_CPI_YOY", "KOSIS_UNEMP_RATE", "KOSIS_CLI_LEADING"}
    assert float(k.loc[k["series_id"] == "KOSIS_CLI_LEADING", "value"].iloc[0]) == 9.99
    assert "::warning::" in capsys.readouterr().out


def test_merge_with_empty_kosis_and_no_previous_macro_warns_only(merge_env, capsys):
    _write(merge_env / "ecos_latest.csv", _df(["GOV_BOND_3Y"], "e"))
    _write(merge_env / "kosis_latest.csv", _df([]))

    out = mm.merge()
    assert list(out["series_id"]) == ["GOV_BOND_3Y"]
    assert "::warning::" in capsys.readouterr().out


# ── validate_macro.py ───────────────────────────────────────────────────────
@pytest.fixture
def validate_env(tmp_path, monkeypatch):
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setattr(vm, "DATA_DIR", d)
    monkeypatch.setattr(vm, "MACRO_CSV", d / "macro_latest.csv")
    monkeypatch.setattr(vm, "KOSIS_CSV", d / "kosis_latest.csv")
    monkeypatch.setattr(vm, "KOSIS_RESULT_JSON", d / "kosis_collection_result.json")
    return d


def _write_valid_state(d, kosis_ids):
    ecos_ids = [f"ECOS_X_{i:02d}" for i in range(18)]
    ecos = _df(ecos_ids, "e").assign(source="ecos")
    kosis = _df(kosis_ids, "k").assign(source="kosis")
    _write(d / "macro_latest.csv", pd.concat([ecos, kosis], ignore_index=True))
    _write(d / "kosis_latest.csv", _df(kosis_ids, "k"))


def test_validate_errors_when_raw_kosis_is_zero(validate_env):
    kosis_ids = [f"KOSIS_X_{i:02d}" for i in range(8)]
    _write_valid_state(validate_env, kosis_ids)  # 직전값으로 보존된 상태
    (validate_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 0, "total": 12}), encoding="utf-8")

    errors = vm.validate()
    assert any("0/12" in e for e in errors)


def test_validate_errors_on_zero_of_zero(validate_env):
    # kosis_latest.csv 가 헤더 1줄(0행), 결과 JSON 도 없다 — 종전에는 0/0 으로 통과
    ecos = _df([f"ECOS_X_{i:02d}" for i in range(18)], "e").assign(source="ecos")
    _write(validate_env / "macro_latest.csv", ecos)
    _write(validate_env / "kosis_latest.csv", _df([]))

    errors = vm.validate()
    assert any("0/0" in e for e in errors)


def test_validate_passes_normal_state(validate_env):
    kosis_ids = [f"KOSIS_X_{i:02d}" for i in range(8)]
    _write_valid_state(validate_env, kosis_ids)
    (validate_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 12, "total": 12}), encoding="utf-8")

    assert vm.validate() == []


def test_validate_errors_when_merge_lost_kosis_rows(validate_env):
    kosis_ids = [f"KOSIS_X_{i:02d}" for i in range(8)]
    ecos = _df([f"ECOS_X_{i:02d}" for i in range(18)], "e").assign(source="ecos")
    # macro 에는 7개만 (1개 유실)
    kosis_in_macro = _df(kosis_ids[:7], "k").assign(source="kosis")
    _write(validate_env / "macro_latest.csv", pd.concat([ecos, kosis_in_macro], ignore_index=True))
    _write(validate_env / "kosis_latest.csv", _df(kosis_ids, "k"))
    (validate_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 12, "total": 12}), encoding="utf-8")

    errors = vm.validate()
    assert any("유실" in e and "KOSIS_X_07" in e for e in errors)


# ── check_kosis_status.py ───────────────────────────────────────────────────
@pytest.fixture
def check_env(tmp_path, monkeypatch):
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setattr(ck, "DATA_DIR", d)
    monkeypatch.setattr(ck, "RESULT_JSON", d / "kosis_collection_result.json")
    monkeypatch.setattr(ck, "KOSIS_CSV", d / "kosis_latest.csv")
    return d


def test_check_kosis_zero_exits_1(check_env, capsys):
    (check_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 0, "total": 12}), encoding="utf-8")
    with pytest.raises(SystemExit) as ei:
        ck.main()
    assert ei.value.code == 1
    out = capsys.readouterr().out
    assert "0/12" in out and "::error::" in out


def test_check_kosis_zero_of_zero_exits_1(check_env, capsys):
    _write(check_env / "kosis_latest.csv", _df([]))
    with pytest.raises(SystemExit) as ei:
        ck.main()
    assert ei.value.code == 1
    out = capsys.readouterr().out
    assert "0/0" in out and "::error::" in out


def test_check_kosis_partial_warns_but_passes(check_env, capsys):
    (check_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 5, "total": 12}), encoding="utf-8")
    ck.main()  # SystemExit 없음
    out = capsys.readouterr().out
    assert "::warning::" in out and "5/12" in out


def test_check_kosis_full_success(check_env, capsys):
    (check_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 12, "total": 12}), encoding="utf-8")
    ck.main()
    out = capsys.readouterr().out
    assert "[OK]" in out and "12/12" in out


def test_check_kosis_stale_result_date_exits_1(check_env, capsys):
    (check_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 12, "total": 12, "date": "2026-12-23"}), encoding="utf-8")
    with pytest.raises(SystemExit) as ei:
        ck.main()
    assert ei.value.code == 1
    out = capsys.readouterr().out
    assert "::error::" in out and "2026-12-23" in out


def test_check_kosis_today_result_passes(check_env, capsys):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")
    (check_env / "kosis_collection_result.json").write_text(
        json.dumps({"success": 12, "total": 12, "date": today}), encoding="utf-8")
    ck.main()
    assert "[OK]" in capsys.readouterr().out

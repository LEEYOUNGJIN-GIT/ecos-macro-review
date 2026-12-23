"""
scripts/ecos_signals.py
data/macro_latest.csv 를 읽어 12개 파생 신호와 종합 위험도를 계산하고
data/ecos_signals.md 를 생성합니다.

v3.7 (2026-12-23): SIG11 주택시장 — 착공지수(ECOS 901Y066/I15A, 실은 설비투자지수) →
  KOSIS_HOUSING_START_YOY(국토교통부 DT_MLTM_5386 주택건설 착공실적 전국 총계 전년동월비)로 교체
  - 기존 착공지수 지수(60~140) 기반 invert 스코어링은 폐기, YoY 기반으로 변경
  - 제안값 임계값: score_0_10(start_yoy, -20, 20, invert=True) — -20% 이하 위험(10),
    0% 중립(5), +20% 이상 공급 확대(0), -10% 위축 경계. 한국 실측 위기구간 데이터로 미검증.

v3.6 (2026-07-22): SIG07·SIG13 구성요소 축소 — 실측 fetch 검증에서 무효 코드 확인
  - DELINQUENCY_BANK_ALL(901Y054/AB), BSI_ACTUAL_ALL(512Y013/AA:99988),
    BSI_FORECAST_ALL(512Y014/BA:99988)가 실제 ECOS_API_KEY로 StatisticSearch를
    돌려보니 [INFO-200] 오류(무효 stat_code/item_code 조합)로 확인되어
    ecos_fetch.py SERIES에서 제거됨 — v3.5에서 이 값들에 의존하던 SIG07·SIG13도
    함께 수정
  - SIG07 신용 스트레스: 4→3 구성요소(DELINQUENCY_BANK_ALL 제거, DELINQUENCY_HOUSEHOLD는
    유지 — 같은 901Y054 표의 MO3AB 항목은 정상 fetch 확인됨)
  - SIG13 경제심리 종합: 4→2 구성요소(BSI_ACTUAL_ALL·BSI_FORECAST_ALL 제거,
    CCSI·ESI_CYCLE만 유지). BSI_ACTUAL_MFG/BSI_FORECAST_MFG도 코드 자체가 무효로
    확인돼 detail 참고 표시에서 제거

v3.5 (2026-07-22): SIG04·SIG13 신규 구현, SIG07·SIG11 확장 (참조전용 8종 편입)
  - SIG04 기대인플레 디앵커링 신규: EXPECTED_INFLATION(511Y003/FMB) 확보로 구현
    (v3.4까지 "BOK 서베이 데이터 비공개"로 미구현 상태였으나 실측 조회로 확보됨)
  - SIG07 신용 스트레스에 DELINQUENCY_HOUSEHOLD/BANK_ALL(가계·은행 연체율) 추가
  - SIG11 주택시장에 UNSOLD_HOUSING(미분양)·APT_PRICE_NATIONAL(아파트실거래가YoY) 추가
    (APT_PRICE_NATIONAL은 ecos_fetch.py에서 calc_type을 yoy_pct로 변경)
  - SIG13 경제심리 종합 신규: CCSI·ESI순환변동치·BSI실적·전망(전산업) 복합
    (심리·기대 데이터는 실측 데이터(SIG06·SIG08)와 분리해 연성-경성 괴리 자체를 신호로 유지)
  - 신규 임계치는 전부 제안값(확정 전 검토 권장) — 한국 실측 위기구간 데이터로 미검증
  - FX_RESERVES·HOUSEHOLD_LOANS(스톡 지표), LOAN_SURVEY_1~3·EXPORT/IMPORT_CN·US_YOY
    (의미 미검증)는 이번 라운드에서 참조전용 유지

v3.4 (2026-07-22): SIG02·SIG03·SIG06·SIG08 KOSIS 차단 대응 ECOS 재배포 대체 확대
  - discover_ecos_codes.py 실측 조회로 CORE_CPI_YOY(901Y010/QB), CLI_COINCIDENT
    /CLI_LEADING(901Y067/I16D·I16E), SERVICE_PROD_YOY(901Y038/I51A) 확보
  - SIG02(실질금리갭)·SIG03(인플레이션 레짐)의 근원CPI, SIG06(내수·소비)의
    서비스업생산, SIG08(경기사이클)의 동행·선행지수가 전부 g_fallback 적용
  - "근원CPI/CLI/서비스업생산은 ECOS 대체 없음"이라던 v3.2까지의 문서화가
    틀렸음이 드러남 — StatisticItemList 실측 조회 결과로 정정

v3.2 (2026-07-22): SIG03·SIG09 KOSIS 차단 대응 ECOS 재배포 대체(g_fallback)
  - KOSIS_CPI_YOY/KOSIS_INDPRO_YOY 미수집 시 ECOS CPI_YOY/INDPRO_YOY 로 자동 대체
  - 근원CPI(SIG02)는 검증된 ECOS 대체 코드가 없어 KOSIS 단일 소스 유지 — 상세문에 명시

v3.1 (2026-05-27): 근원CPI·신호 산식 개선
  - SIG02 실질금리 갭 정규화 (-2,3)→(-4,4) — 깊은 음의 실질금리 클리핑 완화
  - SIG06 내수·소비: 소매+서비스 복합값·복합 전기비 표시
  - SIG12 KOSPI 정규화 상한 8000→10000 (2026년 지수 수준 반영)

v3.0 (2026-05-27): ECOS+KOSIS 통합 플랜 v1
  - INPUT_CSV: ecos_latest.csv → macro_latest.csv
  - SIG06 내수·소비 신규 구현 (KOSIS_RETAIL_YOY + KOSIS_SERVICE_PROD_YOY)
  - series_id 키 매핑: CPI/CORE_CPI/실업률/고용률/취업자/CLI/INDPRO/소매·서비스
  - 각 신호 함수 return dict에 date 키 추가
  - build_md() 요약표에 기준일 컬럼 추가
  - 신호별 상세 섹션에 **기준일** 항목 추가
  - build_md() 상단에 기준일 이질성 경고 블록 추가
  - 보고서 footer → ECOS + KOSIS 출처 반영

v2.5 (2026-05-27):
  load_data(): chg_prev / chg_yoy 컬럼 로딩 추가
  각 신호 함수: chg_prev(전기비) 필드 추가
  build_md(): 요약표에 전기비 컬럼 추가

v2.2 (2026-05-26):
  SIG02 실질금리 갭: CORE_CPI_YOY 데이터 정정으로 자동 개선
  SIG11 주택시장: KB주택가격지수(YoY) 기반으로 재설계

소거된 신호:
  SIG10 수출 모멘텀 — KOSIS 관세청 수출입 Open API tblId 미확인 (v1.2 제거).
    v3.4에서 ECOS EXPORT_CN_YOY/EXPORT_US_YOY(901Y121)로 대체를 시도했으나
    실측 fetch에서 INFO-200 확인되어 v3.6에서 완전히 제거됨 — 대체 원자료 없음
"""

import sys
from pathlib import Path
from datetime import datetime, date
from zoneinfo import ZoneInfo

import pandas as pd
import numpy as np

_KST = ZoneInfo("Asia/Seoul")

DATA_DIR  = Path(__file__).parent.parent / "data"
INPUT_CSV = DATA_DIR / "macro_latest.csv"
OUTPUT_MD = DATA_DIR / "ecos_signals.md"


# ---------------------------------------------------------------------------
# 유틸
# ---------------------------------------------------------------------------
def load_data() -> dict[str, float | None]:
    """CSV → {series_id: value, series_id+'__date': date_str,
              series_id+'__chg_prev': chg_prev, ...} 딕셔너리 반환."""
    if not INPUT_CSV.exists():
        sys.exit(
            f"[ERROR] {INPUT_CSV} 파일이 없습니다. "
            "ecos_fetch.py → kosis_fetch.py → merge_macro.py 순서로 실행하세요."
        )
    df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")
    values = dict(zip(df["series_id"], pd.to_numeric(df["value"], errors="coerce")))
    for _, row in df.iterrows():
        sid = row["series_id"]
        values[f"{sid}__date"] = str(row.get("date", "N/A"))
        for col in ("chg_prev", "chg_mid", "chg_yoy"):
            if col in df.columns:
                v = row.get(col)
                if pd.notna(v) and str(v) not in ("", "nan"):
                    try:
                        values[f"{sid}__{col}"] = float(v)
                    except (ValueError, TypeError):
                        pass
    return values


def g(data: dict, key: str) -> float | None:
    """None-safe 값 조회 (float 전용). 문자열 키(__date 등)는 data.get() 직접 사용."""
    v = data.get(key)
    return None if (v is None or (isinstance(v, float) and np.isnan(v))) else v


def gdate(data: dict, series_id: str) -> str:
    """series_id 에 대한 기준일 문자열 반환."""
    raw = str(data.get(f"{series_id}__date", "N/A"))
    if len(raw) == 6 and raw.isdigit():    # YYYYMM → YYYY-MM
        return f"{raw[:4]}-{raw[4:]}"
    if len(raw) == 8 and raw.isdigit():    # YYYYMMDD → YYYY-MM-DD
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    return raw


def g_fallback(data: dict, primary: str, fallback: str) -> tuple[float | None, str]:
    """KOSIS(primary)가 GitHub Actions에서 간헐 차단되는 문제 대응.
    primary 값이 없으면 fallback(ECOS 재배포)을 사용한다. (value, 실제 사용된 series_id) 반환."""
    v = g(data, primary)
    if v is not None:
        return v, primary
    v = g(data, fallback)
    if v is not None:
        return v, fallback
    return None, primary


def score_0_10(value: float | None, low: float, high: float, invert: bool = False) -> float | None:
    """value를 [low, high] 구간에서 0-10 점수로 정규화."""
    if value is None:
        return None
    clipped = max(low, min(high, value))
    raw = (clipped - low) / (high - low) * 10.0
    return round(10.0 - raw if invert else raw, 2)


def fmt(v: float | None, decimals: int = 2) -> str:
    if v is None:
        return "N/A"
    return f"{v:.{decimals}f}"


def base_effect_note(chg_prev: float | None, threshold: float = 5.0) -> str:
    """YoY 가속도 |chg_prev| > threshold 시 기저효과 경고."""
    if chg_prev is not None and abs(chg_prev) > threshold:
        return " ⚠️기저효과"
    return ""


def _coverage_note(scored_vals: list, total: int) -> str:
    """구성요소 중 실제 값이 있는 개수를 '(N개 중 M개 반영)' 형태로 반환.
    전부 반영된 경우 빈 문자열."""
    m = len(scored_vals)
    if m >= total:
        return ""
    return f" ({total}개 중 {m}개 반영)"


# ---------------------------------------------------------------------------
# 5단계 위험 라벨
# ---------------------------------------------------------------------------
RISK_LEVELS = [
    (0,   2,   "🟢 안정",   "Stable"),
    (2,   4,   "🔵 주의",   "Caution"),
    (4,   6,   "🟡 경계",   "Warning"),
    (6,   8,   "🟠 위험",   "Risk"),
    (8,   10,  "🔴 심각",   "Critical"),
]


def risk_label(score: float | None) -> str:
    if score is None:
        return "⚪ N/A"
    for lo, hi, label, _ in RISK_LEVELS:
        if lo <= score < hi:
            return label
    return "🔴 심각"


def overall_risk(scores: list[float | None]) -> float | None:
    valid = [s for s in scores if s is not None]
    if not valid:
        return None
    avg = np.mean(valid)
    mx  = max(valid)
    return round(0.7 * avg + 0.3 * mx, 2)


def fmt_chg(chg: float | None) -> str:
    if chg is None:
        return "-"
    av = abs(chg)
    if av >= 10_000:
        return f"{chg:+,.0f}"
    elif av >= 1:
        return f"{chg:+.2f}"
    else:
        return f"{chg:+.4f}"


def trend_arrow(chg: float | None, threshold: float = 0.05) -> str:
    if chg is None:
        return ""
    return " 🔺" if chg > threshold else (" 🔻" if chg < -threshold else " ➡️")


# ---------------------------------------------------------------------------
# 신호 계산 함수 (12개: SIG01-09·11-13)
# ---------------------------------------------------------------------------
def sig_01_term_spread(d: dict) -> dict:
    """1. 장단기 금리 스프레드 (국고채 10Y - 기준금리)"""
    g10  = g(d, "GOV_BOND_10Y")
    base = g(d, "BOK_BASE_RATE")
    spread = round(g10 - base, 4) if (g10 is not None and base is not None) else None
    if spread is None:
        score = None
    elif spread < 0:
        score = round(min(10.0, 6.0 + abs(spread) * 2), 2)
    else:
        score = round(max(0.0, 4.0 - spread), 2)
    g10_chg  = g(d, "GOV_BOND_10Y__chg_prev")
    base_chg = g(d, "BOK_BASE_RATE__chg_prev")
    chg_prev = round(g10_chg - base_chg, 4) if (g10_chg is not None and base_chg is not None) else None
    return {
        "id": "SIG01", "name": "장단기 금리 스프레드",
        "value": spread, "unit": "%p",
        "date": gdate(d, "GOV_BOND_10Y"),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": f"국고채10Y({fmt(g10)}) - 기준금리({fmt(base)}) = {fmt(spread)}%p",
        "threshold": "역전(<0) → 침체 경고",
        "score": score,
    }


def sig_02_real_rate_gap(d: dict) -> dict:
    """2. 실질금리 갭 (기준금리 - 근원CPI YoY, 농산물·석유류제외)

    근원CPI는 KOSIS_CORE_CPI_YOY 우선, 차단 시 ECOS 재배포(CORE_CPI_YOY, 901Y010/QB)로 대체.
    """
    base = g(d, "BOK_BASE_RATE")
    core, core_src = g_fallback(d, "KOSIS_CORE_CPI_YOY", "CORE_CPI_YOY")
    gap  = round(base - core, 4) if (base is not None and core is not None) else None
    score = score_0_10(gap, -4.0, 4.0)
    base_chg = g(d, "BOK_BASE_RATE__chg_prev")
    core_chg = g(d, f"{core_src}__chg_prev")
    chg_prev = round(base_chg - core_chg, 4) if (base_chg is not None and core_chg is not None) else None
    core_note = " [ECOS 재배포 대체]" if core_src == "CORE_CPI_YOY" else ""
    detail = f"기준금리({fmt(base)}) - 근원CPI({fmt(core)}{core_note}) = {fmt(gap)}%p"
    if core is None:
        detail += " — 근원CPI 미수집(KOSIS·ECOS 모두 실패)"
    return {
        "id": "SIG02", "name": "실질금리 갭",
        "value": gap, "unit": "%p",
        "date": gdate(d, core_src),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": detail,
        "threshold": "≥2.0 강한 긴축 / ≤-1.0 완화",
        "score": score,
    }


def sig_03_inflation_regime(d: dict) -> dict:
    """3. 인플레이션 레짐 (CPI, 근원CPI, PPI 복합)

    CPI는 KOSIS_CPI_YOY 우선, 차단 시 ECOS 재배포(CPI_YOY, 901Y009/0)로 대체.
    근원CPI는 KOSIS_CORE_CPI_YOY 우선, 차단 시 ECOS 재배포(CORE_CPI_YOY, 901Y010/QB)로 대체.
    """
    cpi, cpi_src   = g_fallback(d, "KOSIS_CPI_YOY", "CPI_YOY")
    core, core_src = g_fallback(d, "KOSIS_CORE_CPI_YOY", "CORE_CPI_YOY")
    ppi  = g(d, "PPI_YOY")
    vals = [v for v in [cpi, core, ppi] if v is not None]
    composite = round(float(np.mean(vals)), 4) if vals else None
    score = score_0_10(composite, -1.0, 6.0)
    chg_vals = [v for v in [g(d, f"{cpi_src}__chg_prev"),
                             g(d, f"{core_src}__chg_prev"),
                             g(d, "PPI_YOY__chg_prev")] if v is not None]
    chg_prev = round(float(np.mean(chg_vals)), 4) if chg_vals else None
    cpi_note  = " [ECOS 재배포 대체]" if cpi_src == "CPI_YOY" else ""
    core_note = " [ECOS 재배포 대체]" if core_src == "CORE_CPI_YOY" else ""
    return {
        "id": "SIG03", "name": "인플레이션 레짐",
        "value": composite, "unit": "% (복합평균)",
        "date": gdate(d, cpi_src),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": (f"CPI({fmt(cpi)}{cpi_note}) / 근원CPI({fmt(core)}{core_note}) / PPI({fmt(ppi)}) "
                   f"→ 복합 {fmt(composite)}%"),
        "threshold": "≥3.5 고인플레 / ≤1.0 디플레 경계",
        "score": score,
    }


def sig_04_inflation_expectation(d: dict) -> dict:
    """4. 기대인플레 디앵커링 (향후1년 기대인플레이션율)

    ECOS 511Y003/FMB 단일 소스. KOSIS 동등 시리즈 없음 — g() 직접 사용.
    """
    exp_inf = g(d, "EXPECTED_INFLATION")
    # 제안값 — 확정 전 검토 권장: 한국 기대인플레 실측 위기구간 앵커 미확인.
    # BOK 물가안정목표 2% 기준 상방 괴리 폭으로 임시 스케일.
    score = score_0_10(exp_inf, 1.0, 4.5) if exp_inf is not None else None
    chg_prev = g(d, "EXPECTED_INFLATION__chg_prev")
    return {
        "id": "SIG04", "name": "기대인플레 디앵커링",
        "value": exp_inf, "unit": "% (향후1년 기대인플레이션율)",
        "date": gdate(d, "EXPECTED_INFLATION"),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": f"향후1년 기대인플레이션율({fmt(exp_inf)}%) [ECOS 511Y003/FMB, KOSIS 대체 없음]",
        "threshold": "제안값(확정 전 검토 권장) ≥3.5 상방 디앵커링 경계 / ≤1.0 하방(디플레 우려)",
        "score": score,
    }


def sig_05_labor_market(d: dict) -> dict:
    """5. 노동시장 종합"""
    unemp    = g(d, "KOSIS_UNEMP_RATE")
    emp_chg  = g(d, "KOSIS_EMP_CHANGE")
    emp_rate = g(d, "KOSIS_EMP_RATE")
    s_unemp  = score_0_10(unemp, 2.0, 5.0)
    s_emp    = score_0_10(emp_chg, -100.0, 300.0, invert=True) if emp_chg is not None else None
    s_erate  = score_0_10(emp_rate, 58.0, 63.0, invert=True) if emp_rate is not None else None
    vals     = [v for v in [s_unemp, s_emp, s_erate] if v is not None]
    score    = round(float(np.mean(vals)), 2) if vals else None
    chg_prev = g(d, "KOSIS_UNEMP_RATE__chg_prev")
    return {
        "id": "SIG05", "name": "노동시장 종합",
        "value": unemp, "unit": "% (실업률)",
        "date": gdate(d, "KOSIS_UNEMP_RATE"),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": (f"실업률({fmt(unemp)}%) / 취업자증감({fmt(emp_chg, 0)}천명) / "
                   f"고용률({fmt(emp_rate)}%)"),
        "threshold": "실업률 ≥4.5 위험 / 고용률 ≤59 경보",
        "score": score,
    }


def sig_06_domestic_demand(d: dict) -> dict:
    """6. 내수·소비 (소매판매 YoY + 서비스업생산 YoY)

    서비스업생산은 KOSIS_SERVICE_PROD_YOY 우선, 차단 시 ECOS 재배포
    (SERVICE_PROD_YOY, 901Y038/I51A)로 대체. 소매판매는 ECOS 대체 없음(KOSIS 단일 소스).
    """
    retail = g(d, "KOSIS_RETAIL_YOY")
    svc, svc_src = g_fallback(d, "KOSIS_SERVICE_PROD_YOY", "SERVICE_PROD_YOY")
    vals   = [v for v in [retail, svc] if v is not None]
    composite = round(float(np.mean(vals)), 2) if vals else None
    # 점수: 높은 성장(호조)이 낮은 점수 → invert=True (위험 점수 체계)
    s_ret = score_0_10(retail, -5.0, 15.0, invert=True) if retail is not None else None
    s_svc = score_0_10(svc,    -5.0, 15.0, invert=True) if svc    is not None else None
    svals = [v for v in [s_ret, s_svc] if v is not None]
    score = round(float(np.mean(svals)), 2) if svals else None
    chg_vals = [v for v in [g(d, "KOSIS_RETAIL_YOY__chg_prev"),
                             g(d, f"{svc_src}__chg_prev")] if v is not None]
    chg_prev = round(float(np.mean(chg_vals)), 4) if chg_vals else None
    svc_chg  = g(d, f"{svc_src}__chg_prev")
    svc_note = " [ECOS 재배포 대체]" if svc_src == "SERVICE_PROD_YOY" else ""
    return {
        "id": "SIG06", "name": "내수·소비",
        "value": composite, "unit": "% YoY (소매·서비스 복합)",
        "date": gdate(d, "KOSIS_RETAIL_YOY"),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": (f"소매판매YoY({fmt(retail)}%) / 서비스업생산YoY({fmt(svc)}{svc_note}%)"
                   f"{base_effect_note(svc_chg)} "
                   f"→ 복합 {fmt(composite)}% [익월 말 발표]"),
        "threshold": "복합 YoY <-2% 경계 / <-5% 위험 / 서비스 동반 부진 시 복합 신호",
        "score": score,
    }


def sig_07_credit_stress(d: dict) -> dict:
    """7. 신용 스트레스 (회사채-국채 스프레드, CD-기준금리 스프레드, 가계대출 연체율)

    DELINQUENCY_BANK_ALL(901Y054/AB)은 v3.6에서 제거됨 — 실측 fetch 결과 [INFO-200]
    (무효 stat_code/item_code 조합)으로 확인. 같은 표(901Y054)의 DELINQUENCY_HOUSEHOLD
    (MO3AB)는 정상 fetch되어 그대로 유지.
    """
    credit_sp = g(d, "CREDIT_SPREAD")
    cd_sp     = g(d, "CD_BOK_SPREAD")
    delinq_hh = g(d, "DELINQUENCY_HOUSEHOLD")
    s_credit  = score_0_10(credit_sp, 0.3, 4.0) if credit_sp is not None else None
    s_cd      = score_0_10(cd_sp, 0.0, 1.5)     if cd_sp     is not None else None
    # 제안값 — 확정 전 검토 권장: 국내 가계 연체율 실측 위기구간 앵커 미확인.
    s_delinq_hh = score_0_10(delinq_hh, 0.3, 2.0) if delinq_hh is not None else None
    vals  = [v for v in [s_credit, s_cd, s_delinq_hh] if v is not None]
    score = round(float(np.mean(vals)), 2) if vals else None
    bbb_chg    = g(d, "CORP_BOND_BBB_MINUS__chg_prev")
    bond3y_chg = g(d, "GOV_BOND_3Y__chg_prev")
    chg_prev   = round(bbb_chg - bond3y_chg, 4) if (bbb_chg is not None and bond3y_chg is not None) else None
    return {
        "id": "SIG07", "name": "신용 스트레스",
        "value": credit_sp, "unit": "%p (크레딧 스프레드)",
        "date": gdate(d, "CREDIT_SPREAD"),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": (f"회사채BBB-국채3Y({fmt(credit_sp)}%p) / CD-기준금리({fmt(cd_sp)}%p) / "
                   f"가계대출연체율({fmt(delinq_hh)}%)"
                   f"{_coverage_note(vals, 3)}"),
        "threshold": ("크레딧 스프레드 ≥2.0 경계 / ≥3.0 위험 / "
                      "연체율(제안값·확정 전 검토 권장) ≥1.5 경계"),
        "score": score,
    }


def sig_08_business_cycle(d: dict) -> dict:
    """8. 경기 사이클 (동행·선행지수 순환변동치)

    KOSIS_CLI_COINCIDENT/LEADING 우선, 차단 시 ECOS 재배포(CLI_COINCIDENT,
    CLI_LEADING — 901Y067/I16D·I16E)로 대체.
    """
    coin, coin_src = g_fallback(d, "KOSIS_CLI_COINCIDENT", "CLI_COINCIDENT")
    lead, lead_src = g_fallback(d, "KOSIS_CLI_LEADING", "CLI_LEADING")
    s_coin = score_0_10(coin, 94.0, 102.0, invert=True) if coin is not None else None
    s_lead = score_0_10(lead, 94.0, 102.0, invert=True) if lead is not None else None
    vals  = [v for v in [s_coin, s_lead] if v is not None]
    score = round(float(np.mean(vals)), 2) if vals else None
    chg_prev = g(d, f"{coin_src}__chg_prev")
    coin_note = " [ECOS 재배포 대체]" if coin_src == "CLI_COINCIDENT" else ""
    lead_note = " [ECOS 재배포 대체]" if lead_src == "CLI_LEADING" else ""
    return {
        "id": "SIG08", "name": "경기 사이클",
        "value": coin, "unit": "지수 (동행순환변동치)",
        "date": gdate(d, coin_src),
        "chg_prev": chg_prev, "chg_unit": "pt",
        "detail": (f"동행지수순환변동({fmt(coin)}{coin_note}) / 선행지수순환변동({fmt(lead)}{lead_note}) "
                   "[약 2개월 발표 지연]"),
        "threshold": "<98 경기 하강 / <96 침체 신호",
        "score": score,
    }


def sig_09_industrial_production(d: dict) -> dict:
    """9. 산업생산 모멘텀 (광공업생산지수 전년비)

    KOSIS_INDPRO_YOY 우선, 차단 시 ECOS 재배포(INDPRO_YOY, 901Y033/AB00/1)로 대체.
    """
    indpro, indpro_src = g_fallback(d, "KOSIS_INDPRO_YOY", "INDPRO_YOY")
    score    = score_0_10(indpro, -10.0, 15.0, invert=True) if indpro is not None else None
    chg_prev = g(d, f"{indpro_src}__chg_prev")
    src_note = " [ECOS 재배포 대체]" if indpro_src == "INDPRO_YOY" else " [통계청 KOSIS, 익월 말 발표]"
    return {
        "id": "SIG09", "name": "산업생산 모멘텀",
        "value": indpro, "unit": "% YoY (광공업생산)",
        "date": gdate(d, indpro_src),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": f"광공업생산지수 전년비({fmt(indpro)}%){base_effect_note(chg_prev)}{src_note}",
        "threshold": "YoY <-5% 경계 / <-10% 위험 / >10% 호조",
        "score": score,
    }


def sig_11_housing_market(d: dict) -> dict:
    """11. 주택시장 (KB매매·전세 YoY, 착공 YoY, 미분양(전국), 아파트실거래가YoY(전국) 복합)

    착공은 KOSIS_HOUSING_START_YOY(국토교통부 DT_MLTM_5386 전국 총계, 전년동월비)를 사용.
    기존 ECOS HOUSING_START(901Y066/I15A)는 실제 응답이 설비투자지수 원지수여서 v3.7에서 제거.
    """
    kb_buy    = g(d, "KB_HOUSE_YOY")
    kb_jeonse = g(d, "KB_JEONSE_YOY")
    start_yoy = g(d, "KOSIS_HOUSING_START_YOY")
    unsold    = g(d, "UNSOLD_HOUSING")
    apt_yoy   = g(d, "APT_PRICE_NATIONAL")
    s_buy     = score_0_10(kb_buy, -5.0, 15.0)         if kb_buy    is not None else None
    s_jeonse  = score_0_10(kb_jeonse, -5.0, 15.0)      if kb_jeonse is not None else None
    # 제안값 — 확정 전 검토 권장: 착공 YoY (-20%, +20%) 선형, invert=True(착공 급감 = 위험).
    # -20% 이하 위험(10) / -10% 위축 경계(7.5) / 0% 중립(5) / +20% 이상 확대(0).
    s_start   = score_0_10(start_yoy, -20.0, 20.0, invert=True) if start_yoy is not None else None
    # 제안값 — 확정 전 검토 권장: 전국 미분양 실측 위기구간 앵커 미확인.
    s_unsold  = score_0_10(unsold, 20000.0, 90000.0) if unsold is not None else None
    # 제안값 — 확정 전 검토 권장: 아파트실거래가(전국)YoY가 KB매매가격YoY와 동일 스케일이라는
    # 가정. 산출방법론(실거래신고 vs 호가) 달라 검증 필요.
    s_apt     = score_0_10(apt_yoy, -5.0, 15.0)      if apt_yoy is not None else None
    vals      = [v for v in [s_buy, s_jeonse, s_start, s_unsold, s_apt] if v is not None]
    score     = round(float(np.mean(vals)), 2) if vals else None
    chg_prev  = g(d, "KB_HOUSE_YOY__chg_prev")
    return {
        "id": "SIG11", "name": "주택시장",
        "value": kb_buy, "unit": "% YoY (KB매매가격)",
        "date": gdate(d, "KB_HOUSE_YOY"),
        "chg_prev": chg_prev, "chg_unit": "%p",
        "detail": (f"KB매매가격YoY({fmt(kb_buy)}%) / KB전세가격YoY({fmt(kb_jeonse)}%) / "
                   f"착공YoY(전국)({fmt(start_yoy)}%) / 미분양(전국)({fmt(unsold, 0)}호) / "
                   f"아파트실거래가YoY(전국)({fmt(apt_yoy)}%)"
                   f"{_coverage_note(vals, 5)}"),
        "threshold": ("매매가격 YoY >10% 과열 / 착공 YoY < -10% 공급 위축 경계·< -20% 위험 / "
                      "미분양(제안값·확정 전 검토 권장) ≥90000호 위험"),
        "score": score,
    }


def sig_12_kospi_regime(d: dict) -> dict:
    """12. KOSPI 레짐 (SIG12 전용 — 레짐 성장 점수 제외)"""
    kospi  = g(d, "KOSPI")
    score  = score_0_10(kospi, 5000.0, 12000.0, invert=True) if kospi is not None else None
    chg_prev = g(d, "KOSPI__chg_prev")
    return {
        "id": "SIG12", "name": "KOSPI 레짐",
        "value": kospi, "unit": "pt",
        "date": gdate(d, "KOSPI"),
        "chg_prev": chg_prev, "chg_unit": "pt",
        "detail": f"KOSPI({fmt(kospi, 0)}pt) [ECOS 802Y001 일별, SIG12 전용]",
        "threshold": "KOSPI <6000 하락 경계 / <5000 약세장 / <4000 심각 (2026년 ~8000pt 기준)",
        "score": score,
    }


def sig_13_economic_sentiment(d: dict) -> dict:
    """13. 경제심리 종합 (CCSI, ESI순환변동치 복합)

    BSI_ACTUAL_ALL/MFG·BSI_FORECAST_ALL/MFG(512Y013/512Y014)는 v3.6에서 제거됨 —
    실측 fetch 결과 전부 [INFO-200](무효 stat_code/item_code 조합)으로 확인,
    ecos_fetch.py SERIES에서도 제거되어 더 이상 조회 대상 아님.
    ESI_RAW/NEWS_SENTIMENT(고빈도)는 detail 참고 표시만, 점수 미반영 — 경성지표
    (SIG06·SIG08)와 분리된 '기대·심리' 신호로 유지해 연성-경성 데이터 괴리 자체를
    신호로 남긴다.
    """
    ccsi     = g(d, "CCSI")
    esi_cyc  = g(d, "ESI_CYCLE")
    esi_raw  = g(d, "ESI_RAW")
    news     = g(d, "NEWS_SENTIMENT")

    # 제안값 — 확정 전 검토 권장: 100=중립 기준선은 심리지수 계열 공통 관행이나 저역/고역
    # 폭은 한국 실측 경기저점·과열기 데이터로 검증 안 됨.
    s_ccsi    = score_0_10(ccsi,    70.0, 115.0, invert=True) if ccsi    is not None else None
    s_esi_cyc = score_0_10(esi_cyc, 92.0, 108.0, invert=True) if esi_cyc is not None else None
    vals  = [v for v in [s_ccsi, s_esi_cyc] if v is not None]
    score = round(float(np.mean(vals)), 2) if vals else None
    chg_prev = g(d, "CCSI__chg_prev")
    return {
        "id": "SIG13", "name": "경제심리 종합",
        "value": ccsi, "unit": "지수 (CCSI)",
        "date": gdate(d, "CCSI"),
        "chg_prev": chg_prev, "chg_unit": "pt",
        "detail": (f"CCSI({fmt(ccsi)}) / ESI순환치({fmt(esi_cyc)})"
                   f"{_coverage_note(vals, 2)} "
                   f"— 참고(점수 미반영): ESI원계열({fmt(esi_raw)}) / "
                   f"뉴스심리·일별({fmt(news)})"),
        "threshold": "제안값(확정 전 검토 권장) CCSI ≤85 비관 경계",
        "score": score,
    }


# ---------------------------------------------------------------------------
# 전체 신호 실행
# ---------------------------------------------------------------------------
SIGNAL_FUNCS = [
    sig_01_term_spread, sig_02_real_rate_gap, sig_03_inflation_regime,
    sig_04_inflation_expectation,   # v3.5 신규: EXPECTED_INFLATION(511Y003/FMB) 확보로 구현
    sig_05_labor_market,
    sig_06_domestic_demand,     # v3.0 신규: KOSIS 소매판매+서비스업생산
    sig_07_credit_stress, sig_08_business_cycle,
    sig_09_industrial_production,
    sig_11_housing_market, sig_12_kospi_regime,
    sig_13_economic_sentiment,      # v3.5 신규: CCSI/ESI순환치/BSI실적·전망(전산업)
]


def run_all_signals(data: dict) -> list[dict]:
    results = []
    for func in SIGNAL_FUNCS:
        sig = func(data)
        sig["risk_label"] = risk_label(sig.get("score"))
        results.append(sig)
    return results


# ---------------------------------------------------------------------------
# 기준일 이질성 경고 블록
# ---------------------------------------------------------------------------
def _build_staleness_block(data: dict, generated_at: str, signals: list[dict]) -> str:
    """지연 지표 및 수집 실패(N/A) 신호를 점검해 경고 블록 생성."""
    today = date.today()

    # 2개월 이상 지연 여부 확인 대상
    CHECK_MAP = [
        ("SIG08", "KOSIS_CLI_COINCIDENT"),
        ("SIG09", "KOSIS_INDPRO_YOY"),
        ("SIG06", "KOSIS_RETAIL_YOY"),
        ("SIG11", "APT_PRICE_NATIONAL"),  # 제안 — 확정 전 검토 권장(등기 기반 실거래 신고 특성상 지연 가능성)
    ]
    stale_items: list[str] = []
    for sig_id, sid in CHECK_MAP:
        raw = str(data.get(f"{sid}__date", "N/A"))
        if len(raw) == 6 and raw.isdigit():
            try:
                obs = date(int(raw[:4]), int(raw[4:6]), 1)
                months_lag = (today.year - obs.year) * 12 + (today.month - obs.month)
                if months_lag >= 2:
                    stale_items.append(f"{sig_id}({months_lag}개월 지연)")
            except Exception:
                pass

    # 수집 실패(score=None)인 신호 감지
    na_sigs = [s["id"] for s in signals if s.get("score") is None]

    lines = [f"> **데이터 기준일 현황** (생성: {generated_at})"]
    lines.append("> - 최신(익월 초~중): CPI·고용(SIG03·SIG05) / 생산·소비(SIG06·SIG09) 익월 말")
    if na_sigs:
        lines.append(f"> - ⚠️ **수집 실패로 N/A**: {', '.join(na_sigs)}"
                     " — 데이터 미수집. 해당 신호는 분석 제외.")
    if stale_items:
        lines.append("> - ⚠️ 2개월+ 지연: " + ", ".join(stale_items)
                     + " — 통계청 발표 특성, 분석 시 유의")
    if not na_sigs and not stale_items:
        lines.append("> - 지연·미수집 지표 없음 (모든 지표 정상)")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 마크다운 보고서 생성
# ---------------------------------------------------------------------------
def build_md(signals: list[dict], generated_at: str, data: dict) -> str:
    scores      = [s.get("score") for s in signals]
    total       = overall_risk(scores)
    total_label = risk_label(total)

    staleness_block = _build_staleness_block(data, generated_at, signals)

    lines = [
        "# ECOS + KOSIS 거시경제 신호 대시보드",
        "",
        f"**생성일시**: {generated_at} (KST)",
        "",
        staleness_block,
        "",
        "---",
        "",
        "## 종합 위험도",
        "",
        f"| 구분 | 점수 (0-10) | 등급 |",
        f"|-----|-----------|-----|",
        f"| **종합 위험도** (70%×평균 + 30%×최대) | **{fmt(total)}** | **{total_label}** |",
        "",
        "---",
        "",
        f"## {len(signals)}개 신호 요약",
        "",
        "| ID | 신호명 | 현재값 | 기준일 | 전기비 | 점수 | 등급 |",
        "|----|------|------|------|------|-----|-----|",
    ]

    for s in signals:
        val_str   = f"{fmt(s['value'])} {s['unit']}" if s["value"] is not None else "N/A"
        date_str  = s.get("date", "N/A")
        chg       = s.get("chg_prev")
        chg_u     = s.get("chg_unit", "")
        chg_str   = f"{fmt_chg(chg)}{(' ' + chg_u) if chg_u and chg is not None else ''}{trend_arrow(chg)}"
        score_str = fmt(s.get("score"))
        lines.append(
            f"| {s['id']} | {s['name']} | {val_str} | {date_str}"
            f" | {chg_str} | {score_str} | {s['risk_label']} |"
        )

    lines += ["", "---", "", "## 신호별 상세"]

    for s in signals:
        chg   = s.get("chg_prev")
        chg_u = s.get("chg_unit", "")
        chg_line = f"{fmt_chg(chg)}{(' ' + chg_u) if chg_u and chg is not None else ''}{trend_arrow(chg)}"
        lines += [
            "",
            f"### {s['id']} {s['name']}",
            "",
            f"- **현재값**: {fmt(s['value'])} {s['unit']}",
            f"- **기준일**: {s.get('date', 'N/A')}",
            f"- **전기비**: {chg_line}",
            f"- **신호 점수**: {fmt(s.get('score'))} / 10.0",
            f"- **등급**: {s['risk_label']}",
            f"- **세부 내역**: {s['detail']}",
            f"- **임계 기준**: {s['threshold']}",
        ]

    lines += [
        "",
        "---",
        "",
        "## 등급 기준표",
        "",
        "| 등급 | 점수 범위 | 시사점 |",
        "|-----|---------|------|",
        "| 🟢 안정 | 0 - 2 | 현재 리스크 낮음, 정상 범위 |",
        "| 🔵 주의 | 2 - 4 | 모니터링 강화 필요 |",
        "| 🟡 경계 | 4 - 6 | 정책 대응 또는 포지션 점검 |",
        "| 🟠 위험 | 6 - 8 | 방어적 포지셔닝 권고 |",
        "| 🔴 심각 | 8 - 10 | 즉각적 리스크 관리 필요 |",
        "",
        "> 출처: 한국은행 ECOS API + 통계청 KOSIS API | "
        "본 보고서는 자동 생성되며 투자 권고가 아닙니다.",
    ]

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 엔트리포인트
# ---------------------------------------------------------------------------
def main() -> None:
    print("=" * 60)
    print("거시경제 신호 대시보드 생성 시작 (ECOS + KOSIS)")
    print("=" * 60)

    data = load_data()
    print(f"  로드된 지표 수: {sum(1 for k in data if '__' not in k)}")

    signals = run_all_signals(data)

    scores = [s.get("score") for s in signals]
    total  = overall_risk(scores)
    print(f"\n  종합 위험도: {fmt(total)} / 10.0  {risk_label(total)}")
    print()
    for s in signals:
        print(f"  {s['id']} {s['name']:<20} 점수: {fmt(s.get('score')):<6} "
              f"{s['risk_label']}  기준일: {s.get('date', 'N/A')}")

    generated_at = datetime.now(_KST).strftime("%Y-%m-%d %H:%M:%S")
    md = build_md(signals, generated_at, data)
    OUTPUT_MD.write_text(md, encoding="utf-8")
    print(f"\n  Saved: {OUTPUT_MD}")
    print("=" * 60)


if __name__ == "__main__":
    main()

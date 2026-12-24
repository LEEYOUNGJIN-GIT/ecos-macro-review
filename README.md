# ECOS + KOSIS 한국 거시경제 자동 모니터링

한국은행 ECOS API (38개) + 통계청 KOSIS API (12개) = **최대 50개 시리즈**를 매일 자동 수집·분석하고 Claude.ai 프로젝트에 동기화하는 시스템입니다.

> **KOSIS 재배포 대체 (v3.2~v3.5, 2026-07-22)**: GitHub Actions 환경에서 KOSIS(통계청) API가
> 날짜별로 간헐 차단되는 문제가 확인되어(성공/실패가 일자별로 혼재), CPI·근원CPI·광공업생산·
> 경기동행/선행지수·서비스업생산 6종은 ECOS 쪽에도 동일 지표를 병행 수집한다(`discover_ecos_codes.py`로
> 실측 검증). `ecos_signals.py`/`ecos_regime.py`는 KOSIS 값을 우선 사용하고, 그날 KOSIS가
> 비어 있으면 자동으로 이 ECOS 값으로 대체한다 — 상세는 `data/kosis_status_log.csv`(일자별
> 성공/실패 이력)와 `data/kosis_latest.md` 상단의 최근 수집 이력 표 참고.
>
> **신규지표 24종 (v3.4 추가) → 12종 잔존 (v3.6)**: 소비자심리(CCSI)·ESI·뉴스심리지수·
> 기대인플레이션·외환보유액·가계대출·미분양주택·아파트실거래가·연체율 — 전부
> `discover_ecos_codes.py`로 stat_code/item_code 존재를 확인 후 추가했었으나, 그중 12종
> (BSI 4종, 국가별 수출입 4종, 대출행태서베이 3종, 은행전체연체율)은 실제 API 키로
> `ecos_fetch.py`를 돌려보니 [INFO-200](무효 조합) 오류로 확인되어 v3.6에서 코드베이스에서
> 완전히 제거됨 — `discover_ecos_codes.py`의 항목 존재 확인만으로는 실제 데이터 조회
> 가능 여부를 보장하지 못한다는 교훈.
>
> **6종 신호 편입 (v3.5~v3.6)**: EXPECTED_INFLATION(SIG04 신규), DELINQUENCY_HOUSEHOLD
> (SIG07 확장), UNSOLD_HOUSING·APT_PRICE_NATIONAL(SIG11 확장), CCSI·ESI_CYCLE(SIG13 신규)는
> 검증된 의미의 지표만 판정 수식에 편입. 나머지 6종(FX_RESERVES·HOUSEHOLD_LOANS 등 스톡
> 지표, ESI_RAW·NEWS_SENTIMENT 등 고빈도/중복 서브지표)은 **[참조전용]**으로 유지.

---

## 아키텍처

```
[ECOS API]          [KOSIS API]
 38개 시리즈          12개 지표
 ecos_fetch.py       kosis_fetch.py
      │                   │
      └───────┬───────────┘
              ▼
       merge_macro.py
    data/macro_latest.csv
    (최대 50개 통합, source 컬럼)
              │
       ┌──────┴──────┐
       ▼             ▼
 ecos_signals.py  ecos_regime.py
  12개 신호 계산    레짐 분류
   (KOSIS 우선,      (KOSIS 우선,
    ECOS 대체)        ECOS 대체)
       │             │
       ▼             ▼
 ecos_signals.md  ecos_regime.md
       │
       ▼
 sync_claude_project.yml
 → Claude.ai Project 자동 동기화 (md 4개 + macro_latest.csv)
```

---

## 지표 목록 (최대 50개)

### ECOS 38개 (한국은행 원천)

**핵심 지표 + KOSIS 재배포 대체 (26개)**

| series_id | 지표명 | 단위 | 신호/레짐 사용 |
|-----------|--------|------|-------------|
| BOK_BASE_RATE | 한국은행 기준금리 | % | SIG01, SIG02 |
| GOV_BOND_3Y | 국고채 3년 | % | SIG07 파생 |
| GOV_BOND_10Y | 국고채 10년 | % | SIG01 |
| CD_91D | CD 91일 | % | SIG07 파생 |
| CORP_BOND_AA_MINUS | 회사채 AA- | % | 팩트 전용 |
| CORP_BOND_BBB_MINUS | 회사채 BBB- | % | SIG07 파생 |
| CPI_YOY | 소비자물가지수 전년비 (901Y009/0) | % YoY | **[재배포 대체]** KOSIS_CPI_YOY 차단 시 SIG03·레짐인플레 사용 |
| CORE_CPI_YOY | 근원물가(농산물·석유류제외) 전년비 (901Y010/QB) | % YoY | **[재배포 대체]** KOSIS_CORE_CPI_YOY 차단 시 SIG02·SIG03·레짐인플레 사용 |
| PPI_YOY | 생산자물가 전년비 | % YoY | SIG03, 레짐인플레(w=1.5) |
| IMPORT_PRICE_YOY | 수입물가 전년비 | % YoY | 레짐인플레(w=1.0) |
| GDP_GROWTH_QOQ | 실질GDP 전기비 | % | 팩트 전용 |
| GDP_GROWTH_YOY | 실질GDP 전년비 | % | 레짐성장(w=0.5, 분기 데이터라 저가중) |
| CLI_COINCIDENT | 경기동행지수순환변동 (901Y067/I16D) | 지수 | **[재배포 대체]** KOSIS_CLI_COINCIDENT 차단 시 SIG08·레짐성장 사용 |
| CLI_LEADING | 경기선행지수순환변동 (901Y067/I16E) | 지수 | **[재배포 대체]** KOSIS_CLI_LEADING 차단 시 SIG08·레짐성장 사용 |
| INDPRO_YOY | 광공업생산지수 전년비 (401Y015/*AA/C) | % YoY | **[재배포 대체]** KOSIS_INDPRO_YOY 차단 시 SIG09·레짐성장 사용 |
| SERVICE_PROD_YOY | 서비스업생산지수 전년비 (901Y038/I51A) | % YoY | **[재배포 대체]** KOSIS_SERVICE_PROD_YOY 차단 시 SIG06 사용 |
| M2_YOY | M2 광의통화 전년비 | % | 팩트 전용 |
| BASE_MONEY | 본원통화 잔액 | 십억원 | 팩트 전용 |
| BANK_LOANS | 예금은행 총대출금 | 십억원 | 팩트 전용 |
| KB_HOUSE_YOY | KB주택매매가격 전년비 | % YoY | SIG11 |
| KB_JEONSE_YOY | KB주택전세가격 전년비 | % YoY | SIG11 |
| USD_KRW | 원/달러 환율 월평균 | 원 | 팩트 전용 |
| CD_BOK_SPREAD | CD-기준금리 스프레드 (파생) | %p | SIG07 |
| CREDIT_SPREAD | 회사채BBB-국채3Y 스프레드 (파생) | %p | SIG07 |
| KOSPI | KOSPI 지수 | pt | **SIG12 전용 — 레짐 성장 제외** |
| KOSDAQ | KOSDAQ 지수 | pt | 팩트 전용 |

> **KOSPI**: ECOS 802Y001 일별 수집. 레짐 성장 점수에서 제외, SIG12에서만 사용.
>
> **HOUSING_START → KOSIS_HOUSING_START_YOY 교체 완료 (2026-12-23 v3.7)**:
> ECOS `901Y066/I15A`는 실측 응답이 `8.1.3. 설비투자지수 / 원지수`(2020=100)로 주택착공이
> 아니었다. ECOS 통계표 목록(867개)에 주택착공 지표가 없어(착공 관련 표 `901Y103 건축착공현황`은
> 연면적㎡·동수 기준) 해당 시리즈를 ECOS에서 제거하고, 국토교통부 KOSIS `116/DT_MLTM_5386`
> (주택건설 착공실적 월계, 단위 호) 전국 총계의 전년동월비 `KOSIS_HOUSING_START_YOY`로 이관했다.
> SIG11 착공 구성요소는 지수(60~140) 대신 YoY % (`-20%` 위험 ~ `0%` 중립 ~ `+20%` 공급 확대)로
> 스코어링하며, `verify_series_codes.py`의 HOUSING_START 항목은 제거되어 통계코드 대조는 전건 통과한다.
> (워크플로 `Step 1a` 이름은 2026-12-24 `(37개 지표)`로 정정 — 레지스트리 `len(SERIES)=38` 중
> `NEWS_SENTIMENT`(521Y001/A001)는 ECOS 응답 INFO-200 으로 매 실행 제외되어 실제 저장은 37개)

**신규지표 12개 (v3.4 추가, v3.6에서 무효 12종 제거 후 잔존, 6종은 신호 편입)**

| 카테고리 | series_id | stat_code/item_code | 신호 사용 |
|---|---|---|---|
| 07_경제심리 | CCSI | 511Y002/FME | SIG13 |
| 07_경제심리 | ESI_CYCLE | 513Y001/E2000 | SIG13 |
| 07_경제심리 | ESI_RAW | 513Y001/E1000 | 참조전용 |
| 07_경제심리 | NEWS_SENTIMENT | 521Y001/A001 (일별) | 참조전용 |
| 07_경제심리 | EXPECTED_INFLATION | 511Y003/FMB | SIG04 |
| 08_대외건전성 | FX_RESERVES | 732Y001/99 | 참조전용 |
| 09_가계부채·주택리스크 | HOUSEHOLD_LOANS | 151Y002/1111000 | 참조전용 |
| 09_가계부채·주택리스크 | UNSOLD_HOUSING | 901Y074/I410A | SIG11 |
| 09_가계부채·주택리스크 | APT_PRICE_NATIONAL | 901Y089/100 | SIG11 |
| 09_가계부채·주택리스크 | APT_PRICE_SEOUL, APT_PRICE_CAPITAL | 901Y089/200, 300 | 참조전용 |
| 09_가계부채·주택리스크 | DELINQUENCY_HOUSEHOLD | 901Y054/MO3AB | SIG07 |

> 지표별 해석 노트는 `ecos_fetch.py`의 `SERIES_NOTES`에 있음.
>
> **v3.6에서 제거된 12종** (전부 `ecos_fetch.py` 실측 fetch에서 [INFO-200] 확인,
> `discover_ecos_codes.py`의 항목 존재 확인만으로는 부족했음): `BSI_ACTUAL_ALL`,
> `BSI_ACTUAL_MFG`(512Y013), `BSI_FORECAST_ALL`, `BSI_FORECAST_MFG`(512Y014),
> `EXPORT_CN_YOY`, `IMPORT_CN_YOY`, `EXPORT_US_YOY`, `IMPORT_US_YOY`(901Y121),
> `DELINQUENCY_BANK_ALL`(901Y054/AB), `LOAN_SURVEY_1/2/3`(514Y001~003). 같은 표
> (901Y054)의 `DELINQUENCY_HOUSEHOLD`(MO3AB)는 정상 fetch되어 그대로 유지.

### KOSIS 12개 (통계청 원천)

| series_id | 지표명 | 단위 | 신호/레짐 사용 | 발표지연 |
|-----------|--------|------|-------------|---------|
| KOSIS_CPI_YOY | 소비자물가 전년동월비 | % YoY | SIG03, 레짐인플레(w=2.0) | 익월 7일 |
| KOSIS_CORE_CPI_YOY | 근원물가 전년동월비 (농산물·석유류제외) | % YoY | SIG02, SIG03, 레짐인플레(w=2.0) | 익월 7일 |
| KOSIS_UNEMP_RATE | 실업률 | % | SIG05 | 익월 15일 |
| KOSIS_EMP_RATE | 고용률(15세이상) | % | SIG05, 레짐성장(w=1.0) | 익월 15일 |
| KOSIS_LABOR_PART | 경제활동참가율 | % | **팩트 전용** | 익월 15일 |
| KOSIS_EMP_CHANGE | 취업자수 전년동기 증감 | 천명 | SIG05 | 익월 15일 |
| KOSIS_CLI_COINCIDENT | 동행지수 순환변동치 | 지수(100기준) | SIG08, 레짐성장(w=1.5) | 약 2개월 |
| KOSIS_CLI_LEADING | 선행지수 순환변동치 | 지수(100기준) | SIG08, 레짐성장(w=1.5) | 약 2개월 |
| KOSIS_INDPRO_YOY | 광공업생산지수 전년비 | % YoY | SIG09, 레짐성장(w=1.0) | 익월 말 |
| KOSIS_RETAIL_YOY | 소매판매 전년동월비 | % YoY | SIG06, 레짐성장(w=1.0) | 익월 말 |
| KOSIS_SERVICE_PROD_YOY | 서비스업생산지수 전년비 | % YoY | SIG06 | 익월 말 |
| KOSIS_HOUSING_START_YOY | 주택건설 착공 전년동월비(전국 총계, 국토교통부 DT_MLTM_5386) | % YoY | SIG11 | 익월 말 |

> **KOSIS_CORE_CPI_YOY**: 통계청 농산물·석유류제외 지수(DT_1M25007, C1=QB).
> (2026-12-18 2025년 기준 개편으로 CPI 통계표ID 변경: DT_1J22003→DT_1M25003, DT_1J22007→DT_1M25007)
> **제외 지표 (v1.2)**: KOSIS 수출·수입·무역수지 — 관세청 Open API `tblId` 미확인으로 파이프라인에서 제거. SIG10(수출 모멘텀) 미구현.

---

## 신호 대시보드 (12개)

| ID | 신호명 | 입력 지표 | 레인지 |
|----|--------|---------|-------|
| SIG01 | 장단기 금리 스프레드 | GOV_BOND_10Y - BOK_BASE_RATE | %p |
| SIG02 | 실질금리 갭 | BOK_BASE_RATE - KOSIS_CORE_CPI_YOY(대체: CORE_CPI_YOY) | %p |
| SIG03 | 인플레이션 레짐 | KOSIS_CPI_YOY(대체: CPI_YOY), KOSIS_CORE_CPI_YOY(대체: CORE_CPI_YOY), PPI_YOY | % 복합 |
| SIG04 | 기대인플레 디앵커링 (v3.5) | EXPECTED_INFLATION (KOSIS 대체 없음) | % |
| SIG05 | 노동시장 종합 | KOSIS_UNEMP_RATE, KOSIS_EMP_CHANGE, KOSIS_EMP_RATE | % |
| SIG06 | 내수·소비 | KOSIS_RETAIL_YOY, KOSIS_SERVICE_PROD_YOY(대체: SERVICE_PROD_YOY) | % YoY |
| SIG07 | 신용 스트레스 | CREDIT_SPREAD, CD_BOK_SPREAD, DELINQUENCY_HOUSEHOLD (v3.5 확장, v3.6 DELINQUENCY_BANK_ALL 제거) | %p / % |
| SIG08 | 경기 사이클 | KOSIS_CLI_COINCIDENT(대체: CLI_COINCIDENT), KOSIS_CLI_LEADING(대체: CLI_LEADING) | 지수 |
| SIG09 | 산업생산 모멘텀 | KOSIS_INDPRO_YOY(대체: INDPRO_YOY) | % YoY |
| SIG11 | 주택시장 | KB_HOUSE_YOY, KB_JEONSE_YOY, KOSIS_HOUSING_START_YOY, UNSOLD_HOUSING, APT_PRICE_NATIONAL (v3.5 확장, v3.7 착공 교체) | % / 호 |
| SIG12 | KOSPI 레짐 | KOSPI | pt |
| SIG13 | 경제심리 종합 (v3.5, v3.6 BSI 제거) | CCSI, ESI_CYCLE | 지수 |

> **미구현**: SIG10 수출 모멘텀(KOSIS 관세청 API 미연동, ECOS 901Y121 시도분도 v3.6에서
> INFO-200 확인 후 제거 — 대체 원자료 없음).
> SIG04·SIG07·SIG11·SIG13의 신규 임계치는 전부 제안값(확정 전 검토 권장) — 한국 실측
> 위기구간 데이터로 검증되지 않음. 상세 근거는 각 신호 함수 docstring/주석 참고.
> SIG07·SIG13은 v3.6에서 무효 코드(BSI·DELINQUENCY_BANK_ALL) 제거로 구성요소가
> 각각 4→3개, 4→2개로 줄었음 — `_coverage_note()`가 자동으로 반영된 값 개수를 표시.

---

## 레짐 분류 (2×2 매트릭스)

성장 점수(5개 요소) × 인플레이션 점수(5개 요소)로 4가지 레짐 분류:

| 레짐 | 성장 | 인플레 |
|------|------|-------|
| ✨ Goldilocks | 강함(>5) | 낮음(≤5) |
| 🔥 Overheating | 강함(>5) | 높음(>5) |
| ⚠️ Stagflation | 약함(≤5) | 높음(>5) |
| ❄️ Recession Risk | 약함(≤5) | 낮음(≤5) |

**성장 6요소**: GDP_GROWTH_YOY(w=0.5, 분기 데이터라 저가중), KOSIS_EMP_RATE(w=1.0), KOSIS_CLI_COINCIDENT(w=1.5, 대체: CLI_COINCIDENT), KOSIS_CLI_LEADING(w=1.5, 대체: CLI_LEADING), KOSIS_INDPRO_YOY(w=1.0, 대체: INDPRO_YOY), KOSIS_RETAIL_YOY(w=1.0)

**인플레 4요소**: KOSIS_CPI_YOY(w=2.0, 대체: CPI_YOY), KOSIS_CORE_CPI_YOY(w=2.0, 대체: CORE_CPI_YOY), PPI_YOY(w=1.5), IMPORT_PRICE_YOY(w=1.0, 정상범위 ±10%·극단감지 ±30%)

> CLI 동행·선행은 구조적 2개월 지연이 정상이라 신선도 할인(2개월+ 지연 시 가중치 ×0.7) 예외 적용.
> 커버리지(축별 값 존재 비중)가 50% 미만이면 레짐 확정을 보류하고 "⚪ 분류 불가"로 표시.

---

## 파일 구조

```
ecos-macro-review/
├── ecos_fetch.py                  ECOS 38개 시리즈 수집 (6종은 KOSIS 재배포 대체, 12종 신규 — 6종은 신호 편입, 6종 참조전용)
├── kosis_fetch.py                 KOSIS 12개 지표 수집 + 일자별 수집 이력 로그
├── discover_ecos_codes.py         ECOS stat_code/item_code 실측 조회 헬퍼 (신규 시리즈 추가 전 검증용)
├── scripts/
│   ├── merge_macro.py             ECOS+KOSIS 병합 → macro_latest.csv
│   ├── validate_macro.py          병합 결과 품질 검증 (CI에서 실행)
│   ├── ecos_signals.py            12개 신호 계산 (KOSIS 우선, ECOS 대체)
│   └── ecos_regime.py             레짐 분류 + 커버리지 신뢰도 표시 (KOSIS 우선, ECOS 대체)
├── data/
│   ├── ecos_latest.csv / .md      ECOS 38개 원천 (07_경제심리·08_대외건전성·09_가계부채·주택리스크 포함)
│   ├── kosis_latest.csv / .md     KOSIS 12개 원천 + 최근 수집 이력 표
│   ├── kosis_status_log.csv       KOSIS 일자별 성공/실패 이력 (최근 30건)
│   ├── macro_latest.csv           통합 최대 50개 + source 컬럼
│   ├── ecos_signals.md            신호 대시보드
│   └── ecos_regime.md             레짐 분류 보고서 (커버리지 컬럼 포함)
├── .github/workflows/
│   ├── ecos_daily.yml             일일 데이터 수집 → 분석
│   ├── discover_ecos.yml          ECOS 코드 조회 수동 실행용 (데이터 파이프라인과 무관)
│   └── sync_claude_project.yml    Claude.ai 동기화
```

---

## 자동화 워크플로

매일 KST 06:10 실행 (`ecos_daily.yml`):

```
Step 1a: ecos_fetch.py     (ECOS_API_KEY)   → data/ecos_latest.csv/.md
Step 1b: kosis_fetch.py    (KOSIS_API_KEY)  → data/kosis_latest.csv/.md
Step 1c: merge_macro.py                     → data/macro_latest.csv
Step 2:  ecos_signals.py                    → data/ecos_signals.md
Step 3:  ecos_regime.py                     → data/ecos_regime.md
Step 4:  git commit & push data/
```

이후 `sync_claude_project.yml`이 완료 이벤트를 받아 5개 파일을 Claude.ai 프로젝트에 동기화합니다.

> **KOSIS 덮어쓰기 방지 가드 (2026-12-24)**: 2026-12-24 10:23 실행에서 kosis.kr 타임아웃으로
> 12/12 전량 실패한 뒤 `kosis_latest.csv` 가 헤더 1줄로 덮어써져 12행이 사라지고
> `macro_latest.csv` 의 KOSIS 12행까지 삭제됐다(run 51481900368). 이제
> - `kosis_fetch.py`: 원본 성공 0건이면 기존 `kosis_latest.csv`·`kosis_latest.md` 를 보존한 채 exit 1,
>   부분 실패면 실패한 시리즈 행만 직전 값(직전 행이 없으면 결측 행)으로 보존 + `::warning::`.
> - 보존 전 원본 집계를 `data/kosis_collection_result.json` 에 기록하고,
>   `scripts/check_kosis_status.py`(Step 1b-check)와 `validate_macro.py` 가 그 기준으로
>   0/0·0/N 전량 실패를 오류로 처리한다.
> - `merge_macro.py`: KOSIS 입력이 0행이거나 시리즈가 빠지면 기존 `macro_latest.csv` 의 KOSIS 행을 보존.
> - 워크플로는 Step 1b·1b-check·1c-check·1d 실패를 Step 5에서 `failure` 로 확정한다(data/ 푸시는 유지).

---

## 설정

### GitHub Secrets

| Secret | 설명 |
|--------|------|
| `ECOS_API_KEY` | 한국은행 ECOS Open API 키 |
| `KOSIS_API_KEY` | KOSIS Open API 키 (대시보드 값 **그대로**, `=` 포함, base64 디코딩 금지) |
| `CLAUDE_SESSION_KEY`, `CLAUDE_ORG_ID`, `CLAUDE_PROJECT_ID` | Claude 프로젝트 동기화 |

### KOSIS 검증

```bash
export KOSIS_API_KEY='your_key_from_kosis_dashboard'
python kosis_fetch.py --validate
```

### 로컬 실행

```bash
pip install -r requirements.txt
python ecos_fetch.py
python kosis_fetch.py
python scripts/merge_macro.py
python scripts/ecos_signals.py
python scripts/ecos_regime.py
```

---

> **면책**: 본 프로젝트는 자동 생성 정보 제공 목적이며, 투자 권고가 아닙니다.  
> 출처: 한국은행 ECOS API + 통계청 KOSIS API

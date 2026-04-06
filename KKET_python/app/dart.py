import os
import io
import re
import time
import unicodedata
import zipfile
import requests
import xml.etree.ElementTree as ET
from typing import Optional, Any, Iterable
from datetime import datetime
from dotenv import load_dotenv
from app.db import get_connection

load_dotenv()
DART_KEY = os.getenv("DART_API_KEY")

def _dart_get_json_with_retry(
    url: str,
    params: dict,
    *,
    timeout: int = 30,
    max_retries: int = 4,
    backoff_seconds: float = 0.8,
) -> dict:
    """
    DART GET 공통 호출.
    일시 네트워크 단절(RemoteDisconnected/ConnectionError/Timeout)에는
    짧게 백오프하며 재시도한다.
    """
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries):
        try:
            res = requests.get(url, params=params, timeout=timeout)
            res.raise_for_status()
            return res.json()
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            last_exc = e
            if attempt >= max_retries - 1:
                break
            time.sleep(backoff_seconds * (2 ** attempt))
    if last_exc:
        raise last_exc
    raise RuntimeError("DART 호출 실패: 알 수 없는 오류")

def download_and_parse_corpcode() -> dict:
    """corpCode.xml 다운로드 후 (stock_code -> corp_code) dict 반환"""
    if not DART_KEY:
        raise RuntimeError(".env에 DART_API_KEY가 없습니다.")

    url = "https://opendart.fss.or.kr/api/corpCode.xml"
    res = requests.get(url, params={"crtfc_key": DART_KEY}, timeout=60)
    res.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(res.content)) as z:
        # 보통 CORPCODE.xml
        name = z.namelist()[0]
        xml_bytes = z.read(name)

    root = ET.fromstring(xml_bytes)

    mapping = {}
    for item in root.findall("list"):
        corp_code = item.findtext("corp_code", "").strip()
        stock_code = item.findtext("stock_code", "").strip()
        if stock_code:  # ✅ stock_code 있으면 상장사
            mapping[stock_code] = corp_code

    return mapping

def update_tb_stock_corp_code(mapping: dict):
    """TB_STOCK에 있는 종목만 corp_code 채우기"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # TB_STOCK에 있는 종목코드들 가져오기
            cur.execute("SELECT stock_code FROM TB_STOCK")
            stock_codes = [row[0] for row in cur.fetchall()]

            params = []
            for sc in stock_codes:
                corp_code = mapping.get(sc)
                if corp_code:
                    params.append((corp_code, sc))

            if not params:
                print("⚠️ 업데이트할 데이터가 없습니다. TB_STOCK 또는 mapping 확인 필요")
                return

            cur.executemany(
                "UPDATE TB_STOCK SET corp_code=%s WHERE stock_code=%s",
                params
            )
        conn.commit()
        print(f"✅ TB_STOCK corp_code 업데이트 완료: {len(params)}개")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def fetch_fnltt_singl_acnt(corp_code: str, bsns_year: str, reprt_code: str) -> dict:
    """
    DART 단일회사 주요계정 조회 (fnlttSinglAcnt.json)
    반환: 응답 JSON(dict)
    """
    if not DART_KEY:
        raise RuntimeError(".env에 DART_API_KEY가 없습니다.")

    url = "https://opendart.fss.or.kr/api/fnlttSinglAcnt.json"
    params = {
        "crtfc_key": DART_KEY,
        "corp_code": corp_code,
        "bsns_year": bsns_year,
        "reprt_code": reprt_code,
    }
    return _dart_get_json_with_retry(url, params, timeout=30)


def fetch_fnltt_singl_acnt_all(
    corp_code: str,
    bsns_year: str,
    reprt_code: str,
    *,
    fs_div: str = "CFS",
) -> dict:
    """
    단일회사 전체 재무제표 계정 (fnlttSinglAcntAll.json).
    Open DART 필수: corp_code, bsns_year, reprt_code, fs_div (CFS|OFS)
    """
    if not DART_KEY:
        raise RuntimeError(".env에 DART_API_KEY가 없습니다.")
    fd = str(fs_div or "CFS").strip().upper()
    if fd not in ("CFS", "OFS"):
        fd = "CFS"
    url = "https://opendart.fss.or.kr/api/fnlttSinglAcntAll.json"
    params = {
        "crtfc_key": DART_KEY,
        "corp_code": corp_code,
        "bsns_year": bsns_year,
        "reprt_code": reprt_code,
        "fs_div": fd,
    }
    return _dart_get_json_with_retry(url, params, timeout=60)


REPORT_FALLBACK_ORDER: list[str] = ["11011", "11012", "11014", "11013"]


def _iter_year_report_fallback(
    bsns_year: str,
    max_year_back: int = 3,
    report_order: Optional[list[str]] = None,
) -> Iterable[tuple[str, str]]:
    """
    (year, reprt_code) 폴백 순서를 생성
    - 같은 연도: 11011 → 11012 → 11014 → 11013
    - 이전 연도: 위와 동일
    - max_year_back 만큼 거슬러 올라감 (예: 3이면 올해/작년/재작년)
    """
    order = report_order or REPORT_FALLBACK_ORDER
    try:
        base = int(bsns_year)
    except Exception:
        return []

    for dy in range(max_year_back):
        y = str(base - dy)
        for rc in order:
            yield (y, rc)


def _fetch_stock_totqy_sttus_once(corp_code: str, bsns_year: str, reprt_code: str) -> Optional[dict]:
    """stockTotqySttus.json 단건 호출 (성공 시 JSON dict, 실패 시 None)"""
    if not DART_KEY:
        raise RuntimeError(".env에 DART_API_KEY가 없습니다.")

    url = "https://opendart.fss.or.kr/api/stockTotqySttus.json"
    params = {
        "crtfc_key": DART_KEY,
        "corp_code": corp_code,
        "bsns_year": bsns_year,
        "reprt_code": reprt_code,
    }
    try:
        return _dart_get_json_with_retry(url, params, timeout=30)
    except Exception as e:
        print(f"⚠️ stockTotqySttus 호출 실패: {corp_code} {bsns_year} {reprt_code} -> {e}")
        return None


def _select_istc_totqy(rows: list[dict]) -> tuple[Optional[int], Optional[dict]]:
    """
    stockTotqySttus list 전체를 순회하면서 istc_totqy가 있는 row를 선택.
    우선순위:
    1) se == "합계"
    2) se == "보통주"
    3) 그 외 istc_totqy가 숫자인 첫 row
    """
    if not rows:
        return (None, None)

    def pick(predicate) -> Optional[tuple[int, dict]]:
        for r in rows:
            val = _to_int_amount(r.get("istc_totqy"))
            if val is None:
                continue
            if predicate(r):
                return (val, r)
        return None

    picked = pick(lambda r: str(r.get("se", "")).strip() == "합계")
    if picked:
        return picked
    picked = pick(lambda r: str(r.get("se", "")).strip() == "보통주")
    if picked:
        return picked

    for r in rows:
        val = _to_int_amount(r.get("istc_totqy"))
        if val is not None:
            return (val, r)

    return (None, None)


def fetch_stock_totqy_status(
    corp_code: str,
    bsns_year: str,
    reprt_code: str,
    *,
    max_year_back: int = 3,
    debug: bool = True,
    return_meta: bool = False,
) -> Any:
    """
    주식의 총수 현황(stockTotqySttus) 조회 (fallback 포함).
    - 특정 (bsns_year, reprt_code)에서 값이 없으면:
      같은 연도: 11011 → 11012 → 11014 → 11013
      이전 연도: 위 순서 반복 (max_year_back 만큼)
    - 응답 list 전체를 순회하며 istc_totqy가 있는 row를 선택(합계 우선)

    return_meta=False: Optional[int]
    return_meta=True : tuple(Optional[int], meta_dict)
    """
    last_err: Optional[tuple[str, str, str, str]] = None  # year, reprt, status, message

    for y, rc in _iter_year_report_fallback(bsns_year, max_year_back=max_year_back):
        data = _fetch_stock_totqy_sttus_once(corp_code, y, rc)
        if not data:
            continue

        status = data.get("status")
        message = data.get("message")
        if status != "000":
            last_err = (y, rc, str(status), str(message))
            continue

        rows = data.get("list") or []
        val, picked_row = _select_istc_totqy(rows)
        if val is None:
            last_err = (y, rc, str(status), "list empty or istc_totqy missing")
            continue

        meta = {
            "used_year": y,
            "used_reprt_code": rc,
            "picked_se": (picked_row or {}).get("se"),
            "rcept_no": (picked_row or {}).get("rcept_no"),
            "stlm_dt": (picked_row or {}).get("stlm_dt"),
        }
        if debug:
            print(
                f"✅ istc_totqy 확보: corp_code={corp_code} istc_totqy={val} "
                f"(year={y}, reprt_code={rc}, se={meta['picked_se']})"
            )
        return (val, meta) if return_meta else val

    if debug:
        if last_err:
            y, rc, st, msg = last_err
            print(
                f"❌ istc_totqy 확보 실패: corp_code={corp_code} base_year={bsns_year} "
                f"(last tried year={y}, reprt_code={rc}, status={st}, message={msg})"
            )
        else:
            print(f"❌ istc_totqy 확보 실패: corp_code={corp_code} base_year={bsns_year} (no tries)")

    return (None, {"error": last_err}) if return_meta else None


def _summary_is_empty(summary: dict) -> bool:
    """
    요약 필드가 거의 없을 때 True
    (모든 핵심 항목이 None인 경우)
    """
    if not summary:
        return True
    keys = [
        "total_assets",
        "total_liabilities",
        "total_equity",
        "revenue",
        "operating_income",
        # 순이익은 둘 다 없으면 "없음"으로 판단
        "net_income_parent",
        "net_income_total",
    ]
    return all(summary.get(k) is None for k in keys)


def _summary_missing_keys(summary: dict) -> list[str]:
    """핵심 요약 키 중 비어 있는 항목 목록 반환."""
    keys = [
        "total_assets",
        "total_liabilities",
        "total_equity",
        "revenue",
        "operating_income",
        "net_income_parent",
        "net_income_total",
    ]
    if not summary:
        return keys
    return [k for k in keys if summary.get(k) is None]


def _merge_fs_summaries(
    resp: dict,
    corp_code: str,
    bsns_year: str,
    reprt_code: str,
    preferred_fs_div: str,
    *,
    debug: bool,
) -> dict:
    """주요/전체 API 응답 JSON에서 CFS·OFS 병합 요약 생성."""
    first = preferred_fs_div
    second = "OFS" if preferred_fs_div == "CFS" else "CFS"

    summary_first = extract_summary_from_dart_response(resp, fs_div=first)
    if _summary_is_empty(summary_first):
        summary_second = extract_summary_from_dart_response(resp, fs_div=second)
        if not _summary_is_empty(summary_second):
            if debug:
                print(
                    f"ℹ️ fs_div fallback: corp_code={corp_code} {bsns_year} {reprt_code} "
                    f"{first} is empty -> {second}"
                )
            return summary_second
        return {}

    summary_second = extract_summary_from_dart_response(resp, fs_div=second)

    # CFS/OFS 중 한쪽에서만 일부 항목이 잡힐 수 있으니, 필수 요약 항목을 우선 채움.
    # 순이익은 parent/total 둘 다(최소 parent는 PER/ROE 핵심)가 목적이므로 둘 다 포함.
    required_keys = [
        "total_assets",
        "total_liabilities",
        "total_equity",
        "revenue",
        "operating_income",
        "net_income_parent",
        "net_income_total",
    ]
    filled_keys: list[str] = []
    for k in required_keys:
        if summary_first.get(k) is None and summary_second.get(k) is not None:
            summary_first[k] = summary_second.get(k)
            filled_keys.append(k)

    if debug and filled_keys:
        print(
            f"ℹ️ fs_div partial fill: corp_code={corp_code} {bsns_year} {reprt_code} "
            f"{first} -> {second} filled={filled_keys}"
        )

    return summary_first


def fetch_summary_with_fs_fallback(
    corp_code: str,
    bsns_year: str,
    reprt_code: str,
    *,
    preferred_fs_div: str = "CFS",
    debug: bool = True,
) -> dict:
    """
    주요계정(fnlttSinglAcnt) 조회 후 CFS/OFS 병합.
    주요계정에서 아무 것도 못 찾으면 전체계정(fnlttSinglAcntAll)으로 한 번 더 시도.
    """
    resp = fetch_fnltt_singl_acnt(corp_code, bsns_year, reprt_code)
    if not resp or resp.get("status") != "000":
        # 013 조회된 데이타가 없습니다 — 해당 사업연도/보고서 미공시 등 (로그 스팸 방지)
        if debug and resp and resp.get("status") not in ("013",):
            print(
                f"⚠️ fnlttSinglAcnt 응답 비정상: corp_code={corp_code} {bsns_year} {reprt_code} "
                f"status={resp.get('status')} message={resp.get('message')}"
            )
        return {}

    summary = _merge_fs_summaries(
        resp, corp_code, bsns_year, reprt_code, preferred_fs_div, debug=debug
    )
    missing_keys = _summary_missing_keys(summary)
    if not missing_keys:
        return summary

    # 주요계정에 일부/전체 매칭 실패 시 전체계정 API (fs_div 필수 → CFS·OFS 각각 시도)
    n_all_max = 0
    for fd in ("CFS", "OFS"):
        try:
            resp_all = fetch_fnltt_singl_acnt_all(
                corp_code, bsns_year, reprt_code, fs_div=fd
            )
        except Exception as e:
            if debug:
                print(
                    f"⚠️ fnlttSinglAcntAll 호출 실패: {corp_code} {bsns_year} {reprt_code} "
                    f"fs_div={fd} -> {e}"
                )
            continue

        if resp_all and resp_all.get("status") == "000":
            n_all_max = max(n_all_max, len(resp_all.get("list") or []))
            summary_all = _merge_fs_summaries(
                resp_all, corp_code, bsns_year, reprt_code, preferred_fs_div, debug=debug
            )
            if _summary_is_empty(summary_all):
                continue

            filled_from_all: list[str] = []
            for k in list(missing_keys):
                if summary.get(k) is None and summary_all.get(k) is not None:
                    summary[k] = summary_all.get(k)
                    filled_from_all.append(k)

            # "전체계정 API"로 net_income_parent가 실제로 채워졌으면
            # 기존에 남아있던 not found 사유를 성공 사유로 덮어씀.
            if "net_income_parent" in filled_from_all:
                summary["net_income_parent_reason"] = "filled by all-account fallback"
            missing_keys = _summary_missing_keys(summary)

            if debug and filled_from_all:
                print(
                    f"ℹ️ 전체계정 API로 누락 보강: corp_code={corp_code} {bsns_year} {reprt_code} "
                    f"(요청 fs_div={fd}, filled={filled_from_all})"
                )

            if not missing_keys:
                if debug:
                    print(
                        f"ℹ️ 전체계정 API 보강 완료: corp_code={corp_code} {bsns_year} {reprt_code}"
                    )
                return summary
        elif resp_all and debug and resp_all.get("status") not in ("013",):
            print(
                f"⚠️ fnlttSinglAcntAll 비정상: corp_code={corp_code} {bsns_year} {reprt_code} "
                f"fs_div={fd} status={resp_all.get('status')} message={resp_all.get('message')}"
            )

    if summary and not _summary_is_empty(summary):
        if debug and missing_keys:
            print(
                f"⚠️ 일부 항목 누락 상태로 반환: corp_code={corp_code} {bsns_year} {reprt_code} "
                f"(missing={missing_keys}, net_income_parent_reason={summary.get('net_income_parent_reason')})"
            )
        return summary

    if debug:
        n_major = len(resp.get("list") or [])
        print(
            f"⚠️ 계정 추출 실패: corp_code={corp_code} {bsns_year} {reprt_code} "
            f"(주요계정 list={n_major}행, 전체계정 최대 list={n_all_max}행)"
        )
    return {}


def _to_int_amount(val: str):
    if val is None:
        return None
    s = str(val).replace(",", "").strip()
    if s == "":
        return None
    try:
        return int(s)
    except Exception:
        return None


def normalize_account_name(name: str) -> str:
    """
    계정명 정규화:
    - NFKC 표준화
    - 공백 제거
    - 괄호/기호/특수문자 제거 (한글/영문/숫자만 남김)
    예) '지배기업 소유주지분' -> '지배기업소유주지분'
    예) '당기순이익(손실)의 귀속' -> '당기순이익손실의귀속'
    """
    t = unicodedata.normalize("NFKC", str(name or ""))
    t = re.sub(r"\s+", "", t)
    # 한글/영문/숫자 외 제거
    t = re.sub(r"[^0-9A-Za-z가-힣]", "", t)
    return t


def _norm_account_nm(s: str) -> str:
    """기존 호환: 계정명 비교는 normalize_account_name 사용."""
    return normalize_account_name(s)


def _norm_revenue_account_nm(s: str) -> str:
    """
    매출(revenue) 매칭 전용 정규화.
    - 기본 정규화 후 계정명 접두 번호/로마숫자만 제거
      예) 1.매출액, 2)영업수익, Ⅰ.보험영업수익
    """
    t = _norm_account_nm(s)
    # 정규화 후엔 접두 번호/구분자들이 제거된 상태일 수 있으므로, 남아있으면 숫자만 추가로 제거
    t = re.sub(r"^[0-9]+", "", t)
    return t.strip()


def _amount_from_row(row: dict) -> Optional[int]:
    """당기금액 우선, 비면 당기누적(thstrm_add_amount)."""
    for key in ("thstrm_amount", "thstrm_add_amount"):
        v = _to_int_amount(row.get(key))
        if v is not None:
            return v
    return None


def extract_summary_from_dart_response(resp: dict, fs_div: str = "CFS") -> dict:
    """
    DART 응답에서 주요 계정만 추출
    fs_div: 'CFS'(연결), 'OFS'(별도)
    """
    if not resp or resp.get("status") != "000":
        return {}

    rows = resp.get("list") or []
    # 계정명 후보(부분 포함 매칭)
    # - 길이가 긴 키워드를 먼저 매칭(과매칭 방지)
    # - 너무 넓은 단어(자산/부채/자본/수익)는 "동일어"로만 매칭
    #   (예: '유동자산'이 '자산'에 걸려 총계가 잘못 들어가는 것 방지)
    match_specs: dict[str, list[tuple[str, str]]] = {
        "total_assets": [
            ("contains", "자산총계"),
            ("contains", "자산의총계"),
            ("equals", "자산"),
        ],
        "total_liabilities": [
            ("contains", "부채총계"),
            ("contains", "부채의총계"),
            ("equals", "부채"),
        ],
        "total_equity": [
            ("contains", "자본총계"),
            ("contains", "자본의총계"),
            ("equals", "자본"),
        ],
        # 매출(revenue)은 산업별 로직으로 별도 추출 (아래 pick_revenue)
        "operating_income": [
            ("contains", "영업이익"),
            ("contains", "영업이익(손실)"),
            ("contains", "영업손익"),
        ],
        # 전체 순이익(= 참고/표시용)
        "net_income_total": [
            ("contains", "당기순이익(손실)"),
            ("contains", "당기순손익"),
            ("contains", "당기순이익"),
            ("contains", "반기순손익"),
            ("contains", "반기순이익"),
            ("contains", "분기순손익"),
            ("contains", "분기순이익"),
        ],
    }

    exclude_terms = [
        # 세전/법인세차감전 등은 제외 (요청 조건)
        "법인세차감전순이익",
        "법인세비용차감전순이익",
        "세전순이익",
        # 포괄이익/총포괄이익은 제외
        "포괄이익",
        "총포괄이익",
        # 주당이익은 제외
        "주당이익",
    ]

    revenue_exclude_terms = [
        # [4] 매출로 절대 사용 금지
        "이자수익",
        "이자비용",
        "금융수익",
        "투자수익",
        "기타수익",
        "배당금수익",
        "보험금융수익",
        # 보험사 금지
        "보험손익",
    ]

    def is_income_statement_row(row: dict) -> bool:
        sj_div = str(row.get("sj_div") or "").strip().upper()
        sj_nm = normalize_account_name(row.get("sj_nm"))
        return (
            sj_div in ("IS", "CIS")
            or ("손익계산서" in sj_nm)
            or ("포괄손익계산서" in sj_nm)
            or ("손익" in sj_nm)
            or ("포괄손익" in sj_nm)
        )

    def pick_revenue(rows_in: list[dict]) -> tuple[Optional[int], Optional[str]]:
        """
        [2~6] 산업별 매출 추출.
        - 손익/포괄손익 문맥(row)만 대상으로 함
        - revenue_exclude_terms가 포함되면 어떤 fallback에서도 매출로 채택 금지
        """
        def _is_excluded_revenue(nm_norm: str) -> bool:
            return any(t in nm_norm for t in revenue_exclude_terms)

        # fs_div 필터 + 손익 문맥 필터 + 정규화
        candidates: list[tuple[int, dict, str]] = []
        for r in rows_in:
            row_fs = str(r.get("fs_div") or "").strip().upper()
            if row_fs and row_fs != want_fs:
                continue
            if not is_income_statement_row(r):
                continue
            n = normalize_account_name(r.get("account_nm"))
            if not n:
                continue
            if _is_excluded_revenue(n):
                continue
            try:
                o = int(r.get("ord"))
            except Exception:
                o = 0
            candidates.append((o, r, n))

        # [5] 산업 구분
        has_insurance = any("보험영업수익" in n for _, _, n in candidates)
        has_finance = any(
            any(k in n for k in ("영업수익", "순영업수익", "총영업수익", "순수수료손익", "순이자손익"))
            for _, _, n in candidates
        )
        industry = "insurance" if has_insurance else ("finance" if has_finance else "general")

        def _pick_first_by_keywords(keywords: list[str]) -> tuple[Optional[int], Optional[str]]:
            # ord 오름차순(앞선 값 우선)
            for _, r, n in sorted(candidates, key=lambda x: x[0]):
                if any(k in n for k in keywords):
                    k = next(k for k in keywords if k in n)
                    return _amount_from_row(r), k
            return None, None

        if industry == "insurance":
            # [3-2] 보험사: 보험영업수익
            v, picked = _pick_first_by_keywords(["보험영업수익"])
            return v, (f"insurance:{picked}" if picked else "insurance:not found")

        if industry == "finance":
            # 금융/증권 우선순위:
            # 1) 영업수익 (있으면 무조건 이 값)
            # 2) 순영업수익
            # 3) 총영업수익
            # 4) 순수수료손익
            # 5) 순이자손익
            v, picked = _pick_first_by_keywords(["영업수익"])
            if v is not None:
                return v, f"finance:{picked}"
            v, picked = _pick_first_by_keywords(["순영업수익"])
            if v is not None:
                return v, f"finance:{picked}"
            v, picked = _pick_first_by_keywords(["총영업수익"])
            if v is not None:
                return v, f"finance:{picked}"
            v, picked = _pick_first_by_keywords(["순수수료손익"])
            if v is not None:
                return v, f"finance:{picked}"
            v, picked = _pick_first_by_keywords(["순이자손익"])
            return v, (f"finance:{picked}" if picked else "finance:not found")

        # [3-1] 일반 기업: 매출액 / 수익(매출액)
        v, picked = _pick_first_by_keywords(["매출액"])
        if v is not None:
            return v, f"general:{picked}"
        v, picked = _pick_first_by_keywords(["수익매출액", "수익(매출액)", "영업수익(매출액)"])
        if v is not None:
            return v, f"general:{picked}"
        # 마지막 fallback: 영업수익(단, exclude 필터 통과한 경우만; 위에서 이미 통과)
        v, picked = _pick_first_by_keywords(["영업수익"])
        return v, (f"general:{picked}" if picked else "general:not found")

    def _match(target_key: str, account_nm_norm: str) -> bool:
        # '제외어'가 포함되어 있으면 어떤 키라도 매칭 금지
        for t in exclude_terms:
            if t in account_nm_norm:
                return False

        # net_income_parent는 account_nm 표기 변형이 많아서(예: "지배기업 소유주 지분 ...",
        # "지배기업의 소유주에게 귀속되는 ...") 아래처럼 정규화 기준의 조합 규칙으로 보정한다.
        # 단, exclude_terms에 걸리면 여기서도 매칭되지 않는다.
        # net_income_parent는 전용 pick_net_income_parent()로만 추출 (여기선 매칭하지 않음)

        # net_income_non_controlling(비지배지분) 보정:
        # parent 라벨이 안 들어오는 케이스에서 parent를 복원하려면
        # 비지배지분 순이익 라인이 잡혀야 한다.
        if target_key == "net_income_non_controlling":
            if (
                "비지배" in account_nm_norm
                and "순이익" in account_nm_norm
                and ("지분" in account_nm_norm or "주주" in account_nm_norm)
            ):
                return True

        # net_income_total은 "지배기업 소유주 귀속" 표현을 포함한 계정은 제외
        # (net_income_parent가 커버하는 영역이므로 중복/혼입 방지)
        if target_key == "net_income_total":
            total_exclude_terms = [
                "지배기업의소유주에게귀속되는",
                "지배기업소유주지분순이익",
                "지배기업소유주에게귀속되는",
            ]
            for t in total_exclude_terms:
                if t in account_nm_norm:
                    return False

        for mode, kw in match_specs[target_key]:
            if mode == "equals":
                if account_nm_norm == kw:
                    return True
            else:
                if kw in account_nm_norm:
                    return True
        return False

    # -----------------------------
    # net_income_parent / net_income_total 추출 분리
    # -----------------------------
    summary = {k: None for k in match_specs.keys()}
    summary["net_income_parent"] = None
    summary["net_income_parent_reason"] = None

    want_fs = str(fs_div or "").strip().upper()

    normalize_fn = _norm_account_nm  # 함수는 normalize_account_name로 이미 정의됨

    def pick_net_income_parent(rows_in: list[dict]) -> tuple[Optional[int], Optional[str]]:
        """
        [1] net_income_parent(지배기업 순이익) 추출:
        - 지정 라벨이 있으면 사용
        - 반드시 "순이익" 또는 "손익" 문맥 포함
        - "비지배" 포함 시 제외
        - "포괄손익/총포괄손익" 문맥은 제외
        - 단순 "지배기업 소유주지분"(순이익 문맥 없는 경우)은 제외
        - 해당 구조 없으면 None
        """
        def _is_excluded_parent(nm_norm: str) -> bool:
            if "비지배" in nm_norm:
                return True
            if "포괄손익" in nm_norm or "총포괄손익" in nm_norm:
                return True
            return any(t in nm_norm for t in exclude_terms)

        target_labels = [
            # "지배기업의 소유주에게 귀속되는 당기순이익(손실)" 등
            "지배기업의소유주에게귀속되는당기순이익손실",
            "지배기업의소유주에게귀속되는당기순이익",
            # 조사("의") 없이 들어오는 케이스 보강
            "지배기업소유주에게귀속되는당기순이익손실",
            "지배기업소유주에게귀속되는당기순이익",
            # 요청 라벨
            "지배주주순이익",
            "지배주주지분순이익",
        ]

        # ord 오름차순(앞선 것 우선)
        def ord_key(row: dict) -> int:
            try:
                return int(row.get("ord"))
            except Exception:
                return 0

        rows_sorted = sorted(rows_in, key=ord_key)
        for r in rows_sorted:
            row_fs = str(r.get("fs_div") or "").strip().upper()
            if row_fs and row_fs != want_fs:
                continue
            if not is_income_statement_row(r):
                continue
            n = normalize_account_name(r.get("account_nm"))
            if not n:
                continue

            # 순이익/손익 문맥 필수
            if not ("순이익" in n or "손익" in n):
                continue
            if _is_excluded_parent(n):
                continue

            # 단순 "지배기업소유주지분"은 순이익 문맥이 없으면 위에서 걸러지지만,
            # 혹시 다른 문자열로 섞여 들어오는 케이스 방어
            if n == "지배기업소유주지분":
                continue

            if any(lbl in n for lbl in target_labels):
                amt = _amount_from_row(r)
                if amt is not None:
                    return amt, f"label:{next(lbl for lbl in target_labels if lbl in n)}"

        return None, "not found"

    # 1) 기타 키 추출(자산/부채/자본/영업이익) - revenue/net_income_total은 별도
    other_keys = [k for k in match_specs.keys() if k not in ("net_income_total", "revenue")]
    for row in rows:
        row_fs = str(row.get("fs_div") or "").strip().upper()
        if row_fs and row_fs != want_fs:
            continue
        account_nm_norm = normalize_fn(row.get("account_nm"))
        if not account_nm_norm:
            continue

        for key in other_keys:
            if summary.get(key) is not None:
                continue
            matched_name = _norm_revenue_account_nm(account_nm_norm) if key == "revenue" else account_nm_norm
            if _match(key, matched_name):
                summary[key] = _amount_from_row(row)

    # 1.5) revenue: 산업별 로직으로 별도 추출
    revenue_val, revenue_reason = pick_revenue(rows)
    summary["revenue"] = revenue_val
    summary["revenue_reason"] = revenue_reason

    # 2) net_income_total: 별도 패스(요청사항 유지)
    for row in rows:
        if summary.get("net_income_total") is not None:
            break
        row_fs = str(row.get("fs_div") or "").strip().upper()
        if row_fs and row_fs != want_fs:
            continue
        account_nm_norm = normalize_account_name(row.get("account_nm"))
        if not account_nm_norm:
            continue
        if _match("net_income_total", account_nm_norm):
            summary["net_income_total"] = _amount_from_row(row)
            break

    # 3) net_income_parent: 전용 추출 함수(키워드 → 귀속 블록 → None)
    parent_amt, parent_reason = pick_net_income_parent(rows)
    summary["net_income_parent"] = parent_amt
    summary["net_income_parent_reason"] = parent_reason

    # 로그 보강 (환경변수로 제어)
    try:
        if str(os.getenv("DART_EXTRACT_DEBUG", "0")).strip() in ("1", "true", "TRUE", "True"):
            print(
                f"🧾 DART extract(fs={want_fs}) revenue={summary.get('revenue')} "
                f"revenue_reason={summary.get('revenue_reason')} "
                f"net_income_total={summary.get('net_income_total')} "
                f"net_income_parent={summary.get('net_income_parent')} "
                f"net_income_parent_reason={summary.get('net_income_parent_reason')}"
            )
    except Exception:
        pass

    summary["fs_div"] = want_fs if want_fs else fs_div
    return summary

def upsert_tb_dart_summary(
    corp_code: str,
    stock_code: str,
    bsns_year: str,
    reprt_code: str,
    fs_div: str,
    summary: dict,
):
    """
    TB_DART_SUMMARY upsert
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                INSERT INTO TB_DART_SUMMARY
                (corp_code, bsns_year, reprt_code, fs_div, stock_code,
                 total_assets, total_liabilities, total_equity,
                 revenue, operating_income,
                 net_income_parent, net_income_total,
                 istc_totqy)
                VALUES (%s, %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s,
                        %s, %s,
                        %s)
                ON DUPLICATE KEY UPDATE
                    stock_code = VALUES(stock_code),
                    total_assets = VALUES(total_assets),
                    total_liabilities = VALUES(total_liabilities),
                    total_equity = VALUES(total_equity),
                    revenue = VALUES(revenue),
                    operating_income = VALUES(operating_income),
                    net_income_parent = VALUES(net_income_parent),
                    net_income_total = VALUES(net_income_total),
                    istc_totqy = COALESCE(VALUES(istc_totqy), istc_totqy)
            """
            cur.execute(
                sql,
                (
                    corp_code,
                    bsns_year,
                    reprt_code,
                    fs_div,
                    stock_code,
                    summary.get("total_assets"),
                    summary.get("total_liabilities"),
                    summary.get("total_equity"),
                    summary.get("revenue"),
                    summary.get("operating_income"),
                    summary.get("net_income_parent"),
                    summary.get("net_income_total"),
                    summary.get("istc_totqy"),
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def get_existing_corp_codes(bsns_year: str, reprt_code: str, fs_div: str) -> set[str]:
    """이미 저장된 (corp_code, bsns_year, reprt_code, fs_div) 조합의 corp_code 목록"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT corp_code
                FROM TB_DART_SUMMARY
                WHERE bsns_year=%s
                AND reprt_code=%s
                AND fs_div=%s
                AND net_income_total IS NOT NULL
                """,
                (bsns_year, reprt_code, fs_div),
            )
            return {row[0] for row in cur.fetchall() if row and row[0]}
    finally:
        conn.close()


def dart_summary_exists(corp_code: str, bsns_year: str, reprt_code: str, fs_div: str) -> bool:
    """해당 (corp_code, bsns_year, reprt_code, fs_div) 조합이 이미 저장돼 있는지 확인"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1
                FROM TB_DART_SUMMARY
                WHERE corp_code=%s
                  AND bsns_year=%s
                  AND reprt_code=%s
                  AND fs_div=%s
                LIMIT 1
                """,
                (corp_code, bsns_year, reprt_code, fs_div),
            )
            return cur.fetchone() is not None
    finally:
        conn.close()


def dart_summary_reprt_codes_for_year(
    corp_code: str, bsns_year: str, fs_div: str
) -> set[str]:
    """해당 (corp_code, bsns_year, fs_div)에 이미 저장된 reprt_code 집합."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT reprt_code
                FROM TB_DART_SUMMARY
                WHERE corp_code=%s AND bsns_year=%s AND fs_div=%s
                """,
                (corp_code, bsns_year, fs_div),
            )
            return {str(row[0]).strip() for row in (cur.fetchall() or []) if row and row[0]}
    finally:
        conn.close()


def dart_summary_reprt_codes_for_year_any_fs(corp_code: str, bsns_year: str) -> set[str]:
    """
    해당 사업연도에 CFS/OFS 어느 쪽으로든 이미 저장된 reprt_code 집합.
    auto 수집은 preferred_fs_div=CFS로 돌지만, 실제 저장은 CFS 비면 OFS로 들어가므로
    존재 여부만 CFS로 조회하면 매번 '없음'으로 오판해 API를 반복 호출한다.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT reprt_code
                FROM TB_DART_SUMMARY
                WHERE corp_code=%s AND bsns_year=%s
                  AND fs_div IN ('CFS', 'OFS')
                  AND net_income_total IS NOT NULL
                """,
                (corp_code, bsns_year),
            )
            return {str(row[0]).strip() for row in (cur.fetchall() or []) if row and row[0]}
    finally:
        conn.close()


def _should_skip_dart_reprt_redundant(
    reprt_code: str,
    existing_reprts: set[str],
) -> bool:
    """
    이미 DB에 있는 보고서만 보고 DART 호출을 생략할지 (같은 사업연도·fs_div 기준).

    - 11011(사업보고서)가 있으면 11013/11012/11014는 스킵 가능
      (분기·반기·3Q 행을 TB에 안 남김 — API 절약, 단 분기별 조회 UI는 annual만 있음)
    - 11014(3분기)가 있으면 그 전에 공시되는 11013·11012만 스킵 가능
      (11011은 3Q 이후에도 없을 수 있어 스킵하지 않음)
    """
    if reprt_code in existing_reprts:
        return False
    if "11011" in existing_reprts and reprt_code in ("11013", "11012", "11014"):
        return True
    if "11014" in existing_reprts and reprt_code in ("11013", "11012"):
        return True
    return False


def _save_dart_summary_row(
    stock_code: str,
    corp_code: str,
    bsns_year: str,
    reprt_code: str,
    fs_div: str,
    *,
    debug: bool = True,
) -> str:
    """
    주요계정 + 주식총수 조회 후 TB_DART_SUMMARY 저장.
    반환: saved | no_summary | no_istc
    """
    summary = fetch_summary_with_fs_fallback(
        corp_code=corp_code,
        bsns_year=bsns_year,
        reprt_code=reprt_code,
        preferred_fs_div=fs_div,
        debug=debug,
    )
    if not summary:
        return "no_summary"

    istc_totqy = fetch_stock_totqy_status(
        corp_code, bsns_year, reprt_code, max_year_back=3, debug=debug
    )
    if istc_totqy is None:
        if debug:
            print(
                f"⚠️ istc_totqy 확보 실패로 저장 스킵: {stock_code} {bsns_year} {reprt_code}"
            )
        return "no_istc"

    summary["istc_totqy"] = istc_totqy
    upsert_tb_dart_summary(
        corp_code=corp_code,
        stock_code=stock_code,
        bsns_year=bsns_year,
        reprt_code=reprt_code,
        fs_div=summary.get("fs_div", fs_div),
        summary=summary,
    )
    if debug:
        parent_reason = summary.get("net_income_parent_reason")
        print(
            f"✅ 저장 완료: {stock_code} {bsns_year} {reprt_code} {summary.get('fs_div', fs_div)}"
            + (f" · net_income_parent_reason={parent_reason}" if parent_reason else "")
        )
    return "saved"


def update_dart_summary_for_all_stocks(
    bsns_year: str,
    reprt_code: str,
    fs_div: str = "CFS",
    limit: Optional[int] = None,
    skip_existing: bool = False,
):
    """
    TB_STOCK에 있는 corp_code를 활용해 전 종목 DART 주요계정 저장
    - limit: 테스트용으로 상위 N개만 처리
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT stock_code, corp_code FROM TB_STOCK "
                "WHERE corp_code IS NOT NULL AND corp_code <> '' "
                "ORDER BY stock_code"
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    if limit:
        rows = rows[:limit]

    existing = set()
    if skip_existing:
        existing = get_existing_corp_codes(bsns_year, reprt_code, fs_div)

    print(f"📌 대상 종목 수: {len(rows)}")
    for idx, (stock_code, corp_code) in enumerate(rows, start=1):
        # 방어적 체크: corp_code 비어있으면 제외
        if not corp_code or str(corp_code).strip() == "":
            continue
        if skip_existing and corp_code in existing:
            continue
        print(f"[{idx}/{len(rows)}] {stock_code} corp_code={corp_code}")
        _save_dart_summary_row(
            stock_code, corp_code, bsns_year, reprt_code, fs_div, debug=True
        )


def update_dart_summary_for_year_range(
    start_year: int,
    end_year: int,
    reprt_codes: list[str],
    fs_div: str = "CFS",
    limit: Optional[int] = None,
    skip_existing: bool = False,
):
    """
    start_year ~ end_year 까지 연도별/보고서별로 전 종목 저장
    reprt_codes 예: ["11013", "11012", "11014", "11011"]
    """
    for year in range(start_year, end_year + 1):
        for reprt_code in reprt_codes:
            print(f"\n===== {year}년 보고서({reprt_code}) 수집 시작 =====")
            update_dart_summary_for_all_stocks(
                bsns_year=str(year),
                reprt_code=reprt_code,
                fs_div=fs_div,
                limit=limit,
                skip_existing=skip_existing,
            )

def update_dart_summary_auto(
    reprt_codes: list[str],
    fs_div: str = "CFS",
    limit: Optional[int] = None,
    *,
    smart_skip_redundant_reprt: bool = True,
):
    """
    TB_STOCK에 corp_code가 있는 종목에 대해,
    연도 구간(start_year~end_year) × reprt_codes 조합을 돌며 저장.
    이미 TB_DART_SUMMARY에 (corp_code, bsns_year, reprt_code, fs_div)가 있으면 스킵.

    smart_skip_redundant_reprt=True 이면, 같은 사업연도에 이미 있는 보고서만 보고
    불필요한 DART 호출을 줄임 (_should_skip_dart_reprt_redundant 참고).
    """
    current_year = datetime.now().year
    # 사업연도 end: 올해(당기) 재무는 아직 공시 전인 경우가 많아 제외 (DART 013 방지)
    start_year = current_year - 3
    end_year = current_year - 1

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT stock_code, corp_code FROM TB_STOCK "
                "WHERE corp_code IS NOT NULL AND corp_code <> '' "
                "ORDER BY stock_code"
            )
            stocks = cur.fetchall()
    finally:
        conn.close()

    if limit:
        stocks = stocks[:limit]

    print(f"📌 대상 종목 수: {len(stocks)}")
    combos = (end_year - start_year + 1) * len(reprt_codes)
    print(
        f"📅 자동 수집 연도: {start_year}~{end_year} "
        f"(연도×보고서 {combos}회/종목, 당기연도 제외, 이미 있으면 스킵"
        f"{', 보고서 중복 스킵 ON' if smart_skip_redundant_reprt else ''})"
    )

    for idx, (stock_code, corp_code) in enumerate(stocks, start=1):
        if not corp_code or str(corp_code).strip() == "":
            continue

        print(f"\n[{idx}/{len(stocks)}] {stock_code} corp_code={corp_code}")

        n_skip_exist = 0
        n_skip_redundant = 0
        n_saved = 0
        n_no_summary = 0
        n_no_istc = 0

        for year in range(start_year, end_year + 1):
            y = str(year)
            # CFS만 보면 OFS-only 행이 '없음'으로 잡혀 같은 데이터를 매번 재조회함
            existing_reprts = dart_summary_reprt_codes_for_year_any_fs(corp_code, y)
            for reprt_code in reprt_codes:
                # 이미 있으면 스킵 (fs_div는 fetch_summary_with_fs_fallback 결과(fs_div)로 저장됨)
                # 존재 체크는 현재 입력 fs_div 기준으로 하며, upsert 시 COALESCE로 null 덮어쓰기 방지.
                if reprt_code in existing_reprts:
                    n_skip_exist += 1
                    continue

                if smart_skip_redundant_reprt and _should_skip_dart_reprt_redundant(
                    reprt_code, existing_reprts
                ):
                    n_skip_redundant += 1
                    continue

                result = _save_dart_summary_row(
                    stock_code,
                    corp_code,
                    y,
                    reprt_code,
                    fs_div,
                    debug=True,
                )
                if result == "saved":
                    n_saved += 1
                    existing_reprts.add(reprt_code)
                elif result == "no_summary":
                    n_no_summary += 1
                else:
                    n_no_istc += 1

        print(
            f"   → 집계: 저장 {n_saved}, 이미있음 {n_skip_exist}, "
            f"중복보고서생략 {n_skip_redundant}, "
            f"요약없음 {n_no_summary}, 주식수실패 {n_no_istc}"
        )

if __name__ == "__main__":
    # 1) corp_code 매핑 업데이트
    mapping = download_and_parse_corpcode()
    print(f"상장사(stock_code 있는 기업) 매핑 수: {len(mapping)}")
    update_tb_stock_corp_code(mapping)

    # 2) 자동 수집: TB_DART_SUMMARY 상태 기반
    update_dart_summary_auto(
        reprt_codes=["11013", "11012", "11014", "11011"],
        fs_div="CFS",
        limit=None,  # 테스트 시 숫자 입력
    )

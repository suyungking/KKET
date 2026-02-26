import os
import io
import zipfile
import requests
import xml.etree.ElementTree as ET
from typing import Optional
from datetime import datetime
from dotenv import load_dotenv
from app.db import get_connection  # 너 db.py 위치에 맞게 수정

load_dotenv()
DART_KEY = os.getenv("DART_API_KEY")  # .env에 DART_API_KEY 넣어줘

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
    except Exception as e:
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
    res = requests.get(url, params=params, timeout=30)
    res.raise_for_status()
    return res.json()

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

def extract_summary_from_dart_response(resp: dict, fs_div: str = "CFS") -> dict:
    """
    DART 응답에서 주요 계정만 추출
    fs_div: 'CFS'(연결), 'OFS'(별도)
    """
    if not resp or resp.get("status") != "000":
        return {}

    rows = resp.get("list") or []
    # 계정명 매핑
    targets = {
        "자산총계": "total_assets",
        "부채총계": "total_liabilities",
        "자본총계": "total_equity",
        "매출액": "revenue",
        "영업이익": "operating_income",
        # 당기순이익 표기 변형들
        "당기순이익": "net_income",
        "당기순이익(손실)": "net_income",
        "당기순손익": "net_income",
    }

    summary = {v: None for v in targets.values()}

    for row in rows:
        if row.get("fs_div") != fs_div:
            continue
        account_nm = row.get("account_nm", "").strip()
        if account_nm in targets:
            key = targets[account_nm]
            summary[key] = _to_int_amount(row.get("thstrm_amount"))

    summary["fs_div"] = fs_div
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
                 revenue, operating_income, net_income)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    stock_code = VALUES(stock_code),
                    total_assets = VALUES(total_assets),
                    total_liabilities = VALUES(total_liabilities),
                    total_equity = VALUES(total_equity),
                    revenue = VALUES(revenue),
                    operating_income = VALUES(operating_income),
                    net_income = VALUES(net_income)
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
                    summary.get("net_income"),
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def is_dart_summary_empty() -> bool:
    """TB_DART_SUMMARY가 비어있는지 확인"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(1) FROM TB_DART_SUMMARY")
            row = cur.fetchone()
            return not row or row[0] == 0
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
                AND net_income IS NOT NULL
                """,
                (bsns_year, reprt_code, fs_div),
            )
            return {row[0] for row in cur.fetchall() if row and row[0]}
    finally:
        conn.close()

def update_dart_summary_for_stock(
    stock_code: str,
    bsns_year: str,
    reprt_code: str,
    fs_div: str = "CFS",
):
    """
    TB_STOCK의 corp_code를 사용해 DART 주요계정 조회 후 TB_DART_SUMMARY 저장
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT corp_code FROM TB_STOCK WHERE stock_code=%s LIMIT 1",
                (stock_code,),
            )
            row = cur.fetchone()
            if not row or not row[0]:
                print(f"⚠️ corp_code 없음: stock_code={stock_code}")
                return
            corp_code = row[0]
    finally:
        conn.close()

    resp = fetch_fnltt_singl_acnt(corp_code, bsns_year, reprt_code)
    summary = extract_summary_from_dart_response(resp, fs_div=fs_div)
    if not summary:
        print(f"⚠️ DART 응답 없음/실패: corp_code={corp_code} bsns_year={bsns_year} reprt_code={reprt_code}")
        return

    upsert_tb_dart_summary(
        corp_code=corp_code,
        stock_code=stock_code,
        bsns_year=bsns_year,
        reprt_code=reprt_code,
        fs_div=summary.get("fs_div", fs_div),
        summary=summary,
    )
    print(f"✅ TB_DART_SUMMARY 저장 완료: {stock_code} {bsns_year} {reprt_code} {fs_div}")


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
        resp = fetch_fnltt_singl_acnt(corp_code, bsns_year, reprt_code)
        summary = extract_summary_from_dart_response(resp, fs_div=fs_div)
        if not summary:
            print(f"⚠️ DART 응답 없음/실패: {stock_code} ({corp_code})")
            continue
        upsert_tb_dart_summary(
            corp_code=corp_code,
            stock_code=stock_code,
            bsns_year=bsns_year,
            reprt_code=reprt_code,
            fs_div=summary.get("fs_div", fs_div),
            summary=summary,
        )
        print(f"✅ 저장 완료: {stock_code} {bsns_year} {reprt_code} {fs_div}")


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
):
    """
    요구사항에 따른 자동 수집:
    1) TB_DART_SUMMARY 비어있으면: 최근 3년(현재/전년/전전년) 전부 수집
    2) 데이터가 있으면: 올해만 수집, 이미 있는 조합은 스킵
    """
    current_year = datetime.now().year
    if is_dart_summary_empty():
        start_year = current_year - 2
        end_year = current_year
        update_dart_summary_for_year_range(
            start_year=start_year,
            end_year=end_year,
            reprt_codes=reprt_codes,
            fs_div=fs_div,
            limit=limit,
            skip_existing=False,
        )
    else:
        update_dart_summary_for_year_range(
            start_year=current_year -1 ,
            end_year=current_year,
            reprt_codes=reprt_codes,
            fs_div=fs_div,
            limit=limit,
            skip_existing=True,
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

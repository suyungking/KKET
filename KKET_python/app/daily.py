import os
import json
import requests
import time
from datetime import datetime, timedelta, time as dt_time
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from app.db import ping_db, get_connection
from typing import List, Dict, Optional
import builtins as _builtins

load_dotenv()

app = FastAPI()

# CORS 설정 (프론트엔드와 연동을 위해)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],  # Vite 기본 포트
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_URL = os.getenv("KIS_BASE_URL", "https://openapi.koreainvestment.com:9443").rstrip("/")
APPKEY = os.getenv("KIS_APPKEY")
APPSECRET = os.getenv("KIS_APPSECRET")

if not APPKEY or not APPSECRET:
    pass

# 토큰 캐싱 (전역 변수)
_cached_token: str = None
_token_expires_at: datetime = None


def _yyyymmdd_to_date_str(yyyymmdd: str) -> str:
    """YYYYMMDD -> YYYY-MM-DD"""
    return datetime.strptime(yyyymmdd, "%Y%m%d").date().isoformat()


def _pick_first(d: dict, keys: list[str]):
    for k in keys:
        if k in d and d[k] is not None and str(d[k]).strip() != "":
            return d[k]
    return None


def _to_int_like(v):
    if v is None:
        return None
    if isinstance(v, int):
        return v
    s = str(v).strip().replace(",", "")
    if s == "":
        return None
    try:
        return int(float(s))
    except Exception:
        return None


def _normalize_investor_type(inv_type_raw: str) -> str:
    """투자자 유형을 표준화된 이름으로 변환"""
    if not inv_type_raw:
        return "UNKNOWN"
    
    inv_type_str = str(inv_type_raw).strip()
    inv_type_lower = inv_type_str.upper()
    
    # 한글 매핑 (우선순위: 연기금 > 기관 > 외국인 > 개인)
    if "연기금" in inv_type_str or "PENSION" in inv_type_lower:
        return "연기금"
    elif "기관" in inv_type_str and "연기금" not in inv_type_str:
        return "기관"
    elif "외국인" in inv_type_str or "FOREIGN" in inv_type_lower or "FRGN" in inv_type_lower:
        return "외국인"
    elif "개인" in inv_type_str or "PERSONAL" in inv_type_lower or "PRSN" in inv_type_lower:
        return "개인"
    elif "ORG" in inv_type_lower or "ORGN" in inv_type_lower:
        return "기관"
    else:
        # 원본 값 반환 (한글이면 그대로, 아니면 UNKNOWN)
        if any(ord(c) >= 0xAC00 and ord(c) <= 0xD7A3 for c in inv_type_str):
            return inv_type_str
        else:
            return "UNKNOWN"


def _extract_daily_prices(r0: dict) -> tuple[Optional[int], Optional[int], Optional[int]]:
    """row에서 최고가/최저가/종가 추출. KIS API 필드명 후보 사용."""
    high = _to_int_like(_pick_first(r0, ["stck_hgpr", "stck_prpr_high", "high_price", "hgpr"]))
    low = _to_int_like(_pick_first(r0, ["stck_lwpr", "stck_prpr_low", "low_price", "lwpr"]))
    close = _to_int_like(_pick_first(r0, ["stck_clpr", "stck_prpr", "close_price", "clpr"]))
    return (high, low, close)


INVESTOR_NAME_NORMALIZATION: dict[str, str] = {
    # API/내부에서 사용하는 명칭 -> DB에 최종 저장할 통일 명칭
    "증권": "금융투자",
    "종금": "기타금융",
    "투자신탁": "투신",
    "기관": "기관계",
    # DART/KIS 명칭 "기금"은 화면에서는 "연기금등"으로 표시
    "기금": "연기금등",
    # 혹시 다른 곳에서 "연기금" 명칭을 직접 쓸 경우도 동일하게 통일
    "연기금": "연기금등",
}


def extract_api_trade_date_yyyymmdd(rows: list) -> Optional[str]:
    """
    KIS 응답 첫 row의 실제 영업일(stck_bsop_date)을 YYYYMMDD로 반환.
    공휴일 등 비거래일에 요청하면 API가 직전 거래일 데이터를 주는 경우가 있어,
    요청일과 이 값이 다를 때는 저장하면 안 된다.
    """
    if not rows or not isinstance(rows[0], dict):
        return None
    r0 = rows[0]
    raw = r0.get("stck_bsop_date") or r0.get("STCK_BSOP_DATE") or ""
    s = str(raw).replace("-", "").replace(".", "").strip()
    if len(s) == 8 and s.isdigit():
        return s
    return None


def extract_trade_entries(rows: list[dict]) -> tuple[list[tuple[str, int]], Optional[int], Optional[int], Optional[int]]:
    """
    KIS 응답의 rows에서 (investor_type, net_buy_qty) 리스트와
    해당일 최고가/최저가/종가를 추출해 반환.
    반환: (entries, high_price, low_price, close_price)
    """
    entries: list[tuple[str, int]] = []
    high_price, low_price, close_price = None, None, None

    if not rows:
        return (entries, high_price, low_price, close_price)

    # 각 row는 하나의 날짜 데이터이고, 그 안에 여러 투자자 유형의 순매수 수량이 모두 들어있음
    # 첫 번째 row만 사용 (같은 날짜이므로)
    if len(rows) > 0 and isinstance(rows[0], dict):
        r0 = rows[0]
        
        # KIS API 실제 필드명에 맞춘 매핑 (순매수: ntby)
        candidate_maps = [
            ("외국인", ["frgn_ntby_qty"]),
            ("개인", ["prsn_ntby_qty"]),
            ("기관계", ["orgn_ntby_qty"]),
            ("증권", ["scrt_ntby_qty"]),
            ("투자신탁", ["ivtr_ntby_qty"]),
            # 최신 명세 기준: 사모펀드 순매수 거래량
            ("사모펀드", ["pe_fund_ntby_vol"]),
            ("은행", ["bank_ntby_qty"]),
            ("보험", ["insu_ntby_qty"]),
            ("종금", ["mrbn_ntby_qty"]),
            ("기금", ["fund_ntby_qty"]),
            # 최신 명세 기준: 기타법인/기타단체 순매수 거래량
            ("기타법인", ["etc_corp_ntby_vol"]),
        ]
        
        for inv_type, keys in candidate_maps:
            val = _pick_first(r0, keys)
            qty = _to_int_like(val)
            if qty is not None:  # 0이어도 컬럼은 채우기 위해 저장
                normalized = INVESTOR_NAME_NORMALIZATION.get(inv_type, inv_type)
                entries.append((normalized, qty))

        high_price, low_price, close_price = _extract_daily_prices(r0)

        if entries:
            return (entries, high_price, low_price, close_price)

    return (entries, high_price, low_price, close_price)


def db_check_exists_trade_daily(stock_code: str, trade_date_yyyymmdd: str) -> bool:
    """특정 종목/날짜의 데이터가 이미 DB에 있는지 확인"""
    trade_date = _yyyymmdd_to_date_str(trade_date_yyyymmdd)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM TB_TRADE_DAILY WHERE stock_code=%s AND trade_date=%s LIMIT 1",
                (stock_code, trade_date)
            )
            exists = cur.fetchone() is not None
        return exists
    finally:
        conn.close()


def db_get_existing_trade_dates(
    stock_code: str,
    start_date_yyyymmdd: str,
    end_date_yyyymmdd: str,
    conn=None,
) -> set[str]:
    """
    종목/기간 구간에 이미 존재하는 trade_date(YYYYMMDD)를 한 번에 조회.
    날짜별 exists 체크를 대체해 DB 연결/쿼리 횟수를 크게 줄인다.
    """
    if not start_date_yyyymmdd or not end_date_yyyymmdd:
        return set()

    start_date = _yyyymmdd_to_date_str(start_date_yyyymmdd)
    end_date = _yyyymmdd_to_date_str(end_date_yyyymmdd)

    own_conn = False
    if conn is None:
        conn = get_connection()
        own_conn = True
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT trade_date
                FROM TB_TRADE_DAILY
                WHERE stock_code=%s
                  AND trade_date BETWEEN %s AND %s
                GROUP BY trade_date
                """,
                (stock_code, start_date, end_date),
            )
            rows = cur.fetchall() or []
            existing: set[str] = set()
            for (d,) in rows:
                if d:
                    existing.add(d.strftime("%Y%m%d"))
            return existing
    finally:
        if own_conn:
            conn.close()


def db_upsert_trade_daily(
    stock_code: str,
    trade_date_yyyymmdd: str,
    entries: list[tuple[str, int]],
):
    """TB_TRADE_DAILY: 순매수만 (투자자 유형별). 시세는 TB_TRADE_PRICE에 별도 저장."""
    if not entries:
        return

    trade_date = _yyyymmdd_to_date_str(trade_date_yyyymmdd)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # FK(TB_STOCK) 존재 확인
            cur.execute("SELECT 1 FROM TB_STOCK WHERE stock_code=%s LIMIT 1", (stock_code,))
            exists = cur.fetchone() is not None
            if not exists:
                # 여기서는 안전하게 스킵
                return

            sql = """
                INSERT INTO TB_TRADE_DAILY (stock_code, trade_date, investor_type, net_buy_qty)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    net_buy_qty = VALUES(net_buy_qty)
            """
            params = [
                (stock_code, trade_date, inv_type, qty)
                for inv_type, qty in entries
            ]
            cur.executemany(sql, params)
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_upsert_trade_daily_with_conn(
    conn,
    *,
    stock_code: str,
    trade_date_yyyymmdd: str,
    entries: list[tuple[str, int]],
    stock_fk_ok: bool = True,
) -> None:
    """배치용: TB_TRADE_DAILY 순매수만 (conn 재사용)"""
    if not entries:
        return

    trade_date = _yyyymmdd_to_date_str(trade_date_yyyymmdd)

    with conn.cursor() as cur:
        if not stock_fk_ok:
            return

        sql = """
            INSERT INTO TB_TRADE_DAILY (stock_code, trade_date, investor_type, net_buy_qty)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                net_buy_qty = VALUES(net_buy_qty)
        """
        params = [
            (stock_code, trade_date, inv_type, qty)
            for inv_type, qty in entries
        ]
        cur.executemany(sql, params)


def db_upsert_trade_price(
    stock_code: str,
    trade_date_yyyymmdd: str,
    high_price: Optional[int],
    low_price: Optional[int],
    close_price: Optional[int],
) -> None:
    """TB_TRADE_PRICE: 일자·종목별 고/저/종 (순매수 이후에 호출)"""
    if high_price is None and low_price is None and close_price is None:
        return

    trade_date = _yyyymmdd_to_date_str(trade_date_yyyymmdd)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM TB_STOCK WHERE stock_code=%s LIMIT 1", (stock_code,))
            if cur.fetchone() is None:
                return
            cur.execute(
                """
                INSERT INTO TB_TRADE_PRICE (stock_code, trade_date, high_price, low_price, close_price)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    high_price = COALESCE(VALUES(high_price), high_price),
                    low_price = COALESCE(VALUES(low_price), low_price),
                    close_price = COALESCE(VALUES(close_price), close_price)
                """,
                (stock_code, trade_date, high_price, low_price, close_price),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_upsert_trade_price_with_conn(
    conn,
    *,
    stock_code: str,
    trade_date_yyyymmdd: str,
    high_price: Optional[int],
    low_price: Optional[int],
    close_price: Optional[int],
    stock_fk_ok: bool = True,
) -> None:
    """배치용: TB_TRADE_PRICE (TB_TRADE_DAILY 저장 직후 같은 트랜잭션에서 호출)"""
    if high_price is None and low_price is None and close_price is None:
        return
    if not stock_fk_ok:
        return

    trade_date = _yyyymmdd_to_date_str(trade_date_yyyymmdd)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO TB_TRADE_PRICE (stock_code, trade_date, high_price, low_price, close_price)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                high_price = COALESCE(VALUES(high_price), high_price),
                low_price = COALESCE(VALUES(low_price), low_price),
                close_price = COALESCE(VALUES(close_price), close_price)
            """,
            (stock_code, trade_date, high_price, low_price, close_price),
        )


def get_date_range(start_date_yyyymmdd: str, end_date_yyyymmdd: str) -> List[str]:
    """
    시작일~종료일 중 월~금(주말 제외) YYYYMMDD 리스트.
    공휴일은 여기서 걸러지지 않으므로, 저장 전에 API stck_bsop_date와
    요청일이 일치할 때만 upsert 해야 한다.
    """
    start = datetime.strptime(start_date_yyyymmdd, "%Y%m%d")
    end = datetime.strptime(end_date_yyyymmdd, "%Y%m%d")
    
    dates = []
    current = start
    while current <= end:
        # 주말 제외 (월=0, 일=6)
        if current.weekday() < 5:  # 월~금만
            dates.append(current.strftime("%Y%m%d"))
        current += timedelta(days=1)
    
    return dates


def get_kospi_stock_codes() -> List[str]:
    """TB_STOCK에서 코스피 종목 코드 목록 가져오기"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT stock_code FROM TB_STOCK WHERE market='KOSPI' ORDER BY stock_code")
            codes = [row[0] for row in cur.fetchall()]
        return codes
    finally:
        conn.close()

def get_max_trade_date(stock_code: Optional[str] = None) -> Optional[str]:
    """
    TB_TRADE_DAILY의 마지막 수집일 (YYYYMMDD) 반환
    - stock_code가 None이면 테이블 전체 기준
    - stock_code가 주어지면 해당 종목 기준
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if stock_code:
                cur.execute(
                    "SELECT MAX(trade_date) FROM TB_TRADE_DAILY WHERE stock_code=%s",
                    (stock_code,),
                )
            else:
                cur.execute("SELECT MAX(trade_date) FROM TB_TRADE_DAILY")
            row = cur.fetchone()
            if not row or not row[0]:
                return None
            return row[0].strftime("%Y%m%d")
    finally:
        conn.close()
def get_access_token(force_refresh: bool = False) -> str:
    """
    OAuth2 접근토큰 발급 (/oauth2/tokenP)
    토큰을 캐싱하여 재사용 (만료 전까지)
    """
    global _cached_token, _token_expires_at
    
    # 캐시된 토큰이 있고 아직 유효하면 재사용
    if not force_refresh and _cached_token and _token_expires_at:
        if datetime.now() < _token_expires_at:
            return _cached_token

    url = f"{BASE_URL}/oauth2/tokenP"
    
    payload = {
        "grant_type": "client_credentials",
        "appkey": APPKEY,
        "appsecret": APPSECRET,
    }
    headers = {"content-type": "application/json; charset=utf-8"}

    try:
        r = requests.post(url, headers=headers, data=json.dumps(payload), timeout=20)
        
        # 403 에러 처리
        if r.status_code == 403:
            error_msg = f"403 Forbidden: API 키가 잘못되었거나 권한이 없습니다. KIS_APPKEY / KIS_APPSECRET 확인 필요"
            raise RuntimeError(error_msg)
        
        r.raise_for_status()
        data = r.json()

        token = data.get("access_token")
        if not token:
            raise RuntimeError(f"토큰 발급 실패: {data}")
        
        # 토큰 캐싱 (만료 시간: 23시간 후로 설정, 실제로는 API 응답의 expires_in 사용 가능)
        _cached_token = token
        _token_expires_at = datetime.now() + timedelta(hours=23)  # 안전하게 23시간
        return token
    
    except requests.exceptions.RequestException as e:
        raise

def find_first_list_in_json(obj):
    """응답 JSON에서 '리스트(배열)' 형태의 데이터 중 첫 번째를 찾아 반환"""
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            found = find_first_list_in_json(v)
            if isinstance(found, list) and len(found) > 0:
                return found
    return None

def fetch_investor_trade_by_stock_daily(
    stock_code: str,
    date_yyyymmdd: str,
    market_div: str = "J",  # J:KRX, NX:NXT, UN:통합 (명세서)
):
    """
    종목별 투자자매매동향(일별)
    URL: /uapi/domestic-stock/v1/quotations/investor-trade-by-stock-daily
    TR_ID: FHPTJ04160001
    """
    
    token = get_access_token()
    url = f"{BASE_URL}/uapi/domestic-stock/v1/quotations/investor-trade-by-stock-daily"

    headers = {
        "content-type": "application/json; charset=utf-8",
        "authorization": f"Bearer {token}",
        "appkey": APPKEY,
        "appsecret": APPSECRET,
        "tr_id": "FHPTJ04160001",
        "custtype": "P",  # 개인(P)로 일단 테스트 (법인이면 B 등으로 다를 수 있음)
    }

    params = {
        "FID_COND_MRKT_DIV_CODE": market_div,
        "FID_INPUT_ISCD": stock_code,        # 6자리 종목코드
        "FID_INPUT_DATE_1": date_yyyymmdd,   # YYYYMMDD (해당일은 장 종료 후 조회 정상)
        "FID_ORG_ADJ_PRC": "",               # 공란 입력 (명세서)
        "FID_ETC_CLS_CODE": "",              # 공란 입력 (명세서)
    }

    r = requests.get(url, headers=headers, params=params, timeout=20)
    
    # 401/403 에러 처리 (토큰 만료 또는 권한 없음)
    if r.status_code == 401 or r.status_code == 403:
        # 토큰 강제 갱신
        token = get_access_token(force_refresh=True)
        headers["authorization"] = f"Bearer {token}"
        # 재시도
        r = requests.get(url, headers=headers, params=params, timeout=20)
        r.raise_for_status()
    else:
        r.raise_for_status()
    
    result = r.json()
    return result

@app.get("/")
def read_root():
    return {"message": "KIS API 서버가 실행 중입니다."}


@app.post("/api/batch-fetch-trades")
def batch_fetch_trades(
    start_date: str = None,        # None이면 내부에서 자동 계산
    end_date: str = None,          # None이면 오늘로 자동 설정
    skip_existing: bool = True,
    delay_seconds: float = 0.12
):
    """
    코스피 모든 종목의 투자자 매매동향 데이터를 배치로 수집합니다.
    - start_date / end_date 를 명시하면 해당 기간으로 고정
    - start_date / end_date 를 생략하면, 종목별로 자동 기간 결정:
      * 해당 종목 데이터가 하나도 없으면: 최근 3년치
      * 해당 종목 데이터가 있으면: 그 종목의 MAX(trade_date)+1 ~ (오늘 17:10 이후면 오늘, 아니면 어제)
    """
    now = datetime.now()
    yesterday = now - timedelta(days=1)
    # 17:10(5시 10분) 이후면 오늘까지, 아니면 어제까지만 (장 마감 후 데이터 반영 시점)
    auto_end_dt = now if now.time() >= dt_time(17, 10) else yesterday

    print("🚀 [배치 작업] 시작")

    try:
        if not APPKEY or not APPSECRET:
            raise HTTPException(
                status_code=500,
                detail="KIS_APPKEY / KIS_APPSECRET 를 .env에 설정하세요."
            )
        
        # DB 연결 확인
        if not ping_db():
            raise HTTPException(status_code=500, detail="DB 연결 실패")
        
        # 코스피 종목 코드 목록 가져오기
        stock_codes = get_kospi_stock_codes()
        progress_every = 50

        # 통계
        stats = {
            "total_stocks": len(stock_codes),
            "total_dates": 0,
            "processed_stocks": 0,
            "processed_dates": 0,
            "skipped_dates": 0,
            "skipped_non_trading": 0,
            "saved_entries": 0,
            "errors": []
        }

        print(f"📦 [배치] 대상 종목: {len(stock_codes)}개")
        
        # 각 종목 처리
        for idx, stock_code in enumerate(stock_codes, 1):
            if idx == 1 or idx % progress_every == 0 or idx == len(stock_codes):
                print(f"📊 [배치] 진행중: {idx}/{len(stock_codes)} ({stock_code})")
            else:
                # 매 종목마다 "넘어감"이 보이도록 최소 로그
                print(f"➡️ [배치] 종목 시작: {idx}/{len(stock_codes)} ({stock_code})")

            # 종목당 커넥션 1회만 사용 (날짜 루프에서 재사용)
            conn_stock = get_connection()
            try:
                with conn_stock.cursor() as cur:
                    cur.execute("SELECT 1 FROM TB_STOCK WHERE stock_code=%s LIMIT 1", (stock_code,))
                    stock_fk_ok = cur.fetchone() is not None

                # 종목 단위 기간 계산: start_date / end_date 파라미터가 없을 때만 자동
                if not start_date or not end_date:
                    max_date = get_max_trade_date(stock_code)
                    if not max_date:
                        # 해당 종목 첫 실행: 최근 3년
                        _start = (auto_end_dt - timedelta(days=365 * 3)).strftime("%Y%m%d")
                        _end = auto_end_dt.strftime("%Y%m%d")
                    else:
                        # 이후 실행: 해당 종목의 max_date + 1 ~ (오늘 17:10 이후면 오늘, 아니면 어제)
                        max_dt = datetime.strptime(max_date, "%Y%m%d")
                        _start = (max_dt + timedelta(days=1)).strftime("%Y%m%d")
                        _end = auto_end_dt.strftime("%Y%m%d")
                else:
                    # 명시된 전체 기간을 그대로 사용
                    _start = start_date
                    _end = end_date

                # 수집할 기간이 없으면 이 종목 스킵
                if _start > _end:
                    print(f"⏭️ [배치] 종목 스킵(기간 없음): {stock_code}")
                    continue

                date_list = get_date_range(_start, _end)
                stats["total_dates"] += len(date_list)
                if idx == 1 or idx % progress_every == 0 or idx == len(stock_codes):
                    print(f"  기간: {_start}~{_end}, 대상 거래일: {len(date_list)}개")

                # 날짜별 DB exists 체크 대신, 종목/기간 단위로 한 번에 조회
                existing_dates = (
                    db_get_existing_trade_dates(stock_code, _start, _end, conn=conn_stock)
                    if skip_existing
                    else set()
                )

                for date_yyyymmdd in date_list:
                    try:
                        # 중복 체크(종목/기간 벌크 조회 결과로 스킵)
                        if skip_existing and date_yyyymmdd in existing_dates:
                            stats["skipped_dates"] += 1
                            continue

                        # API 호출
                        data = fetch_investor_trade_by_stock_daily(
                            stock_code=stock_code,
                            date_yyyymmdd=date_yyyymmdd,
                        )

                        # 데이터 파싱
                        rows = find_first_list_in_json(data)
                        if not rows:
                            continue

                        # 공휴일 등: API가 직전 거래일 데이터를 주면 요청일과 다름 → 저장 금지
                        api_trade_date = extract_api_trade_date_yyyymmdd(rows)
                        if not api_trade_date or api_trade_date != date_yyyymmdd:
                            stats["skipped_non_trading"] += 1
                            continue

                        # 투자자별 데이터 추출 및 가격 추출
                        entries, high_price, low_price, close_price = extract_trade_entries(rows)
                        if not entries:
                            continue

                        # 1) TB_TRADE_DAILY: 투자자별 순매수 먼저 (실제 영업일만)
                        db_upsert_trade_daily_with_conn(
                            conn_stock,
                            stock_code=stock_code,
                            trade_date_yyyymmdd=api_trade_date,
                            entries=entries,
                            stock_fk_ok=stock_fk_ok,
                        )
                        # 2) TB_TRADE_PRICE: 같은 일자 시세
                        db_upsert_trade_price_with_conn(
                            conn_stock,
                            stock_code=stock_code,
                            trade_date_yyyymmdd=api_trade_date,
                            high_price=high_price,
                            low_price=low_price,
                            close_price=close_price,
                            stock_fk_ok=stock_fk_ok,
                        )
                        conn_stock.commit()
                        stats["saved_entries"] += len(entries)
                        stats["processed_dates"] += 1

                    except Exception as e:
                        conn_stock.rollback()
                        error_msg = f"{stock_code}/{date_yyyymmdd}: {str(e)}"
                        stats["errors"].append(error_msg)
                        if len(stats["errors"]) <= 5:
                            print(f"❌ [배치] 에러: {error_msg}")

                        # 403 에러인 경우 토큰 강제 갱신 시도
                        if "403" in str(e) or "Forbidden" in str(e):
                            try:
                                get_access_token(force_refresh=True)
                            except Exception:
                                pass

                        # 에러 발생해도 다음 날짜로 계속 진행
                        continue

                stats["processed_stocks"] += 1
                print(f"✅ [배치] 종목 완료: {idx}/{len(stock_codes)} ({stock_code})")

                # 마지막 종목이 아니면 대기
                if idx < len(stock_codes):
                    time.sleep(delay_seconds)
            finally:
                conn_stock.close()
        
        return {
            "success": True,
            "message": "배치 작업 완료",
            "stats": stats
        }
    
    except Exception as e:
        print(f"❌ [배치] 치명적 에러: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/investor-trade")
def get_investor_trade(
    stock_code: str = "005930",  # 기본값: 삼성전자
    date_yyyymmdd: str = None,
    limit: int = 5
):
    """
    투자자 매매동향 데이터를 가져옵니다.
    - stock_code: 종목코드 (6자리, 기본값: 005930)
    - date_yyyymmdd: 날짜 (YYYYMMDD 형식, 기본값: 어제)
    - limit: 반환할 데이터 개수 (기본값: 5)
    """
    # 진행상태 최소 로그만 남김
    print("🔄 [요청] 투자자 매매동향 상세 조회 시작")
    try:
        if not APPKEY or not APPSECRET:
            raise HTTPException(
                status_code=500,
                detail="KIS_APPKEY / KIS_APPSECRET 를 .env에 설정하세요."
            )
        
        # 날짜가 없으면 어제 날짜 사용
        if not date_yyyymmdd:
            date_yyyymmdd = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
        
        # API 호출
        data = fetch_investor_trade_by_stock_daily(
            stock_code=stock_code,
            date_yyyymmdd=date_yyyymmdd
        )
        
        # 리스트 데이터 찾기
        rows = find_first_list_in_json(data)
        
        if not rows:
            return {
                "success": False,
                "message": "리스트 형태의 데이터를 찾을 수 없습니다.",
                "raw_data": data
            }
        
        # limit 개수만큼만 반환 (최대 5개)
        limited_rows = rows[:min(limit, 5)]
        
        # 실제 응답 구조 확인용 로그 (디버깅)
        if limited_rows and len(limited_rows) > 0:
            pass

        # DB 저장 (필요한 값만 추려서 저장, 최고가/최저가/종가 포함)
        # 요청일과 API 실제 영업일이 같을 때만 저장 (공휴일 캐리오버 방지)
        if ping_db():
            api_trade_date = extract_api_trade_date_yyyymmdd(limited_rows)
            if api_trade_date and api_trade_date == date_yyyymmdd:
                entries, high_price, low_price, close_price = extract_trade_entries(limited_rows)
                try:
                    # 1) 순매수 → TB_TRADE_DAILY, 2) 시세 → TB_TRADE_PRICE
                    db_upsert_trade_daily(
                        stock_code=stock_code,
                        trade_date_yyyymmdd=api_trade_date,
                        entries=entries,
                    )
                    db_upsert_trade_price(
                        stock_code=stock_code,
                        trade_date_yyyymmdd=api_trade_date,
                        high_price=high_price,
                        low_price=low_price,
                        close_price=close_price,
                    )
                except Exception as e:
                    # 저장 실패해도 조회 응답은 그대로 반환
                    pass
        else:
            pass
        
        result = {
            "success": True,
            "total_count": len(rows),
            "returned_count": len(limited_rows),
            "data": limited_rows
        }
        
        _builtins.print("요청성공")
        return result
    
    except Exception as e:
        print(f"❌ [요청] 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import argparse
    import threading
    import uvicorn

    parser = argparse.ArgumentParser(description="KIS 일별 수급 수집 서버/배치 실행")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--auto-batch",
        action="store_true",
        help="서버 기동 후 배치 수집을 백그라운드로 자동 시작",
    )
    parser.add_argument(
        "--batch-only",
        action="store_true",
        help="서버 없이 배치 수집만 실행 후 종료",
    )
    parser.add_argument("--start-date", default=None, help="배치 시작일(YYYYMMDD). 미지정 시 자동")
    parser.add_argument("--end-date", default=None, help="배치 종료일(YYYYMMDD). 미지정 시 자동")
    parser.add_argument("--delay-seconds", type=float, default=0.12)
    parser.add_argument("--no-skip-existing", action="store_true", help="기존 데이터 스킵 비활성화")
    args = parser.parse_args()

    def _run_batch() -> None:
        # FastAPI 핸들러를 직접 호출해도 동작(동기 함수)
        try:
            batch_fetch_trades(
                start_date=args.start_date,
                end_date=args.end_date,
                skip_existing=not args.no_skip_existing,
                delay_seconds=args.delay_seconds,
            )
        except Exception as e:
            print(f"❌ [배치] 실행 실패: {e}")

    if args.batch_only:
        _run_batch()
    else:
        if args.auto_batch:
            threading.Thread(target=_run_batch, daemon=True).start()
        uvicorn.run(app, host=args.host, port=args.port)

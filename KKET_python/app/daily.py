import os
import json
import requests
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from app.db import ping_db, get_connection
from typing import List, Dict, Optional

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
    print("⚠️ 경고: KIS_APPKEY / KIS_APPSECRET 를 .env에 설정하세요.")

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
            print(f"⚠️ [투자자 유형] 알 수 없는 값: '{inv_type_raw}' -> UNKNOWN으로 처리")
            return "UNKNOWN"


def extract_trade_entries(rows: list[dict]) -> list[tuple[str, int]]:
    """
    KIS 응답의 rows(딕셔너리 리스트)에서
    (investor_type, net_buy_qty)만 뽑아 반환.
    
    실제 KIS API 응답 구조:
    - output2 배열의 각 row는 하나의 날짜 데이터
    - 각 row에는 투자자 유형 필드가 없고, 각 투자자별 순매수 수량 필드가 있음
    - 예: frgn_ntby_qty (외국인), prsn_ntby_qty (개인), orgn_ntby_qty (기관계), fund_ntby_qty (기금) 등
    """
    entries: list[tuple[str, int]] = []

    if not rows:
        return entries

    # 각 row는 하나의 날짜 데이터이고, 그 안에 여러 투자자 유형의 순매수 수량이 모두 들어있음
    # 첫 번째 row만 사용 (같은 날짜이므로)
    if len(rows) > 0 and isinstance(rows[0], dict):
        r0 = rows[0]
        
        # KIS API 실제 필드명에 맞춘 매핑
        candidate_maps = [
            ("외국인", ["frgn_ntby_qty"]),
            ("개인", ["prsn_ntby_qty"]),
            ("기관", ["orgn_ntby_qty"]),  # 기관계 순매수 수량
            ("기금", ["fund_ntby_qty"]),  # 기금 순매수 수량
            ("증권", ["scrt_ntby_qty"]),  # 증권 순매수 수량
            ("투자신탁", ["ivtr_ntby_qty"]),  # 투자신탁 순매수 수량
            ("은행", ["bank_ntby_qty"]),  # 은행 순매수 수량
            ("보험", ["insu_ntby_qty"]),  # 보험 순매수 수량
            ("종금", ["mrbn_ntby_qty"]),  # 종금 순매수 수량
            ("기타", ["etc_ntby_qty"]),  # 기타 순매수 수량
        ]
        
        for inv_type, keys in candidate_maps:
            val = _pick_first(r0, keys)
            qty = _to_int_like(val)
            if qty is not None and qty != 0:  # 0이 아닌 값만 저장
                entries.append((inv_type, qty))
                print(f"  ✅ [{inv_type}] 순매수 수량: {qty:,}주")

        if entries:
            print(f"📊 [추출 완료] 총 {len(entries)}개 투자자 유형 추출")
            return entries
        else:
            print(f"⚠️ [추출 실패] 투자자별 순매수 수량을 찾지 못함")
            print(f"   row의 키들: {list(r0.keys())[:20]}...")  # 처음 20개만 출력

    return entries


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


def db_upsert_trade_daily(stock_code: str, trade_date_yyyymmdd: str, entries: list[tuple[str, int]]):
    """TB_TRADE_DAILY(stock_code, trade_date, investor_type, net_buy_qty) upsert"""
    if not entries:
        print("⚠️ [DB 저장] 저장할 entries가 없음 (스킵)")
        return

    trade_date = _yyyymmdd_to_date_str(trade_date_yyyymmdd)
    print(f"🧾 [DB 저장] trade_date={trade_date} entries={len(entries)}개 upsert 시작")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # FK(TB_STOCK) 존재 확인
            cur.execute("SELECT 1 FROM TB_STOCK WHERE stock_code=%s LIMIT 1", (stock_code,))
            exists = cur.fetchone() is not None
            if not exists:
                print(f"⚠️ [DB 저장] TB_STOCK에 stock_code={stock_code} 없음. (FK 위반 가능)")
                print("   - 먼저 TB_STOCK에 종목을 넣거나, 저장 로직에서 더미 insert를 허용해야 함")
                # 여기서는 안전하게 스킵
                return

            sql = """
                INSERT INTO TB_TRADE_DAILY (stock_code, trade_date, investor_type, net_buy_qty)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    net_buy_qty = VALUES(net_buy_qty)
            """
            params = [(stock_code, trade_date, inv_type, qty) for inv_type, qty in entries]
            cur.executemany(sql, params)
        conn.commit()
        print(f"✅ [DB 저장] TB_TRADE_DAILY upsert 완료: {len(entries)}건")
    except Exception as e:
        conn.rollback()
        print(f"❌ [DB 저장] 실패(rollback): {e}")
        raise
    finally:
        conn.close()


def get_date_range(start_date_yyyymmdd: str, end_date_yyyymmdd: str) -> List[str]:
    """시작일부터 종료일까지의 모든 날짜를 YYYYMMDD 리스트로 반환 (거래일만)"""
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

def get_max_trade_date() -> Optional[str]:
    """TB_TRADE_DAILY의 마지막 수집일 (YYYYMMDD) 반환"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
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
            print("♻️ [토큰] 캐시된 토큰 재사용")
            return _cached_token
        else:
            print("⏰ [토큰] 캐시된 토큰 만료, 새로 발급")
    
    print("🔑 [토큰 발급] 접근 토큰 발급 요청 시작...")
    url = f"{BASE_URL}/oauth2/tokenP"
    print(f"📡 [토큰 발급] 요청 URL: {url}")
    
    payload = {
        "grant_type": "client_credentials",
        "appkey": APPKEY,
        "appsecret": APPSECRET,
    }
    headers = {"content-type": "application/json; charset=utf-8"}

    print("⏳ [토큰 발급] 토큰 발급 요청 중...")
    
    try:
        r = requests.post(url, headers=headers, data=json.dumps(payload), timeout=20)
        
        # 403 에러 처리
        if r.status_code == 403:
            error_msg = f"403 Forbidden: API 키가 잘못되었거나 권한이 없습니다. KIS_APPKEY / KIS_APPSECRET 확인 필요"
            print(f"❌ [토큰 발급] {error_msg}")
            print(f"   응답 내용: {r.text}")
            raise RuntimeError(error_msg)
        
        r.raise_for_status()
        data = r.json()

        token = data.get("access_token")
        if not token:
            print("❌ [토큰 발급] 토큰 발급 실패:", data)
            raise RuntimeError(f"토큰 발급 실패: {data}")
        
        # 토큰 캐싱 (만료 시간: 23시간 후로 설정, 실제로는 API 응답의 expires_in 사용 가능)
        _cached_token = token
        _token_expires_at = datetime.now() + timedelta(hours=23)  # 안전하게 23시간
        
        print("✅ [토큰 발급] 토큰 발급 성공! (캐시됨)")
        return token
    
    except requests.exceptions.RequestException as e:
        print(f"❌ [토큰 발급] 네트워크 에러: {e}")
        raise

def find_first_list_in_json(obj):
    """응답 JSON에서 '리스트(배열)' 형태의 데이터 중 첫 번째를 찾아 반환"""
    print("🔍 [데이터 파싱] 리스트 형태 데이터 찾는 중...")
    if isinstance(obj, list):
        print(f"✅ [데이터 파싱] 리스트 발견! 길이: {len(obj)}")
        return obj
    if isinstance(obj, dict):
        print(f"📋 [데이터 파싱] 딕셔너리에서 리스트 검색 중... (키 개수: {len(obj.keys())})")
        for k, v in obj.items():
            found = find_first_list_in_json(v)
            if isinstance(found, list) and len(found) > 0:
                print(f"✅ [데이터 파싱] '{k}' 키에서 리스트 발견! 길이: {len(found)}")
                return found
    print("⚠️ [데이터 파싱] 리스트를 찾지 못함")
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
    print(f"📊 [KIS API 호출] 종목코드: {stock_code}, 날짜: {date_yyyymmdd}, 시장구분: {market_div}")
    
    token = get_access_token()
    url = f"{BASE_URL}/uapi/domestic-stock/v1/quotations/investor-trade-by-stock-daily"
    print(f"🌐 [KIS API 호출] 요청 URL: {url}")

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
    print(f"📝 [KIS API 호출] 요청 파라미터: {params}")

    print("⏳ [KIS API 호출] KIS API 요청 중...")
    r = requests.get(url, headers=headers, params=params, timeout=20)
    
    # 401/403 에러 처리 (토큰 만료 또는 권한 없음)
    if r.status_code == 401 or r.status_code == 403:
        print(f"⚠️ [KIS API 호출] {r.status_code} 에러 발생, 토큰 재발급 시도...")
        # 토큰 강제 갱신
        token = get_access_token(force_refresh=True)
        headers["authorization"] = f"Bearer {token}"
        # 재시도
        print("🔄 [KIS API 호출] 재시도 중...")
        r = requests.get(url, headers=headers, params=params, timeout=20)
        r.raise_for_status()
    else:
        r.raise_for_status()
    
    print(f"✅ [KIS API 호출] 응답 받음! HTTP 상태: {r.status_code}")
    
    result = r.json()
    print("📥 [KIS API 호출] JSON 파싱 완료")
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
    - start_date: 시작일 (YYYYMMDD 형식)
    - end_date: 종료일 (YYYYMMDD 형식)
    - skip_existing: 이미 DB에 있는 데이터는 스킵할지 여부
    - delay_seconds: 각 종목 처리 후 대기 시간(초)
    """
    """
    DB 상태를 기준으로 자동 수집 기간 결정
    1) TB_TRADE_DAILY 비어있으면: 최근 365일
    2) 이미 데이터 있으면: MAX(trade_date)+1 ~ 어제
    """
    now = datetime.now()
    yesterday = now - timedelta(days=1)
    # 21시 이후면 오늘까지, 아니면 어제까지만
    auto_end_dt = now if now.hour >= 21 else yesterday

    # 자동 기간 계산 (start_date/end_date가 없을 때만)
    if not start_date or not end_date:
        max_date = get_max_trade_date()
        if not max_date:
            # 첫 실행: 최근 365일
            start_date = (auto_end_dt - timedelta(days=365)).strftime("%Y%m%d")
            end_date = auto_end_dt.strftime("%Y%m%d")
        else:
            # 이후 실행: max_date + 1 ~ (오늘 21시 이후면 오늘, 아니면 어제)
            max_dt = datetime.strptime(max_date, "%Y%m%d")
            start_date = (max_dt + timedelta(days=1)).strftime("%Y%m%d")
            end_date = auto_end_dt.strftime("%Y%m%d")

    # 수집할 기간이 없으면 종료
    if start_date > end_date:
        print("✅ [배치 작업] 수집할 데이터가 없습니다.")
        return {
            "success": True,
            "message": "수집할 데이터 없음",
            "stats": {
                "total_stocks": 0,
                "total_dates": 0,
                "processed_stocks": 0,
                "processed_dates": 0,
                "skipped_dates": 0,
                "saved_entries": 0,
                "errors": []
            }
        }

    print("\n" + "="*60)
    print(f"🚀 [배치 작업] 데이터 수집 시작 (자동 날짜 설정)")
    print(f"📅 [기간] {start_date} ~ {end_date}")
    print(f"⏱️ [속도] 대기 시간: {delay_seconds}초")
    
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
        print("📋 [배치 작업] 코스피 종목 코드 목록 조회 중...")
        stock_codes = get_kospi_stock_codes()
        print(f"✅ [배치 작업] 총 {len(stock_codes)}개 종목 발견")
        
        # 날짜 범위 생성
        date_list = get_date_range(start_date, end_date)
        print(f"📅 [배치 작업] 거래일 {len(date_list)}일")
        
        # 통계
        stats = {
            "total_stocks": len(stock_codes),
            "total_dates": len(date_list),
            "processed_stocks": 0,
            "processed_dates": 0,
            "skipped_dates": 0,
            "saved_entries": 0,
            "errors": []
        }
        
        # 각 종목 처리
        for idx, stock_code in enumerate(stock_codes, 1):
            print(f"\n📊 [배치 작업] [{idx}/{len(stock_codes)}] 종목: {stock_code}")
            
            for date_yyyymmdd in date_list:
                try:
                    # 중복 체크
                    if skip_existing and db_check_exists_trade_daily(stock_code, date_yyyymmdd):
                        stats["skipped_dates"] += 1
                        continue
                    
                    # API 호출
                    print(f"  📡 [{date_yyyymmdd}] API 호출 중...")
                    data = fetch_investor_trade_by_stock_daily(
                        stock_code=stock_code,
                        date_yyyymmdd=date_yyyymmdd
                    )
                    
                    # 데이터 파싱
                    rows = find_first_list_in_json(data)
                    if not rows:
                        print(f"  ⚠️ [{date_yyyymmdd}] 데이터 없음")
                        continue
                    
                    # 투자자별 데이터 추출
                    entries = extract_trade_entries(rows)
                    if not entries:
                        print(f"  ⚠️ [{date_yyyymmdd}] 추출된 entries 없음")
                        continue
                    
                    # DB 저장
                    db_upsert_trade_daily(stock_code, date_yyyymmdd, entries)
                    stats["saved_entries"] += len(entries)
                    stats["processed_dates"] += 1
                    print(f"  ✅ [{date_yyyymmdd}] 저장 완료: {len(entries)}건")
                    
                except Exception as e:
                    error_msg = f"{stock_code}/{date_yyyymmdd}: {str(e)}"
                    stats["errors"].append(error_msg)
                    print(f"  ❌ [{date_yyyymmdd}] 에러: {e}")
                    
                    # 403 에러인 경우 토큰 강제 갱신 시도
                    if "403" in str(e) or "Forbidden" in str(e):
                        print(f"  🔄 [{date_yyyymmdd}] 403 에러 발생, 토큰 강제 갱신 시도...")
                        try:
                            get_access_token(force_refresh=True)
                        except Exception as token_err:
                            print(f"  ⚠️ [{date_yyyymmdd}] 토큰 갱신 실패: {token_err}")
                            print(f"  ⚠️ [{date_yyyymmdd}] API 키 확인 필요: KIS_APPKEY / KIS_APPSECRET")
                    
                    # 에러 발생해도 다음 날짜로 계속 진행
                    continue
            
            stats["processed_stocks"] += 1
            
            # 마지막 종목이 아니면 대기
            if idx < len(stock_codes):
                print(f"  ⏸️ [{delay_seconds}초 대기 중...]")
                time.sleep(delay_seconds)
        
        print("\n" + "="*60)
        print("✅ [배치 작업] 완료!")
        print(f"📊 [배치 작업] 통계:")
        print(f"   - 처리된 종목: {stats['processed_stocks']}/{stats['total_stocks']}")
        print(f"   - 처리된 날짜: {stats['processed_dates']}일")
        print(f"   - 스킵된 날짜: {stats['skipped_dates']}일")
        print(f"   - 저장된 entries: {stats['saved_entries']}건")
        print(f"   - 에러: {len(stats['errors'])}건")
        print("="*60 + "\n")
        
        return {
            "success": True,
            "message": "배치 작업 완료",
            "stats": stats
        }
    
    except Exception as e:
        print(f"❌ [배치 작업] 에러 발생: {str(e)}")
        print("="*60 + "\n")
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
    print("\n" + "="*60)
    print("🚀 [요청 수신] /api/investor-trade 엔드포인트 호출됨")
    print(f"📋 [요청 파라미터] 종목코드: {stock_code}, 날짜: {date_yyyymmdd}, limit: {limit}")
    
    try:
        if not APPKEY or not APPSECRET:
            print("❌ [에러] KIS_APPKEY / KIS_APPSECRET가 설정되지 않음")
            raise HTTPException(
                status_code=500,
                detail="KIS_APPKEY / KIS_APPSECRET 를 .env에 설정하세요."
            )
        
        # 날짜가 없으면 어제 날짜 사용
        if not date_yyyymmdd:
            date_yyyymmdd = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
            print(f"📅 [날짜 설정] 날짜가 지정되지 않아 어제 날짜 사용: {date_yyyymmdd}")
        
        # API 호출
        print("🔄 [처리 시작] KIS API 호출 시작...")
        data = fetch_investor_trade_by_stock_daily(
            stock_code=stock_code,
            date_yyyymmdd=date_yyyymmdd
        )
        
        # 리스트 데이터 찾기
        rows = find_first_list_in_json(data)
        
        if not rows:
            print("⚠️ [결과] 리스트 형태의 데이터를 찾을 수 없음")
            return {
                "success": False,
                "message": "리스트 형태의 데이터를 찾을 수 없습니다.",
                "raw_data": data
            }
        
        # limit 개수만큼만 반환 (최대 5개)
        limited_rows = rows[:min(limit, 5)]
        print(f"✂️ [데이터 제한] 전체 {len(rows)}개 중 {len(limited_rows)}개만 반환")
        
        # 실제 응답 구조 확인용 로그 (디버깅)
        if limited_rows and len(limited_rows) > 0:
            print(f"🔍 [응답 구조 확인] 첫 번째 row의 키들: {list(limited_rows[0].keys()) if isinstance(limited_rows[0], dict) else 'N/A'}")
            print(f"📋 [응답 구조 확인] 첫 번째 row 샘플:")
            print(json.dumps(limited_rows[0], ensure_ascii=False, indent=2) if isinstance(limited_rows[0], dict) else str(limited_rows[0]))

        # DB 저장 (필요한 값만 추려서 저장)
        print("🧪 [DB] 연결 확인(ping) 시도...")
        if ping_db():
            entries = extract_trade_entries(limited_rows)
            print(f"🧩 [DB 저장] 추출된 entries: {entries}")
            try:
                db_upsert_trade_daily(stock_code=stock_code, trade_date_yyyymmdd=date_yyyymmdd, entries=entries)
            except Exception as e:
                # 저장 실패해도 조회 응답은 그대로 반환
                print(f"⚠️ [DB 저장] 저장 실패(응답은 반환): {e}")
        else:
            print("⚠️ [DB] ping 실패로 인해 저장 스킵")
        
        result = {
            "success": True,
            "total_count": len(rows),
            "returned_count": len(limited_rows),
            "data": limited_rows
        }
        
        print("✅ [완료] 요청 처리 완료! 응답 반환")
        print("="*60 + "\n")
        return result
    
    except Exception as e:
        print(f"❌ [에러 발생] {str(e)}")
        print("="*60 + "\n")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

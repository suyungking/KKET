import os
from dotenv import load_dotenv
import pymysql

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_VERBOSE = os.getenv("DB_VERBOSE", "0").strip().lower() in ("1", "true", "yes", "y", "on")


def get_connection() -> pymysql.connections.Connection:
    if not DB_NAME or not DB_USER or not DB_PASS:
        raise RuntimeError("DB 설정이 없습니다(.env): DB_NAME / DB_USER / DB_PASS")

    if DB_VERBOSE:
        print(f"🗄️ [DB] 연결 시도: host={DB_HOST} port={DB_PORT} db={DB_NAME} user={DB_USER}")
    conn = pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        charset="utf8mb4",
        autocommit=False,
    )
    return conn


def ping_db() -> bool:
    """DB 연결이 되는지 확인(간단 ping)"""
    try:
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
            if DB_VERBOSE:
                print("✅ [DB] ping 성공 (SELECT 1)")
            return True
        finally:
            conn.close()
    except Exception as e:
        print(f"❌ [DB] ping 실패: {e}")
        return False

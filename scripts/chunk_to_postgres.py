"""Cắt 146 trang đã crawl thành các đoạn (chunk) chồng lấn và lưu vào PostgreSQL (bảng `chunks`).

Yêu cầu của GVHD: mỗi đoạn 600 từ, 2 đoạn liền nhau chồng 100 từ
(vd trang 1.000 từ -> đoạn 1 = từ 1-600, đoạn 2 = từ 501-1.000).
- "Từ" = cụm ký tự cách nhau bởi khoảng trắng (tiếng Việt: mỗi âm tiết là 1 từ).
- content giữ nguyên văn bản gốc (cả xuống dòng, dòng bảng "a | b"), chỉ cắt theo vị trí từ.
- Chạy lại nhiều lần không bị trùng: xóa hết bảng rồi nạp lại trong 1 transaction.

Kết nối: DATABASE_URL trong file .env (xem .env.example). Database chưa có thì tự tạo.
Chạy: python scripts/chunk_to_postgres.py
"""
import re
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from crawl_airline_pages import OUT, ROOT  # noqa: E402
import json  # noqa: E402

SIZE, OVERLAP = 600, 100
STEP = SIZE - OVERLAP


def chunk(text):
    """[(chunk_index, start_word, end_word, content)] - start/end đếm từ 1, gồm cả 2 đầu."""
    spans = [m.span() for m in re.finditer(r"\S+", text)]
    out, s = [], 0
    while s == 0 or s + OVERLAP < len(spans):  # đoạn mới phải có ít nhất 1 từ ngoài phần chồng
        e = min(s + SIZE, len(spans))
        out.append((len(out) + 1, s + 1, e, text[spans[s][0]:spans[e - 1][1]] if spans else ""))
        s += STEP
    return out


def self_check():
    words = [f"w{i}" for i in range(1, 1001)]
    c = chunk(" ".join(words))
    assert [(i, a, b) for i, a, b, _ in c] == [(1, 1, 600), (2, 501, 1000)], c  # đúng ví dụ của thầy
    assert len(chunk(" ".join(words[:600]))) == 1 and len(chunk("")) == 1
    for n in (1, 599, 601, 1100, 1101, 5432):  # ghép các đoạn (bỏ phần chồng) phải ra đúng văn bản gốc
        ws = words[:n] if n <= 1000 else [f"w{i}" for i in range(n)]
        parts = chunk("\n".join(ws))
        rebuilt = parts[0][3].split() + [w for p in parts[1:] for w in p[3].split()[OVERLAP:]]
        assert rebuilt == ws, n
        assert all(len(p[3].split()) <= SIZE for p in parts), n


def database_url():
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("DATABASE_URL="):
            return line.split("=", 1)[1].strip()
    sys.exit("Thiếu DATABASE_URL trong .env (xem .env.example)")


def ensure_database(url):
    base, dbname = url.rsplit("/", 1)
    with psycopg.connect(f"{base}/postgres", autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,)).fetchone():
            conn.execute(f'CREATE DATABASE "{dbname}"')
            print(f"Đã tạo database {dbname}")


DDL = """
CREATE TABLE IF NOT EXISTS chunks (
    chunk_id      text PRIMARY KEY,          -- <doc_id>_C001
    doc_id        text NOT NULL,             -- khớp data/raw/crawled/sources.csv
    airline       text NOT NULL,
    category      text NOT NULL,
    title         text NOT NULL,
    source_url    text NOT NULL,
    captured_date date NOT NULL,
    chunk_index   int  NOT NULL,
    start_word    int  NOT NULL,             -- vị trí từ trong trang gốc (đếm từ 1)
    end_word      int  NOT NULL,
    word_count    int  NOT NULL,
    content       text NOT NULL,
    UNIQUE (doc_id, chunk_index)
);
"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    self_check()
    manifest = json.loads((OUT / "crawl_manifest.json").read_text(encoding="utf-8"))
    rows = []
    for d in manifest["docs"]:
        text = (ROOT / d["local_file"]).read_text(encoding="utf-8")
        for i, a, b, content in chunk(text):
            rows.append((f"{d['doc_id']}_C{i:03d}", d["doc_id"], d["airline"], d["category"], d["title"],
                         d["source_url"], manifest["captured_date"], i, a, b, b - a + 1, content))

    url = database_url()
    ensure_database(url)
    with psycopg.connect(url) as conn:  # 1 transaction: lỗi giữa chừng thì không mất dữ liệu cũ
        conn.execute(DDL)
        conn.execute("TRUNCATE chunks")
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO chunks VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
        stats = conn.execute("""SELECT airline, count(DISTINCT doc_id), count(*), max(chunk_index)
                                FROM chunks GROUP BY airline ORDER BY airline""").fetchall()
    assert sum(s[2] for s in stats) == len(rows)
    print(f"Đã nạp {len(rows)} chunk từ {len(manifest['docs'])} trang (mỗi đoạn {SIZE} từ, chồng {OVERLAP} từ):")
    for airline, docs, n, longest in stats:
        print(f"  {airline}: {docs} trang -> {n} chunk (trang dài nhất: {longest} chunk)")


if __name__ == "__main__":
    main()

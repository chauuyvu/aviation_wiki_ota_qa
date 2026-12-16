"""Checklist 3.1 items 5-6: 100 FAQ thật (50 Vietjet + 50 Sun PhuQuoc) -> data/raw/faq/faq_{vietjet,sunphuquoc}.csv

Không tự đặt câu hỏi: mọi `question` và `official_answer` được trích NGUYÊN VĂN từ trang đã crawl:
  - Vietjet: các cặp "Hỏi:/Đáp:" trong VJ_CRAWL_032..048 (trang /vi/faq).
  - Sun PhuQuoc: (a) mục FAQ hiển thị + tab ẩn trong SPA_CRAWL_066/067/068 (support-center/faqs),
                 (b) khối JSON-LD FAQPage do hãng nhúng trong các trang dịch vụ SPA_CRAWL_012..020.
Script chỉ chọn câu (SELECT) và gắn nhãn category / fare_class_hint / tier_hint / related_record_ids bằng tay.
Chỉ thay khoảng trắng (gộp dòng) - chữ giữ nguyên; self-check bên dưới đối chiếu lại với nguồn.
"""
import csv
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from crawl_airline_pages import OUT, ROOT  # noqa: E402

FAQ_DIR = ROOT / "data" / "raw" / "faq"
POL = ROOT / "data" / "raw" / "policies"
MANIFEST = json.loads((OUT / "crawl_manifest.json").read_text(encoding="utf-8"))
DOCS = {d["doc_id"]: d for d in MANIFEST["docs"]}
CAPTURED = MANIFEST["captured_date"]
HEADER = (FAQ_DIR / "faq_template.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
DOMAINS = {"carry_on_baggage", "checked_baggage", "ticket_refund", "ticket_change", "checkin_policy", "special_rules"}


def flat(s):
    return re.sub(r"\s+", " ", s).strip()


def path(doc_id, ext):
    d = DOCS[doc_id]
    sub = "vietjet" if d["airline"] == "vietjet_air" else "sun_phuquoc"
    return OUT / sub / (Path(d["local_file"]).stem + ext)


def vj_pairs(doc_id):
    text = path(doc_id, ".txt").read_text(encoding="utf-8")
    return [(flat(q), flat(a)) for q, a in
            re.findall(r"^Hỏi:(.*?)\nĐáp:(.*?)(?=\n\s*\nHỏi:|\Z)", text, re.S | re.M)]


def spa_faq_page_pairs(doc_id):
    """Trang support-center/faqs: phần hiển thị (câu hỏi = dòng kết thúc '?') + tab ẩn (tên tab = câu hỏi)."""
    text = path(doc_id, ".txt").read_text(encoding="utf-8")
    visible, _, tabs = text.partition("\n[Tab ẩn: ")
    pairs, q, buf = [], None, []
    for line in visible.splitlines():
        if line.strip().endswith("?"):
            if q:
                pairs.append((q, flat(" ".join(buf))))
            q, buf = flat(line), []
        elif q:
            buf.append(line)
    if q:
        pairs.append((q, flat(" ".join(buf))))
    if tabs:
        for block in ("[Tab ẩn: " + tabs).split("\n\n[Tab ẩn: "):
            head, _, body = block.removeprefix("[Tab ẩn: ").partition("]\n")
            pairs.append((flat(head.split(" > ")[-1]), flat(body)))
    return pairs


def spa_jsonld_pairs(doc_id):
    h = path(doc_id, ".html").read_text(encoding="utf-8")
    out = []
    for s in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', h, re.S):
        for o in (lambda j: j if isinstance(j, list) else [j])(json.loads(s)):
            if o.get("@type") == "FAQPage":
                out += [(flat(html.unescape(e["name"])), flat(html.unescape(e["acceptedAnswer"]["text"])))
                        for e in o["mainEntity"]]
    return out


def pool():
    p = {}
    for d in DOCS.values():
        n = int(d["doc_id"].rsplit("_", 1)[1])
        if d["airline"] == "vietjet_air" and d["category"] == "faq":
            pairs = vj_pairs(d["doc_id"])
        elif d["airline"] != "vietjet_air" and 66 <= n <= 68:
            pairs = spa_faq_page_pairs(d["doc_id"])
        elif d["airline"] != "vietjet_air" and 12 <= n <= 20:
            pairs = spa_jsonld_pairs(d["doc_id"])
        else:
            continue
        for i, qa in enumerate(pairs, 1):
            p[(d["doc_id"], i)] = qa
    return p


C, K, R, S = "carry_on_baggage", "checked_baggage", "ticket_refund", "special_rules"
CH, CI = "ticket_change", "checkin_policy"
T1, T2 = "Tier 1", "Tier 2"  # Tier 2 = câu nhiều điều kiện / văn nói; Tier 3 (bẫy thời gian, so sánh chéo) để C1 bổ sung
G = "general"

# (doc_id, số thứ tự cặp hỏi-đáp trong trang, category, fare_class_hint, tier, related_record_ids)
# Bỏ qua có chủ đích: bảo hiểm, hóa đơn GTGT, quyền riêng tư, ngoại tệ, đại lý/liên hệ, câu mà đáp án
# trên FAQ đã lỗi thời so với trang chính sách (vd VJ_CRAWL_039#7 "chưa có dịch vụ thú nuôi" trong khi đã có Sky Pet;
# VJ_CRAWL_040#18 "có mặt ở cửa ra 30 phút" trong khi trang chính sách ghi 40-50 phút).
VJ_PICK = [
    ("VJ_CRAWL_032", 2, CH, G, T2, ""),
    ("VJ_CRAWL_032", 3, R, G, T2, "VJ_REFUND_ECO_ALL_LT7H_001;VJ_CHANGE_ECO_ALL_001"),
    ("VJ_CRAWL_032", 4, R, G, T2, "VJ_REFUND_GEN_DOM_001;VJ_CHANGE_GEN_ALL_001"),
    ("VJ_CRAWL_032", 5, S, G, T1, "VJ_SPECIAL_GEN_ALL_002"),
    ("VJ_CRAWL_032", 7, S, G, T1, ""),
    ("VJ_CRAWL_032", 10, S, G, T1, "VJ_SPECIAL_GEN_ALL_002;VJ_SPECIAL_GEN_ALL_008"),
    ("VJ_CRAWL_032", 11, K, G, T1, "VJ_CHECKED_SBOSS_ALL_LT7H_001;VJ_CHECKED_ECO_ALL_001"),
    ("VJ_CRAWL_032", 12, S, G, T1, "VJ_SPECIAL_GEN_DOM_001"),
    ("VJ_CRAWL_033", 4, S, G, T1, ""),
    ("VJ_CRAWL_033", 8, S, G, T1, ""),
    ("VJ_CRAWL_033", 11, CH, G, T1, "VJ_CHANGE_GEN_ALL_001"),
    ("VJ_CRAWL_036", 2, S, G, T1, "VJ_SPECIAL_GEN_ALL_013"),
    ("VJ_CRAWL_036", 3, R, G, T1, "VJ_REFUND_GEN_ALL_001;VJ_CHANGE_GEN_ALL_002"),
    ("VJ_CRAWL_037", 1, S, G, T1, "VJ_SPECIAL_GEN_ALL_009"),
    ("VJ_CRAWL_037", 2, S, G, T1, "VJ_SPECIAL_GEN_ALL_006"),
    ("VJ_CRAWL_037", 3, S, G, T1, "VJ_SPECIAL_GEN_ALL_008"),
    ("VJ_CRAWL_037", 4, S, G, T1, "VJ_SPECIAL_GEN_ALL_005"),
    ("VJ_CRAWL_037", 5, S, G, T1, "VJ_SPECIAL_GEN_ALL_012"),
    ("VJ_CRAWL_037", 6, S, G, T1, "VJ_SPECIAL_GEN_ALL_005"),
    ("VJ_CRAWL_037", 7, S, G, T1, "VJ_SPECIAL_GEN_ALL_008"),
    ("VJ_CRAWL_037", 8, S, G, T1, ""),
    ("VJ_CRAWL_038", 4, CI, "skyboss", T2, "VJ_CHECKIN_SBOSS_ALL_001"),
    ("VJ_CRAWL_038", 5, S, "skyboss", T1, "VJ_SPECIAL_SBOSS_ALL_001"),
    ("VJ_CRAWL_038", 6, S, "skyboss", T2, "VJ_SPECIAL_GEN_INT_003"),
    ("VJ_CRAWL_038", 9, S, "skyboss_business", T1, "VJ_SPECIAL_BUS_ALL_LT7H_001;VJ_SPECIAL_BUS_INT_GE7H_001"),
    ("VJ_CRAWL_039", 1, S, G, T1, "VJ_SPECIAL_ECO_ALL_001;VJ_SPECIAL_SBOSS_ALL_001"),
    ("VJ_CRAWL_039", 3, S, G, T1, ""),
    ("VJ_CRAWL_039", 6, K, G, T1, "VJ_CHECKED_GEN_ALL_003"),
    ("VJ_CRAWL_040", 3, CI, G, T2, "VJ_CHECKIN_GEN_ALL_002"),
    ("VJ_CRAWL_040", 5, CI, G, T1, "VJ_CHECKIN_GEN_ALL_002"),
    ("VJ_CRAWL_040", 6, CI, G, T1, "VJ_CHECKIN_GEN_ALL_002"),
    ("VJ_CRAWL_040", 7, CI, G, T2, "VJ_CHECKIN_GEN_ALL_002"),
    ("VJ_CRAWL_040", 12, CI, G, T1, "VJ_CHECKIN_GEN_DOM_003"),
    ("VJ_CRAWL_040", 14, CI, G, T2, "VJ_CHECKIN_GEN_DOM_003"),
    ("VJ_CRAWL_040", 15, CI, G, T1, "VJ_CHECKIN_GEN_DOM_002;VJ_CHECKIN_GEN_INT_001"),
    ("VJ_CRAWL_040", 16, CI, G, T1, ""),
    ("VJ_CRAWL_040", 20, CI, G, T1, ""),
    ("VJ_CRAWL_040", 24, CI, G, T1, ""),
    ("VJ_CRAWL_041", 2, C, G, T1, "VJ_CARRYON_GEN_ALL_001;VJ_CARRYON_ECO_ALL_001"),
    ("VJ_CRAWL_041", 4, C, G, T1, ""),
    ("VJ_CRAWL_041", 5, C, G, T2, "VJ_CARRYON_GEN_INT_002"),
    ("VJ_CRAWL_041", 6, K, G, T1, ""),
    ("VJ_CRAWL_041", 7, K, G, T1, "VJ_SPECIAL_GEN_ALL_003"),
    ("VJ_CRAWL_041", 9, C, G, T1, ""),
    ("VJ_CRAWL_042", 2, S, G, T1, ""),
    ("VJ_CRAWL_042", 8, K, G, T1, "VJ_CHECKED_GEN_DOM_001"),
    ("VJ_CRAWL_042", 9, K, G, T2, "VJ_CHECKED_GEN_DOM_001"),
    ("VJ_CRAWL_042", 13, S, G, T1, "VJ_SPECIAL_GEN_DOM_002"),
    ("VJ_CRAWL_043", 2, CI, G, T1, "VJ_CHECKIN_GEN_INT_CONNECTING_001"),
    ("VJ_CRAWL_043", 11, K, G, T2, ""),
]

SPA_PICK = [
    ("SPA_CRAWL_066", 1, C, G, T1, ""),
    ("SPA_CRAWL_066", 2, C, G, T1, ""),
    ("SPA_CRAWL_066", 3, K, G, T1, ""),
    ("SPA_CRAWL_066", 4, K, G, T2, ""),
    ("SPA_CRAWL_066", 5, K, G, T1, "SPA_CHECKED_GEN_DOM_001;SPA_CHECKED_GEN_INT_002;SPA_CHECKED_GEN_DOM_002"),
    ("SPA_CRAWL_066", 7, CI, G, T1, ""),
    ("SPA_CRAWL_066", 8, CI, G, T2, ""),
    ("SPA_CRAWL_066", 9, CI, G, T2, ""),
    ("SPA_CRAWL_066", 10, CI, G, T1, ""),
    ("SPA_CRAWL_066", 12, CI, G, T1, ""),
    ("SPA_CRAWL_066", 13, CI, G, T1, ""),
    ("SPA_CRAWL_066", 15, CI, G, T2, "SPA_CHECKIN_GEN_ALL_002;SPA_CHECKIN_GEN_DOM_001;SPA_CHECKIN_GEN_INT_001"),
    ("SPA_CRAWL_066", 17, CI, G, T1, ""),
    ("SPA_CRAWL_067", 1, K, G, T1, ""),
    ("SPA_CRAWL_067", 2, K, G, T2, "SPA_CHECKED_GEN_DOM_001;SPA_CHECKED_GEN_INT_002"),
    ("SPA_CRAWL_067", 3, K, G, T1, ""),
    ("SPA_CRAWL_068", 1, S, G, T2, ""),
    ("SPA_CRAWL_068", 22, S, G, T1, ""),
    ("SPA_CRAWL_068", 23, S, G, T1, ""),
    ("SPA_CRAWL_068", 24, S, G, T1, ""),
    ("SPA_CRAWL_068", 25, S, G, T1, "SPA_SPECIAL_GEN_DOM_001"),
    ("SPA_CRAWL_012", 1, S, G, T1, ""),
    ("SPA_CRAWL_012", 2, S, G, T2, ""),
    ("SPA_CRAWL_012", 3, S, G, T1, "SPA_SPECIAL_GEN_DOM_002;SPA_SPECIAL_GEN_INT_001"),
    ("SPA_CRAWL_012", 4, CH, G, T2, ""),
    ("SPA_CRAWL_012", 5, R, G, T1, ""),
    ("SPA_CRAWL_014", 1, K, G, T1, "SPA_CHECKED_GEN_DOM_001;SPA_CHECKED_GEN_INT_002"),
    ("SPA_CRAWL_014", 3, R, G, T1, ""),
    ("SPA_CRAWL_014", 4, K, G, T1, "SPA_CHECKED_GEN_DOM_001;SPA_CHECKED_GEN_INT_002"),
    ("SPA_CRAWL_014", 5, CH, G, T2, ""),
    ("SPA_CRAWL_014", 6, K, G, T1, "SPA_CHECKED_GEN_DOM_002"),
    ("SPA_CRAWL_015", 1, S, G, T1, "SPA_SPECIAL_GEN_DOM_003"),
    ("SPA_CRAWL_015", 2, S, G, T1, ""),
    ("SPA_CRAWL_015", 3, S, G, T1, ""),
    ("SPA_CRAWL_015", 5, S, G, T2, "SPA_SPECIAL_GEN_DOM_003"),
    ("SPA_CRAWL_016", 1, S, G, T1, ""),
    ("SPA_CRAWL_016", 2, S, G, T1, ""),
    ("SPA_CRAWL_016", 3, S, G, T1, "SPA_SPECIAL_GEN_ALL_001"),
    ("SPA_CRAWL_018", 1, S, G, T1, ""),
    ("SPA_CRAWL_018", 2, CH, G, T2, ""),
    ("SPA_CRAWL_018", 4, S, G, T1, ""),
    ("SPA_CRAWL_019", 1, CI, G, T1, "SPA_CHECKIN_GEN_ALL_001"),
    ("SPA_CRAWL_019", 2, CI, G, T1, "SPA_CHECKIN_GEN_ALL_001"),
    ("SPA_CRAWL_019", 3, CI, G, T1, "SPA_CHECKIN_GEN_ALL_001"),
    ("SPA_CRAWL_019", 4, CI, G, T1, "SPA_CHECKIN_GEN_ALL_001"),
    ("SPA_CRAWL_019", 5, CI, G, T1, "SPA_CHECKIN_GEN_ALL_001"),
    ("SPA_CRAWL_020", 1, S, G, T1, "SPA_SPECIAL_GEN_ALL_001"),
    ("SPA_CRAWL_020", 2, S, G, T1, "SPA_SPECIAL_GEN_ALL_001"),
    ("SPA_CRAWL_020", 3, S, G, T1, "SPA_SPECIAL_GEN_ALL_001"),
    ("SPA_CRAWL_020", 4, S, G, T1, "SPA_SPECIAL_GEN_ALL_001"),
]


def source_text(doc_id):
    """Văn bản nguồn đã làm phẳng, để đối chiếu nguyên văn (JSON-LD: bỏ escape HTML và '\\n')."""
    if doc_id.startswith("SPA") and 12 <= int(doc_id[-3:]) <= 20:
        return flat(html.unescape(path(doc_id, ".html").read_text(encoding="utf-8")).replace("\\n", " "))
    return flat(path(doc_id, ".txt").read_text(encoding="utf-8"))


def build(prefix, picks, record_ids):
    qa, rows = pool(), []
    for n, (doc, i, cat, fare, tier, rel) in enumerate(picks, 1):
        q, a = qa[(doc, i)]
        src = source_text(doc)
        # self-check: câu hỏi/đáp án có thật trong nguồn, đúng dạng câu hỏi, nhãn hợp lệ
        assert q in src and a in src and a, (doc, i)
        assert q.endswith("?"), (doc, i, q)
        assert cat in DOMAINS, (doc, i, cat)
        assert all(r in record_ids for r in filter(None, rel.split(";"))), (doc, i, rel)
        rows.append({"faq_id": f"FAQ_{prefix}_{n:03d}", "airline": DOCS[doc]["airline"], "category": cat,
                     "fare_class_hint": fare, "question": q, "official_answer": a, "related_record_ids": rel,
                     "tier_hint": tier, "source_url": DOCS[doc]["source_url"], "captured_date": CAPTURED})
    assert len(rows) == 50 and len({r["question"] for r in rows}) == 50, prefix
    return rows


def main():
    record_ids = {r["record_id"] for f in ("policies_vietjet", "policies_sunphuquoc")
                  for r in csv.DictReader((POL / f"{f}.csv").open(encoding="utf-8"))}
    for prefix, picks, name in (("VJ", VJ_PICK, "faq_vietjet"), ("SPA", SPA_PICK, "faq_sunphuquoc")):
        rows = build(prefix, picks, record_ids)
        with (FAQ_DIR / f"{name}.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=HEADER)
            w.writeheader()
            w.writerows(rows)
        cats = {c: sum(r["category"] == c for r in rows) for c in sorted(DOMAINS)}
        print(f"{name}.csv: {len(rows)} câu | {cats} | có related: {sum(bool(r['related_record_ids']) for r in rows)}")


if __name__ == "__main__":
    main()

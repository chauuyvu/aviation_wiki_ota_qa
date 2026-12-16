"""Bước 2A-Real (2 mục đầu): crawl trang chính sách chính thức của Vietjet Air & Sun PhuQuoc Airways.

Đầu ra:
  data/raw/crawled/vietjet/*.html|.json + *.txt
  data/raw/crawled/sun_phuquoc/*.html + *.txt
  data/raw/crawled/sources.csv               (nhật ký nguồn theo quy chuẩn PROJECT_WORKFLOW.md 3.3.A)
  data/raw/crawled/crawled_airline_info.xlsx (gộp 2 hãng + giải thích)

Chạy:  python scripts/crawl_airline_pages.py
"""
import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "crawled"
TODAY = date.today().isoformat()
UA = "Mozilla/5.0 (research crawler; aviation_wiki_ota_qa)"
DELAY_S = 1.0  # lịch sự với server: 1 request/giây
MIN_WORDS = 30  # ít hơn = trang chỉ có ảnh/link, không có nội dung chữ để dùng

VJ_API = "https://vietjetcms-api.vietjetair.com/v2/api/v1"
VJ_LANG_VI = "a6ca5a9f-6a9c-4f35-bf1c-c42ea3d62f14"  # từ /api/v1/language
SPA_SITEMAP = "https://www.sunphuquocairways.com/sitemap-vn-vi.xml"

CATEGORY_VI = {
    "fare_rules": "Điều kiện giá vé / hạng vé",
    "fare_class": "Giới thiệu hạng vé / khoang",
    "baggage": "Hành lý",
    "fees": "Phí, lệ phí, thuế",
    "refund_change": "Hoàn / đổi / hủy vé, no-show, sửa tên",
    "checkin": "Làm thủ tục (check-in) / sân bay",
    "travel_documents": "Giấy tờ tùy thân, sức khỏe",
    "special_services": "Dịch vụ đặc biệt (trẻ em, mang thai, khuyết tật, thú cưng...)",
    "ancillary": "Dịch vụ bổ sung (ghế, suất ăn, bảo hiểm...)",
    "lounge": "Phòng chờ",
    "conditions_of_carriage": "Điều lệ vận chuyển",
    "passenger_rights": "Quyền lợi hành khách",
    "payment": "Thanh toán, hóa đơn",
    "connecting": "Nối chuyến / liên danh",
    "contact": "Liên hệ / chăm sóc khách hàng",
    "faq": "Câu hỏi thường gặp (FAQ)",
}

# (post slug trong CMS, category, đường dẫn public trên vietjetair.com) — chọn tay từ menu footer/header & sitemap.
VJ_PAGES = [
    ("dieu-kien-ve-1641466500765", "fare_rules", "quy-dinh-chinh-sach-1791346035165/dieu-kien-ve-1641466500765"),
    ("hang-ve-skyboss-1689909971054", "fare_class", "dich-vu-cao-cap-1689909996583/hang-ve-skyboss-1689909971054"),
    ("hang-ve-thuong-gia---business-1689909772703", "fare_class", "dich-vu-cao-cap-1689909996583/hang-ve-thuong-gia---business-1689909772703"),
    ("deluxe-goi-tron-tien-ích-bay-that-thich-1610350259100", "fare_class", "pages/deluxe-goi-tron-tien-ích-bay-that-thich-1610350259100"),
    ("quy-dinh-hanh-ly-1578483259803", "baggage", "quy-dinh-chinh-sach-1791346035165/quy-dinh-hanh-ly-1578483259803"),
    ("mua-truoc-hanh-ly-1606894306295", "baggage", "dich-vu-khac-1791345621946/mua-truoc-hanh-ly-1606894306295"),
    ("tim-kiem-hanh-ly-1578483293321", "baggage", "chuyen-bay-tot-dep-1791346227410/tim-kiem-hanh-ly-1578483293321"),
    ("quy-dinh-ve-tong-trong-luong-hanh-ly-xach-tay-ap-dung-tu-ngay-01062023-1684146470373", "baggage", "pages/quy-dinh-ve-tong-trong-luong-hanh-ly-xach-tay-ap-dung-tu-ngay-01062023-1684146470373"),
    ("quy-dinh-mang-chat-long-len-may-bay-vietjet-moi-nhat-1679288722372", "baggage", "pages/quy-dinh-mang-chat-long-len-may-bay-vietjet-moi-nhat-1679288722372"),
    ("phi-va-le-phi-1578483039924", "fees", "quy-dinh-chinh-sach-1791346035165/phi-va-le-phi-1578483039924"),
    ("hoan-thue-phi-san-bay-cho-cong-dan-maldives-1796100114970", "fees", "pages/hoan-thue-phi-san-bay-cho-cong-dan-maldives-1796100114970"),
    ("quy-trinh-xu-ly-doi-hoan---huy-ve-1754655807306", "refund_change", "pages/quy-trinh-xu-ly-doi-hoan---huy-ve-1754655807306"),
    ("huong-dan-lam-thu-tuc-1791347770914", "checkin", "chuyen-bay-tot-dep-1791346227410/huong-dan-lam-thu-tuc-1791347770914"),
    ("san-bay-va-nha-ga-vietjet-dang-khai-thac-1794195719201", "checkin", "chuyen-bay-tot-dep-1791346227410/san-bay-va-nha-ga-vietjet-dang-khai-thac-1794195719201"),
    ("giay-to-tuy-than-1578483122906", "travel_documents", "quy-dinh-chinh-sach-1791346035165/giay-to-tuy-than-1578483122906"),
    ("dich-vu-dac-biet-1601999003316", "special_services", "pages/dich-vu-dac-biet-1601999003316"),
    ("sky-pet---thu-cung-oi-bay-thoi-1717385172883", "special_services", "pages/sky-pet---thu-cung-oi-bay-thoi-1717385172883"),
    ("sky-kids---tre-tu-tin-bay-mot-minh-1717385418700", "special_services", "pages/sky-kids---tre-tu-tin-bay-mot-minh-1717385418700"),
    ("ho-tro-bay-cung-ban-1791424335312", "special_services", "dich-vu-khac-1791345621946/ho-tro-bay-cung-ban-1791424335312"),
    ("chinh-sach-uu-dai-cho-nguoi-lon-tuoi-nguoi-khuyet-tat-1765961225488", "special_services", "quy-dinh-chinh-sach-1791346035165/chinh-sach-uu-dai-cho-nguoi-lon-tuoi-nguoi-khuyet-tat-1765961225488"),
    ("chon-cho-ngoi-uu-tien-1597291802312", "ancillary", "dich-vu-khac-1791345621946/chon-cho-ngoi-uu-tien-1597291802312"),
    ("mua-them-cho-ngoi-ben-canh-1755512668882", "ancillary", "dich-vu-khac-1791345621946/mua-them-cho-ngoi-ben-canh-1755512668882"),
    ("dat-truoc-suat-an---vikkafe-1753239685782", "ancillary", "dich-vu-khac-1791345621946/dat-truoc-suat-an---vikkafe-1753239685782"),
    ("bao-hiem-1619494868035", "ancillary", "pages/bao-hiem-1619494868035"),
    ("phong-cho-sang-trong-1578484208407", "lounge", "dich-vu-cao-cap-1689909996583/phong-cho-sang-trong-1578484208407"),
    # trang menu "Điều lệ vận chuyển" chỉ là mục lục -> lấy thẳng bản đầy đủ nó trỏ tới
    ("dieu-le-van-chuyen-vietjet-1618221808366", "conditions_of_carriage", "pages/dieu-le-van-chuyen-vietjet-1618221808366"),
    ("chinh-sach-quyen-loi-cua-hanh-khach-1793068718482", "passenger_rights", "quy-dinh-chinh-sach-1791346035165/chinh-sach-quyen-loi-cua-hanh-khach-1793068718482"),
    ("chinh-sach-bao-ve-quyen-loi-khach-hang-de-bi-ton-thuong-1754442431291", "passenger_rights", "quy-dinh-chinh-sach-1791346035165/chinh-sach-bao-ve-quyen-loi-khach-hang-de-bi-ton-thuong-1754442431291"),
    ("kenh-thanh-toan-1578483531654", "payment", "chuyen-bay-tot-dep-1791346227410/kenh-thanh-toan-1578483531654"),
    ("hoa-don-vat-1599449490635", "payment", "chuyen-bay-tot-dep-1791346227410/hoa-don-vat-1599449490635"),
    ("thong-tin-noi-chuyen-1578483387074", "connecting", "chuyen-bay-tot-dep-1791346227410/thong-tin-noi-chuyen-1578483387074"),
    ("huong-dan-ve-chuyen-bay-lien-danh-codeshare-1780882375047", "connecting", "pages/huong-dan-ve-chuyen-bay-lien-danh-codeshare-1780882375047"),
    ("trung-tam-phuc-vu-khach-hang-vietjetair-1767840654468", "contact", "pages/trung-tam-phuc-vu-khach-hang-vietjetair-1767840654468"),
]

# Sun PhuQuoc: lấy URL từ sitemap tiếng Việt, giữ nhóm chính sách, bỏ khuyến mãi/blog/khách sạn/loyalty.
SPA_INCLUDE = re.compile(
    r"/vn/vi/(ticket-info/(booking-information|additional-services)/"
    r"|travel-info/(baggage|travel-documents|special-services|check-in|business-lounge)(/|$)"
    r"|legal/(conditions-of-carriage|refund-cancellation-changes|online-booking-terms-and-conditions|customer-service-plan1|payment-policy)$"
    r"|support-center/(faqs|issue-and-solution|instruction)/|support-center/contact-information$"
    r"|explore/spa-experience/)"
)
SPA_EXCLUDE = re.compile(r"esim|peach-apricot|sun-world-ticket")
SPA_CATEGORY = [  # thứ tự quan trọng: khớp mẫu đầu tiên
    ("fare-rules|special-fare", "fare_rules"), ("faqs", "faq"), ("spa-experience", "fare_class"),
    ("conditions-of-carriage", "conditions_of_carriage"), ("lounge", "lounge"), ("baggage", "baggage"),
    ("check-in", "checkin"), ("refund|noshow|name-correction|change-itinerary", "refund_change"),
    ("travel-documents", "travel_documents"),
    ("special-service|unaccompanied|pregnant|kids|disabilit|meal|allerg|accompanying", "special_services"),
    ("tax-fee", "fees"), ("payment|vat|currency", "payment"), ("contact|customer-service", "contact"),
    ("additional-service|seat|insurance|extra-seat|diff-ticket", "ancillary"),
]


def fetch(url):
    time.sleep(DELAY_S)
    url = urllib.parse.quote(url, safe=":/?&=%#")  # slug có dấu tiếng Việt
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "vi"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def html_to_text(soup):
    """Text sạch; mỗi hàng bảng thành 1 dòng 'ô | ô | ô' để giữ cấu trúc bảng giá/phí."""
    for t in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
        t.decompose()
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        tr.replace_with(soup.new_string("\n" + " | ".join(cells) + "\n"))
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in soup.get_text("\n").splitlines()]
    return "\n".join(ln for ln in lines if ln)


def spa_main_text(text):
    """Bỏ khung đặt vé ở đầu trang và footer liên hệ ở cuối (lặp lại trên mọi trang Sun PhuQuoc)."""
    lines = text.splitlines()
    head = [i for i, ln in enumerate(lines[:60]) if ln == "Điểm đến"]
    if head:
        lines = lines[head[-1] + 1:]
    for marker in ("Trung tâm chăm sóc khách hàng", "Thông tin này có hữu ích cho bạn không?"):
        if marker in lines:
            lines = lines[: lines.index(marker)]
    return "\n".join(lines)


def spa_hidden_tabs(soup, rendered_text):
    """Nội dung tab/accordion chưa mở (vd. bảng giá Premium Economy, Business; FAQ 'Làm thủ tục') chỉ nằm trong
    __NEXT_DATA__, không có trong HTML hiển thị. Trả về [(đường dẫn tiêu đề, html)] chưa có trong rendered_text."""
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        return []
    norm = lambda s: re.sub(r"\W+", "", s).lower()
    rendered, done, out = norm(rendered_text), set(), []

    def walk(o, titles):
        if isinstance(o, dict):
            t = (o.get("fields") or {}).get("Title") if isinstance(o.get("fields"), dict) else None
            t = t.get("value") if isinstance(t, dict) else None
            titles = titles + [t.strip()] if isinstance(t, str) and t.strip() else titles
            for v in o.values():
                walk(v, titles)
        elif isinstance(o, list):
            for v in o:
                walk(v, titles)
        # chỉ lấy khối HTML nằm trong component có >=2 cấp tiêu đề (tab thật); khối không tiêu đề là quảng cáo/footer
        elif isinstance(o, str) and len(titles) >= 2 and re.search(r"<(p|li|table|td|div|h\d)[ >]", o):
            path = " > ".join(dict.fromkeys(titles))
            key = norm(html_to_text(BeautifulSoup(o, "html.parser")))
            # cùng nội dung nhưng khác tiêu đề (vd. 2 giai đoạn hiệu lực giống nhau) vẫn giữ để không mất mốc thời gian
            if len(key) > 80 and key not in rendered and (path, key) not in done:
                done.add((path, key))
                out.append((path, o))

    walk(json.loads(tag.string), [])
    return out


def save(folder, stem, raw, raw_ext, text):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stem}.{raw_ext}").write_text(raw, encoding="utf-8")
    (folder / f"{stem}.txt").write_text(text, encoding="utf-8")
    rel = folder.relative_to(ROOT).as_posix()
    return f"{rel}/{stem}.{raw_ext}", f"{rel}/{stem}.txt"


def short_stem(slug):
    return re.sub(r"-?\d{10,}$", "", slug).strip("-")[:80]


def crawl_vietjet(docs, errors):
    folder = OUT / "vietjet"
    n = 0
    for slug, cat, path in VJ_PAGES:
        api = f"{VJ_API}/post/{slug}"
        try:
            post = json.loads(fetch(api))["post"]
            body = post["body"] or ""
            text = html_to_text(BeautifulSoup(body, "html.parser"))
            if len(text.split()) < MIN_WORDS:
                raise ValueError(f"chỉ có {len(text.split())} từ (trang chủ yếu là ảnh/link)")
        except Exception as e:  # ghi lỗi, crawl tiếp trang khác
            errors.append(("vietjet_air", f"https://www.vietjetair.com/vi/{path}", f"{type(e).__name__}: {e}"))
            continue
        n += 1
        doc_id = f"VJ_CRAWL_{n:03d}"
        raw_html = f"<!doctype html><meta charset='utf-8'><title>{post['title']}</title>\n{body}"
        raw_f, txt_f = save(folder, f"{doc_id}_{short_stem(slug)}", raw_html, "html", f"{post['title']}\n\n{text}")
        docs.append(dict(doc_id=doc_id, airline="vietjet_air", category=cat, title=post["title"],
                         source_url=f"https://www.vietjetair.com/vi/{path}", fetch_url=api,
                         raw_file=raw_f, local_file=txt_f, text=text))

    cats = json.loads(fetch(f"{VJ_API}/faq/categories/{VJ_LANG_VI}"))["categories"]
    for c in cats:
        lang = next((l for l in c["languages"] if l["languageId"] == VJ_LANG_VI), None)
        if not lang:
            continue
        api = f"{VJ_API}/faqs/?faqCategoryLanguageSlug={lang['slug']}"
        try:
            data = json.loads(fetch(api))
            faqs = data.get("faqs") or []
            if not faqs:
                raise ValueError("không có câu hỏi")
        except Exception as e:
            errors.append(("vietjet_air", api, f"{type(e).__name__}: {e}"))
            continue
        n += 1
        doc_id = f"VJ_CRAWL_{n:03d}"
        title = f"Câu hỏi thường gặp - {lang['name']}"
        text = "\n\n".join(
            f"Hỏi: {html_to_text(BeautifulSoup(f['question'], 'html.parser'))}\n"
            f"Đáp: {html_to_text(BeautifulSoup(f['answer'] or '', 'html.parser'))}" for f in faqs)
        raw_f, txt_f = save(folder, f"{doc_id}_faq_{short_stem(lang['slug'])}",
                            json.dumps(data, ensure_ascii=False, indent=1), "json", f"{title}\n\n{text}")
        docs.append(dict(doc_id=doc_id, airline="vietjet_air", category="faq", title=title,
                         source_url="https://www.vietjetair.com/vi/faq", fetch_url=api,
                         raw_file=raw_f, local_file=txt_f, text=text, n_faq=len(faqs)))


def crawl_sun_phuquoc(docs, errors):
    folder = OUT / "sun_phuquoc"
    urls = re.findall(r"<loc>([^<]+)</loc>", fetch(SPA_SITEMAP))
    urls = [u for u in dict.fromkeys(urls) if SPA_INCLUDE.search(u) and not SPA_EXCLUDE.search(u)]
    n = 0
    for url in urls:
        try:
            html = fetch(url)
            soup = BeautifulSoup(html, "html.parser")
            title = (soup.title.string or "").split("|")[0].strip() if soup.title else url
            main = soup.find_all("main")
            content_html = "\n".join(str(m) for m in main) if main else str(soup.body)
            text = spa_main_text(html_to_text(BeautifulSoup(content_html, "html.parser")))
            for path, frag in spa_hidden_tabs(soup, text):
                text += f"\n\n[Tab ẩn: {path}]\n" + html_to_text(BeautifulSoup(frag, "html.parser"))
                content_html += f'\n<section data-source="__NEXT_DATA__"><h3>[Tab ẩn: {path}]</h3>\n{frag}\n</section>'
            if len(text.split()) < MIN_WORDS:
                raise ValueError(f"chỉ có {len(text.split())} từ (trang chủ yếu là ảnh/link)")
        except Exception as e:
            errors.append(("sun_phuquoc_airways", url, f"{type(e).__name__}: {e}"))
            continue
        n += 1
        doc_id = f"SPA_CRAWL_{n:03d}"
        cat = next((c for pat, c in SPA_CATEGORY if re.search(pat, url)), "general")
        stem = f"{doc_id}_" + url.split("/vn/vi/")[1].replace("/", "__")[:90]
        raw_html = f"<!doctype html><meta charset='utf-8'><title>{title}</title>\n{content_html}"
        raw_f, txt_f = save(folder, stem, raw_html, "html", f"{title}\n\n{text}")
        docs.append(dict(doc_id=doc_id, airline="sun_phuquoc_airways", category=cat, title=title,
                         source_url=url, fetch_url=url, raw_file=raw_f, local_file=txt_f, text=text))


def write_sources_csv(docs):
    cols = ["doc_id", "airline", "category", "title", "source_url", "local_file", "captured_date", "language"]
    with open(OUT / "sources.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for d in docs:
            w.writerow({**d, "captured_date": TODAY, "language": "vi"})


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252, không in được tiếng Việt
    for f in [*OUT.glob("vietjet/VJ_CRAWL_*"), *OUT.glob("sun_phuquoc/SPA_CRAWL_*")]:
        f.unlink()  # xóa kết quả lần chạy trước để không lẫn file cũ
    docs, errors = [], []
    crawl_vietjet(docs, errors)
    crawl_sun_phuquoc(docs, errors)
    for d in docs:
        d["words"] = len(d["text"].split())
        d["chars"] = len(d["text"])
    write_sources_csv(docs)
    manifest = [{k: v for k, v in d.items() if k != "text"} for d in docs]  # text đã nằm trong .txt
    (OUT / "crawl_manifest.json").write_text(
        json.dumps({"captured_date": TODAY, "docs": manifest, "errors": errors}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"OK: {sum(d['airline'] == 'vietjet_air' for d in docs)} Vietjet, "
          f"{sum(d['airline'] == 'sun_phuquoc_airways' for d in docs)} Sun PhuQuoc, {len(errors)} lỗi")
    for e in errors:
        print("  LỖI:", *e)


if __name__ == "__main__":
    main()

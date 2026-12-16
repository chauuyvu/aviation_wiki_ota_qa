"""Chuẩn hóa dữ liệu đã crawl thành Airline Policy Records (checklist 3.1 mục 3-4, PROJECT_WORKFLOW.md).

Đầu vào : data/raw/crawled/{vietjet,sun_phuquoc}/*.html|.txt + crawl_manifest.json
Đầu ra  : data/raw/policies/policies_vietjet.csv, policies_sunphuquoc.csv, caav_general.csv (đúng 20 cột của policies_template.csv)

Hai cách tạo record:
  1. Tự động từ bảng HTML (bảng điều kiện vé, bảng phí): nội dung ô được chép nguyên văn vào body.
  2. Viết tay từ đoạn văn bản (quy định hành lý, check-in, dịch vụ đặc biệt...).
Mọi con số trong title/summary/body và weight/fee đều được kiểm tra là có trong tài liệu nguồn (grounding check);
có số không tìm thấy thì script dừng, không ghi file.

Quy ước (ghi lại cho bước ingest A2):
  - service   : 6 giá trị ServiceDomain trong src/schema.py.
  - fare_class: mã hạng vé thật của từng hãng (eco/deluxe/skyboss/skyboss_business; economy_lite... business_prime);
                'general' = áp dụng mọi hạng vé.
  - route_scope: domestic | international[_<vùng>] | all[_<nhóm>]; phần trước dấu '_' đầu tiên là RouteScope của schema.
  - valid_to  : để trống = đang hiệu lực, chưa có ngày kết thúc. Bản cũ có ngày kết thúc -> status=superseded.
  - fee_vnd   : chỉ điền khi record có đúng 1 mức phí VND; phí ngoại tệ ghi trong body.
  - source_url: nhiều trang nguồn thì nối bằng ';' (giống related_topics).
"""
import csv, json, re, sys
from collections import defaultdict
from bs4 import BeautifulSoup

sys.path.insert(0, __file__.rsplit("scripts", 1)[0] + "scripts")
from crawl_airline_pages import OUT, ROOT  # noqa: E402

POL = ROOT / "data" / "raw" / "policies"
TEMPLATE = POL / "policies_template.csv"
MANIFEST = json.loads((OUT / "crawl_manifest.json").read_text(encoding="utf-8"))
DOCS = {d["doc_id"]: d for d in MANIFEST["docs"]}
CAPTURED = MANIFEST["captured_date"]
AIRLINE = {"VJ": "vietjet_air", "SPA": "sun_phuquoc_airways", "CAAV": "caav_general"}
SVC = {"carry_on_baggage": "CARRYON", "checked_baggage": "CHECKED", "ticket_refund": "REFUND",
       "ticket_change": "CHANGE", "checkin_policy": "CHECKIN", "special_rules": "SPECIAL"}
FARE = {"eco": "ECO", "deluxe": "DLX", "skyboss": "SBOSS", "skyboss_business": "BUS", "general": "GEN",
        "economy_lite": "LITE", "economy_classic": "CLASSIC", "economy_flex": "FLEX", "economy_plus": "PLUS",
        "premium_economy_plus": "PEPLUS", "premium_economy_flex": "PEFLEX",
        "business_elite": "BELITE", "business_prime": "BPRIME"}
FARE_VI = {"eco": "Eco", "deluxe": "Deluxe", "skyboss": "SkyBoss", "skyboss_business": "Business",
           "economy_lite": "Economy Lite", "economy_classic": "Economy Classic", "economy_flex": "Economy Flex",
           "economy_plus": "Economy Plus", "premium_economy_plus": "Premium Economy Plus",
           "premium_economy_flex": "Premium Economy Flex", "business_elite": "Business Elite",
           "business_prime": "Business Prime"}
SPA_FARE_BY_HEADER = {v: k for k, v in FARE_VI.items() if k.startswith(("economy", "premium", "business"))}
AL_VI = {"VJ": "Vietjet Air", "SPA": "Sun PhuQuoc Airways", "CAAV": "Quy định chung CAAV"}

RECORDS = {"VJ": [], "SPA": [], "CAAV": []}


def doc_text(doc_id):
    return (ROOT / DOCS[doc_id]["local_file"]).read_text(encoding="utf-8")


def doc_html(doc_id):
    return (ROOT / DOCS[doc_id]["raw_file"]).read_text(encoding="utf-8")


def iso(d):
    """'3/2/2026' -> '2026-02-03'."""
    dd, mm, yy = (int(x) for x in d.split("/"))
    return f"{yy:04d}-{mm:02d}-{dd:02d}"


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def add(al, docs, service, fare, route, title, summary, body, *, key=None, related=(), valid_from="",
        valid_to="", status=None, weight="", dims="", fee="", refundable="", changeable="", deadline=""):
    docs = [docs] if isinstance(docs, str) else list(docs)
    assert service in SVC and fare in FARE, (service, fare)
    assert route.split("_")[0] in ("domestic", "international", "all"), route
    if status is None:
        status = "superseded" if valid_to and valid_to < CAPTURED else "active"
    if fee == "" and fee is not None:
        vnd = set(vnd_amounts(summary + " " + body))
        fee = vnd.pop() if len(vnd) == 1 else ""
    RECORDS[al].append(dict(
        _docs=docs, _key=key, _related=list(related), airline=AIRLINE[al], service=service, fare_class=fare,
        route_scope=route, valid_from=valid_from, valid_to=valid_to, status=status, title=clean(title),
        summary=clean(summary), body=clean(body), weight_limit_kg=weight, dimensions_cm=dims,
        fee_vnd="" if fee is None else fee, refundable=refundable, changeable=changeable, deadline_min=deadline,
        source_url=";".join(DOCS[d]["source_url"] for d in docs), captured_date=CAPTURED))


def vnd_amounts(text):
    """Các mức tiền VND trong câu: '450.000VNĐ', '200,000 VND', '1.000.000 VNĐ'."""
    out = []
    for m in re.finditer(r"(\d{1,3}(?:[.,]\d{3})+)\s*(?:VNĐ|VND|đồng)", text):
        out.append(int(re.sub(r"[.,]", "", m.group(1))))
    return out


def grid(table):
    g = {}
    for r, tr in enumerate(table.find_all("tr")):
        c = 0
        for cell in tr.find_all(["td", "th"], recursive=False):
            while (r, c) in g:
                c += 1
            rs, cs = int(cell.get("rowspan", 1) or 1), int(cell.get("colspan", 1) or 1)
            t = clean(cell.get_text(" ", strip=True))
            for i in range(rs):
                for j in range(cs):
                    g[(r + i, c + j)] = t
            c += cs
    if not g:
        return []
    R, C = max(k[0] for k in g) + 1, max(k[1] for k in g) + 1
    return [[g.get((r, c), "") for c in range(C)] for r in range(R)]


def yn(text):
    """Có được phép không: False nếu 'Không áp dụng/Không được phép', ngược lại True."""
    return "False" if re.search(r"Không (áp dụng|được phép)", text) else "True"


# ============================================================ VIETJET: bảng điều kiện vé (VJ_CRAWL_001)
VJ_COLS = ["skyboss_business", "skyboss", "deluxe", "eco"]
VJ_GROUP = {"Nhóm 1": ("all_lt7h", "Nhóm 1: nội địa và quốc tế dưới 07 tiếng/chặng"),
            "Nhóm 2": ("international_ge7h", "Nhóm 2: quốc tế từ 07 tiếng trở lên/chặng (Kazakhstan/Úc/Châu Âu)")}


def vj_fare_table():
    doc = "VJ_CRAWL_001"
    vf = iso(re.search(r"Từ ngày (\d+/\d+/\d{4})", doc_text(doc)).group(1))
    rows = grid(BeautifulSoup(doc_html(doc), "html.parser").find("table"))
    sec, data = None, defaultdict(lambda: defaultdict(list))  # data[section][(group, col)] -> [cells]
    for row in rows[1:]:
        if len(set(row)) == 1:
            sec = row[0]
            continue
        for i, fare in enumerate(VJ_COLS):
            data[sec][(row[0], fare)].append(row[i + 1])

    def per_group(sections, fare):
        """{group: 'Mục: nội dung; ...'}; gộp thành route 'all' nếu 2 nhóm giống hệt nhau."""
        txt = {g: " ".join(f"{s}: {' — '.join(dict.fromkeys(c.rstrip('.') for c in data[s][(g, fare)]))}." for s in sections)
               for g in VJ_GROUP}
        if txt["Nhóm 1"] == txt["Nhóm 2"]:
            return [("all", "Cả 2 nhóm đường bay: nội địa và quốc tế", txt["Nhóm 1"])]
        return [(VJ_GROUP[g][0], VJ_GROUP[g][1], t) for g, t in txt.items()]

    spec = [  # (các mục trong bảng, service, tên record, key)
        (["Hành lý xách tay"], "carry_on_baggage", "Hành lý xách tay miễn cước", "carry"),
        (["Hành lý ký gửi"], "checked_baggage", "Hành lý ký gửi miễn cước", "checked"),
        (["Thay đổi chuyến bay, ngày bay, hành trình", "Nâng hạng loại Vé"], "ticket_change",
         "Thay đổi chuyến bay/ngày bay/hành trình và nâng hạng", "change"),
        (["Thay đổi tên Hành khách"], "ticket_change", "Thay đổi tên hành khách", "namechange"),
        (["Hoàn bảo lưu định danh Tiền Vé", "Hoàn vé"], "ticket_refund", "Hoàn vé và hoàn bảo lưu tiền vé", "refund"),
        (["Suất ăn", "Bộ tiện ích", "Chọn ghế ngồi"], "special_rules", "Suất ăn, bộ tiện ích và chọn ghế", "amenity"),
        (["Quầy ưu tiên làm thủ tục"], "checkin_policy", "Quầy ưu tiên làm thủ tục", "priority"),
    ]
    note = ("Bất kỳ thay đổi nào liên quan đến vé mà làm phát sinh khoản tiền dư ra thì khoản tiền này "
            "sẽ không thể hoàn trả được.")
    for sections, service, name, key in spec:
        for fare in VJ_COLS:
            for route, route_vi, txt in per_group(sections, fare):
                body = f"Điều kiện vé hạng {FARE_VI[fare]} của Vietjet Air ({route_vi}), áp dụng từ ngày 10/10/2023. {txt}"
                kw = {}
                if service == "carry_on_baggage":
                    kw["weight"] = float(re.search(r"(\d+)\s*kg", txt, re.I).group(1))
                elif service == "checked_baggage":
                    kgs = set(re.findall(r"(\d+)\s*kg", txt, re.I))
                    kw["weight"] = float(kgs.pop()) if len(kgs) == 1 else ""
                    kw["fee"] = 0 if "Miễn phí" in txt or "và 01 bộ golf" in txt else ""
                    kw["related"] = ["VJ_BAG_FEE_" + ("DOM" if route.startswith("all") else "EU")]
                elif service == "ticket_change":
                    body += " " + note if key == "change" else ""
                    # chỉ xét mục chính (đổi chuyến / đổi tên), không lẫn mục "Nâng hạng" (Business: Không áp dụng)
                    kw["changeable"] = yn(" ".join(c for g in VJ_GROUP if route in ("all", VJ_GROUP[g][0])
                                                   for c in data[sections[0]][(g, fare)]))
                    kw["deadline"] = 180 if "tối thiểu 03 giờ" in txt else ""
                    kw["related"] = ["VJ_CHANGE_FEE_DOM"]
                elif service == "ticket_refund":
                    kw["refundable"] = "True" if route != "all_lt7h" else ""  # Nhóm 1: chỉ hành trình Ấn Độ
                    kw["deadline"] = 1440 if "ít nhất 24 giờ" in txt else ""
                    kw["related"] = ["VJ_CREDIT_SHELL_FEE_DOM"]
                summary = txt if len(txt) < 230 else txt[:txt.rfind(" ", 0, 220)] + " …"
                add("VJ", doc, service, fare, route, f"{name} - Vietjet Air hạng {FARE_VI[fare]} ({route_vi.split(':')[0]})",
                    summary, body, valid_from=vf, key=f"VJ_{key}_{fare}_{route}", **kw)


# ============================================================ VIETJET: bảng phí và lệ phí (VJ_CRAWL_009)
REGION8 = ["domestic", "international_sea", "international_hk_tw_cn", "international_jp_kr_south_asia",
           "international_au_kz_eu", "international_connecting_other", "international_connecting_au_central_asia",
           "international_europe"]
REGION11 = ["domestic", "international_sea", "international_hk_tw_cn", "international_jp_kr_south_asia",
            "international_au_kz_eu", "international_europe", "international_connecting_sea",
            "international_connecting_sea_hk_tw_cn", "international_connecting_jp_kr_south_asia",
            "international_connecting_au_kz", "international_connecting_europe"]


def vj_fee_tables():
    doc = "VJ_CRAWL_009"
    T = [grid(t) for t in BeautifulSoup(doc_html(doc), "html.parser").find_all("table")]
    head = lambda t, i: T[t][1][i]  # noqa: E731

    # 1. Hành lý ký gửi trả trước (bảng 0: trong 24h sau đặt vé; bảng 1: sau 24h đến trước 3h) + tại sân bay (bảng 2)
    for i, route in enumerate(REGION11, start=1):
        def pkgs(t):
            return "; ".join(f"{r[0]}: {r[i]}" for r in T[t][2:] if r[i] not in ("-", "") and not r[0].startswith(("7kg", "02kg")))
        airport = "; ".join(f"{r[0]}: {r[i]}" for r in T[2][2:] if r[i] not in ("-", "") and "Côn Đảo" not in r[0] and not r[0].startswith("02kg"))
        region = head(0, i)
        body = (f"Phí mua thêm hành lý ký gửi Vietjet Air, nhóm đường bay {region} (VND, tính theo khách/chặng bay). "
                f"A. Mua trong lúc và đến 24 tiếng sau khi đặt vé (dịch vụ mua trước từ 10/02/2025): {pkgs(0)}. "
                f"B. Mua sau 24 giờ kể từ đặt chỗ đến trước 3 giờ so với giờ khởi hành: {pkgs(1)}. "
                f"C. Mua tại sân bay trong vòng 03 tiếng trước giờ khởi hành: {airport}. "
                "Hành khách đặt trước gói Hành lý quá khổ được phép mang 1 kiện quá khổ; tối đa 02 kiện quá khổ/chặng bay; "
                "dịch vụ quá khổ chỉ áp dụng cho hành khách đã có hành lý ký gửi.")
        if route in ("international_jp_kr_south_asia", "international_connecting_jp_kr_south_asia"):
            body += " Các đường bay từ/đến Nhật Bản, Hàn Quốc chỉ mở bán đặt trước hành lý đến gói 40kg."
        key = {"domestic": "VJ_BAG_FEE_DOM", "international_europe": "VJ_BAG_FEE_EU"}.get(route)
        add("VJ", doc, "checked_baggage", "general", route, f"Phí mua thêm hành lý ký gửi - Vietjet Air ({region})",
            f"Gói 20kg: {T[0][2][i]} VND nếu mua trong 24 tiếng sau đặt vé, {T[1][2][i]} VND nếu mua sau 24 giờ đến trước 3 giờ; tại sân bay: {T[2][2][i]}.",
            body, valid_from="2025-02-10", key=key, fee=None)

    add("VJ", doc, "checked_baggage", "general", "domestic_con_dao", "Hành lý ký gửi chặng Côn Đảo - Vietjet Air",
        f"Gói 7kg đặt trước: {T[0][13][1]} VND; mua tại sân bay: {T[2][5][1]}.",
        f"Chỉ áp dụng cho các đường bay đi và đến Côn Đảo (VCS). Gói hành lý ký gửi 7kg mua trước: {T[0][13][1]} VND "
        f"(cả khi mua trong 24 tiếng hoặc sau 24 giờ đặt vé). {T[2][5][0]}: {T[2][5][1]}. "
        "Gói 02kg hành lý xách tay ưu tiên không áp dụng cho các đường bay Côn Đảo.", valid_from="2025-02-10", fee=None)

    row = lambda t: next(r for r in T[t] if r[0].startswith("02kg"))  # noqa: E731
    for name, cols, route in (("Quốc nội", [1], "domestic"), ("Quốc tế", range(2, 12), "international")):
        parts = "; ".join(f"{head(0, i)}: {row(0)[i]} / {row(1)[i]} / {row(2)[i]}" for i in cols)
        add("VJ", doc, "carry_on_baggage", "general", route, f"Gói 02kg hành lý xách tay ưu tiên - Vietjet Air ({name})",
            "Mua thêm 02kg hành lý xách tay ưu tiên, chỉ áp dụng cho hạng Eco/Deluxe, trừ đường bay Côn Đảo.",
            "Giá gói 02kg Hành lý xách tay ưu tiên (VND/khách/chặng), theo thứ tự: mua trong 24 tiếng sau đặt vé / "
            f"mua sau 24 giờ đến trước 3 giờ / mua tại sân bay trong vòng 03 tiếng. {parts}. "
            "Chỉ áp dụng cho hành khách hạng vé Eco/Deluxe trên tất cả các nhóm đường bay, trừ các đường bay Côn Đảo (VCS).",
            weight=2.0, valid_from="2025-02-10", fee=None)

    add("VJ", doc, "checked_baggage", "general", "international", "Dịch vụ xử lý hành lý ký gửi tại cửa khởi hành - Vietjet Air",
        f"Phí {T[3][1][2]} VND, áp dụng chặng quốc tế.",
        f"Dịch vụ xử lý hành lý ký gửi tại cửa khởi hành: chặng bay áp dụng {T[3][1][0]}, phí {T[3][1][2]} VND. "
        "Tối đa 02 kiện/khách, mỗi kiện tối đa 20 Kg.", weight=20.0, fee=500000)

    def region_rows(t, service, name, key=None, extra="", **kw):
        r = T[t][2]
        for i, route in enumerate(REGION8, start=1):
            region = head(t, i) or "Các đường bay thẳng và nối chuyến Châu Âu"
            fee = int(re.sub(r"\D", "", r[i]))
            add("VJ", doc, service, "general", route, f"{name} - Vietjet Air ({region})",
                f"{r[0]}: {r[i]} VND (tính theo khách/chặng bay).",
                f"{r[0]} của Vietjet Air cho nhóm đường bay {region}: {r[i]} VND. {extra}",
                key=f"{key}_{'DOM' if route == 'domestic' else route}" if key else None, fee=fee, **kw)

    region_rows(5, "ticket_change", "Phụ thu thay đổi chuyến bay/ngày bay/chặng bay, đổi tên", "VJ_CHANGE_FEE",
                "Tính theo khách/chặng bay/lần thay đổi; mức phụ thu thay đổi tên hành khách bằng mức này. "
                "Phụ thu chưa bao gồm chênh lệch giá vé so với thời điểm đặt vé. Thay đổi tên hành khách chỉ áp dụng "
                "đối với vé mua ban đầu là Business và Skyboss (gồm Business được nâng hạng từ Skyboss); không áp dụng "
                "cho vé Deluxe, Eco và các vé nâng hạng từ vé Deluxe, Eco.", changeable="True")
    region_rows(6, "ticket_refund", "Phụ thu hoàn bảo lưu định danh tiền vé", "VJ_CREDIT_SHELL_FEE",
                "Tính theo khách/chặng bay. Tiền vé được bảo lưu định danh để sử dụng cho lần đặt vé sau, "
                "điều kiện thời hạn theo từng hạng vé (xem Điều kiện vé).")
    region_rows(8, "checkin_policy", "Phụ thu đến muộn", extra="Tính theo khách/chặng bay.")

    r = T[7]
    for i, route in enumerate(["international_au_kz", "international_in", "international_kr", "international_europe",
                               "international_connecting_other", "international_connecting_au_central_asia"], start=1):
        body = f"{r[1][0]} (tính theo khách/chặng bay) cho {r[0][i]}: {r[1][i]} VND."
        if route == "international_in":
            body += (" Miễn phí hoàn vé dành cho khách quốc tịch Ấn Độ nếu đặt vé trong vòng 48h từ thời điểm đặt vé "
                     "thành công trên ứng dụng hoặc Website Vietjet và cách ngày bay ít nhất 15 ngày.")
        if route == "international_connecting_other":
            body += " Chỉ áp dụng cho các chặng nối chuyến đi/đến Úc hoặc Ấn Độ."
        add("VJ", doc, "ticket_refund", "general", route, f"Phí hoàn vé về tài khoản ban đầu - Vietjet Air ({r[0][i]})",
            f"{r[1][i]} VND/khách/chặng.", body, refundable="True",
            fee="" if "KRW" in r[1][i] else int(re.sub(r"\D", "", r[1][i])))

    sys_fee, dist = T[9][3], T[9][4]
    add("VJ", doc, "special_rules", "general", "all", "Phí quản trị hệ thống và phí phân phối - Vietjet Air",
        f"Dịch vụ hệ thống {sys_fee[1]} VND; phí phân phối {dist[1]} VND (nội địa) đến {dist[4]} VND.",
        f"Tính theo khách/chặng bay, chưa bao gồm VAT. {sys_fee[0]}: {sys_fee[1]} VND cho mọi đường bay. {dist[0]}: "
        f"{T[9][2][1]} {dist[1]} VND; {T[9][2][2]}: {dist[2]} VND; {T[9][2][4]}: {dist[4]} VND.", fee=None)

    inf = T[10][2]
    add("VJ", doc, "special_rules", "general", "all", "Giá vé em bé (dưới 2 tuổi) - Vietjet Air",
        f"Từ {inf[1]} VND (nội địa) đến {inf[8]} VND (châu Âu) mỗi chặng.",
        "Giá vé em bé (tính theo khách/chặng bay): " + "; ".join(
            f"{head(10, i) or 'Các đường bay thẳng và nối chuyến Châu Âu'}: {inf[i]} VND" for i in range(1, 9)) + ".", fee=None)

    a = T[11]
    add("VJ", doc, "special_rules", "general", "domestic", "Phí sân bay và an ninh soi chiếu nội địa - Vietjet Air",
        f"Phí sân bay người lớn {a[2][1]} / {a[3][1]} / {a[4][1]} VND theo nhóm sân bay A/B/C.",
        "Phí sân bay và an ninh soi chiếu (tính theo khách/chặng bay), theo sân bay khởi hành: " + "; ".join(
            f"{x[0]}: phí sân bay người lớn {x[1]}, trẻ em {x[2]}; an ninh soi chiếu người lớn {x[3]}, trẻ em {x[4]}"
            for x in a[2:5]) + " (VND).", fee=None)

    # phụ thu xăng dầu Nhật Bản: các kỳ từ 2025 trở đi; kỳ đã qua = superseded
    for row in T[14][1:]:
        d1, d2 = re.findall(r"\d{2}/\d{2}/\d{4}", row[2])
        if d1[-4:] < "2025":
            continue
        add("VJ", doc, "special_rules", "general", "international_jp",
            f"Phụ thu xăng dầu chặng Nhật Bản - Việt Nam, vé xuất {row[2]} - Vietjet Air",
            f"{row[1]} JPY cho vé xuất từ {row[2]}.",
            f"Phụ thu xăng dầu chặng {row[0]}: {row[1]} JPY, áp dụng cho vé xuất từ {row[2]}. Mức thu theo quy định "
            "của Chính phủ nước áp dụng, tham chiếu giá dầu trung bình trong 2 tháng trước thời điểm công bố và áp dụng cho 2 tháng.",
            valid_from=iso(d1), valid_to=iso(d2), fee=None)
    kr = T[17]
    add("VJ", doc, "special_rules", "general", "international_kr", "Phụ thu xăng dầu chặng Hàn Quốc - Việt Nam - Vietjet Air",
        f"{kr[1][1]} USD (HAN/DAD/HPH) hoặc {kr[2][1]} USD (SGN/CXR/PQC/DLI/VCA).",
        f"Phụ thu xăng dầu các chuyến đi và đến {kr[1][0]}: {kr[1][1]} USD; {kr[2][0]}: {kr[2][1]} USD. "
        f"Thời điểm xuất vé: {kr[1][2]}.", valid_from="2026-08-01", fee=None)
    add("VJ", doc, "special_rules", "general", "international", "Phụ thu xăng dầu các thị trường quốc tế khác - Vietjet Air",
        "Từ 25 USD (Campuchia, Lào) đến 52 USD (Australia) mỗi chặng bay thẳng.",
        "Phụ thu xăng dầu chặng bay đi và đến giữa Việt Nam và các nước (bay thẳng), USD: " + "; ".join(
            f"{x[0]}: {x[1]}" for x in T[18][1:]) + ". Mức thu tùy thuộc vào chặng bay và thời điểm xuất vé.", fee=None)

    ns = T[19]
    for i, route in enumerate(["domestic", "international", "international_au", "international_europe"], start=1):
        add("VJ", doc, "ticket_refund", "general", route, f"Phụ thu bỏ chỗ (no-show) - Vietjet Air ({ns[0][i].replace(' (VND)', '')})",
            f"Phí Bỏ Chỗ {ns[1][i]} VND.", f"Phụ thu Bỏ Chỗ áp dụng cho {ns[0][i]}: {ns[1][i]} VND.",
            fee=int(re.sub(r"\D", "", ns[1][i])))

    seats = T[4]
    for i, route in enumerate(REGION8, start=1):
        region = head(4, i)
        add("VJ", doc, "special_rules", "general", route, f"Phí chọn chỗ ngồi - Vietjet Air ({region})",
            f"Chỗ tiêu chuẩn {seats[2][i]} VND, chỗ phía trước {seats[3][i]} VND, chỗ đặc biệt/rộng chân {seats[4][i]} VND.",
            f"Phí dịch vụ chọn chỗ ngồi (VND/khách/chặng) nhóm đường bay {region}: " + "; ".join(
                f"{s[0]}: {s[i]}" for s in seats[2:]) + ". Các loại ghế dành riêng cho hạng Business (tàu A330), Skyboss "
            "không áp dụng chọn mua; khi làm thủ tục trực tuyến có thể chọn ghế miễn phí tùy loại tàu.", fee=None)


# ============================================================ VIETJET: các quy định dạng văn bản
def vj_prose():
    A = lambda *a, **k: add("VJ", *a, **k)  # noqa: E731
    d = "VJ_CRAWL_005"
    A(d, "carry_on_baggage", "general", "all", "Kích thước và trọng lượng hành lý xách tay - Vietjet Air",
      "Tổng hành lý xách tay không quá 07kg (tùy hạng vé); kiện chính tối đa 56cm x 36cm x 23cm.",
      "Mỗi hành khách (ngoại trừ em bé dưới 2 tuổi) được mang 01 kiện hành lý xách tay chính và/hoặc 01 túi xách nhỏ, "
      "tổng trọng lượng không vượt quá 07kg (tùy theo điều kiện hạng vé). Kiện chính tối đa 56cm x 36cm x 23cm. Túi cá nhân "
      "nhỏ: túi xách không quá 30cm x 20cm x 10cm, hoặc túi đựng áo khoác tối đa 114cm x 60cm x 11cm, hoặc túi máy tính "
      "xách tay tối đa 40cm x 30cm x 10cm. Hành lý xách tay phải gắn nhãn hành lý xách tay. Áp dụng từ ngày 10/10/2023.",
      weight=7.0, dims="56x36x23", valid_from="2023-10-10", key="VJ_CARRY_RULE", related=["VJ_LIQUID"])
    A(d, "checked_baggage", "general", "all", "Hành lý ký gửi tiêu chuẩn - Vietjet Air",
      "Tối đa 32kg/kiện, kích thước không quá 119cm x 119cm x 81cm.",
      "Hành lý ký gửi tiêu chuẩn không quá 32kg/1 kiện, kích thước không quá 119cm x 119cm x 81cm. Bộ dụng cụ chơi Golf "
      "có tổng kích thước (dài + rộng + cao) không vượt quá 203 cm được tính là hành lý ký gửi tiêu chuẩn. Vì lý do sức khỏe "
      "và an toàn, hãng không chấp nhận kiện hành lý nào vượt quá 32kg.", weight=32.0, dims="119x119x81",
      valid_from="2023-10-10", key="VJ_CHECKED_RULE", related=["VJ_BAG_FEE_DOM"])
    A(d, "checked_baggage", "general", "all", "Hành lý ký gửi quá khổ - Vietjet Air",
      "Kiện quá khổ không quá 32 kg, kích thước không quá 200cm x 119cm x 81 cm; tối đa 2 kiện quá khổ/khách/chặng.",
      "Dịch vụ áp dụng từ ngày 03/01/2020. Hành lý quá khổ không quá 32 kg/1 kiện, kích thước vượt tiêu chuẩn nhưng không "
      "quá 200cm x 119cm x 81 cm. Gói hành lý quá khổ mua trước gồm 1 kiện quá khổ/khách/chặng bay (ví dụ gói 30kg: 1 kiện "
      "quá khổ 25kg + 5kg hành lý tiêu chuẩn). Từ kiện quá khổ thứ 2 phải mua thêm tại sân bay, tối đa 2 kiện quá khổ/khách/"
      "chặng bay. Có thể đổi gói tiêu chuẩn sang quá khổ trước 3 tiếng so với giờ khởi hành.",
      weight=32.0, dims="200x119x81", valid_from="2020-01-03", deadline=180, related=["VJ_BAG_FEE_DOM"])
    A(d, "checked_baggage", "general", "all", "Hành lý của em bé, xe đẩy và nhạc cụ lớn - Vietjet Air",
      "Em bé dưới 2 tuổi không có tiêu chuẩn hành lý; xe đẩy, xe nôi được vận chuyển miễn phí.",
      "Em bé (dưới 2 tuổi) không được mang theo hành lý, mặc dù các loại xe đẩy, xe nôi được vận chuyển miễn phí. "
      "Đối với nhạc cụ lớn, hành khách có thể đăng ký dịch vụ hành lý ký gửi quá cỡ hoặc mua thêm một ghế bên cạnh để đặt nhạc cụ trên tàu bay.",
      valid_from="2023-10-10", fee=0)
    A(d, "carry_on_baggage", "general", "international", "Chất lỏng trong hành lý xách tay chuyến quốc tế - Vietjet Air",
      "Mỗi chai/lọ không quá 100 ml, tổng tối đa 01 lít chất lỏng/hành khách.",
      "Dung tích mỗi chai, lọ, bình chứa chất lỏng không quá 100 mi-li-lít và phải được đóng kín hoàn toàn. Mỗi hành khách "
      "chỉ được mang tối đa không quá 01 lít chất lỏng.", valid_from="2023-10-10", key="VJ_LIQUID")
    A(d, "special_rules", "general", "domestic", "Bồi thường hành lý ký gửi bị mất/thiệt hại tuyến nội địa - Vietjet Air",
      "Bồi thường 200,000 VND/kg; giới hạn 1.519 đơn vị tính toán/hành khách.",
      "Trách nhiệm đối với thiệt hại về hành lý ký gửi tuyến quốc nội: 200,000 VND/kg. Mức giới hạn trách nhiệm bồi thường "
      "thiệt hại do mất mát, thiếu hụt, hư hỏng hành lý ký gửi và xách tay là 1.519 đơn vị tính toán cho mỗi hành khách.",
      valid_from="2023-10-10")
    A(d, "special_rules", "general", "international", "Bồi thường hành lý ký gửi bị mất/thiệt hại tuyến quốc tế - Vietjet Air",
      "Bồi thường 20 USD/kg; giới hạn 1.519 đơn vị tính toán/hành khách.",
      "Trách nhiệm đối với thiệt hại về hành lý ký gửi tuyến quốc tế: 20 USD/kg hoặc ngoại tệ tương đương. Mức giới hạn trách "
      "nhiệm bồi thường là 1.519 đơn vị tính toán cho mỗi hành khách.", valid_from="2023-10-10")
    A(d, "special_rules", "general", "all", "Hỗ trợ khi hành lý ký gửi bị chậm - Vietjet Air",
      "Hỗ trợ 180.000 VND/khách (nội địa), 300.000 VND/khách (quốc tế) khi không nhận được hành lý trong 24 tiếng.",
      "Áp dụng khi hành lý vận chuyển chậm, khách không nhận lại được hành lý ký gửi trong vòng 24 tiếng kể từ giờ tàu bay đáp "
      "và không thường trú tại điểm đến: tuyến quốc nội 180.000 VND/khách; tuyến quốc tế 300.000 VND/khách. Giới hạn trách "
      "nhiệm bồi thường do vận chuyển chậm là 1.519 đơn vị tính toán cho mỗi hành khách.", valid_from="2023-10-10", fee=None)

    A(d, "carry_on_baggage", "general", "domestic", "Chất lỏng trên chuyến bay nội địa - Vietjet Air",
      "Không giới hạn dung tích chất lỏng trên chuyến bay nội địa, miễn đáp ứng quy định trọng lượng/kích thước hành lý.",
      "Trên các chuyến bay nội địa, Vietjet Air không giới hạn dung tích chất lỏng khi vận chuyển theo hành lý xách tay và/hoặc ký "
      "gửi, miễn là đáp ứng quy định về trọng lượng và kích thước hành lý.", valid_from="2023-10-10", related=["VJ_LIQUID"])
    A(d, "carry_on_baggage", "general", "all", "Pin lithium và sạc dự phòng - Vietjet Air",
      "Pin ≤100 Wh: tối đa 10 thiết bị, 10 pin dự phòng, 02 sạc dự phòng; >100Wh đến ≤160Wh: tối đa 2; >160Wh: không cho phép.",
      "Pin tháo rời, sạc dự phòng chỉ được vận chuyển theo hành lý xách tay. Pin ≤100 Wh hoặc ≤2g lithium (điện thoại, laptop...): "
      "tối đa 10 thiết bị/khách, pin dự phòng tối đa 10 pin/khách, sạc dự phòng (power bank) tối đa 02 pin/khách và không được ký gửi. "
      "Pin >100Wh và ≤160Wh hoặc >2g và ≤8g: tối đa 2 thiết bị/khách, pin dự phòng tối đa 2 pin (chỉ mang xách tay). Pin >160Wh hoặc "
      ">8g: không cho phép.", valid_from="2023-10-10")
    A(d, "special_rules", "general", "all", "Thuốc lá, thuốc lá điện tử, tro cốt - Vietjet Air",
      "Không chấp nhận thuốc lá điện tử dưới mọi hình thức; tro cốt được vận chuyển, hài cốt thì không.",
      "Vietjet Air không chấp nhận vận chuyển dưới mọi hình thức các thiết bị hút thuốc chạy bằng pin như thuốc lá điện tử. Chuyến bay "
      "nội địa không hạn chế mang thuốc lá; chuyến quốc tế theo quy định xuất/nhập cảnh. Tro cốt được vận chuyển dưới dạng hành lý xách "
      "tay hoặc ký gửi; hài cốt: Vietjet không chấp nhận vận chuyển.", valid_from="2023-10-10")

    d = "VJ_CRAWL_007"
    A(d, "carry_on_baggage", "eco", "all", "Hành lý xách tay hạng Eco từ 01/06/2023 - Vietjet Air",
      "Tổng hành lý xách tay miễn cước không quá 07kg cho hạng Eco, nội địa và quốc tế.",
      "Từ ngày 01/06/2023, khi đặt vé hạng Eco và Deluxe trên các chặng bay nội địa & quốc tế, mỗi khách hàng (ngoại trừ em bé "
      "dưới 2 tuổi) có tổng trọng lượng hành lý xách tay miễn cước không quá 07kg.", weight=7.0, valid_from="2023-06-01",
      related=["VJ_CARRY_RULE"])
    A(d, "carry_on_baggage", "deluxe", "all", "Hành lý xách tay hạng Deluxe từ 01/06/2023 - Vietjet Air",
      "Tổng hành lý xách tay miễn cước không quá 07kg cho hạng Deluxe, nội địa và quốc tế.",
      "Từ ngày 01/06/2023, khi đặt vé hạng Eco và Deluxe trên các chặng bay nội địa & quốc tế, mỗi khách hàng (ngoại trừ em bé "
      "dưới 2 tuổi) có tổng trọng lượng hành lý xách tay miễn cước không quá 07kg.", weight=7.0, valid_from="2023-06-01", related=["VJ_CARRY_RULE"])
    A(d, "carry_on_baggage", "general", "all", "Khuyến mãi tặng thêm 02kg hành lý xách tay (05/2023) - Vietjet Air",
      "Vé đặt từ 15/05 - 31/05/2023 được tặng thêm 02kg, tổng 09kg (Eco và Deluxe).",
      "Khi đặt vé từ ngày 15/05 - 31/05/2023, khách hàng được tặng thêm 02kg hành lý xách tay, nâng tổng số lên 09kg. Chương trình "
      "áp dụng với hạng vé Eco và Deluxe trên toàn mạng bay Vietjet. Chương trình đã kết thúc.",
      weight=9.0, valid_from="2023-05-15", valid_to="2023-05-31", fee=0)

    d = "VJ_CRAWL_004"
    A(d, "ticket_change", "deluxe", "all", "Chương trình hạng vé Deluxe 2020 - Vietjet Air",
      "Vé Deluxe mua trong chương trình 12-31/10/2020: được đổi tên, không áp dụng hoàn vé.",
      clean(doc_text(d))[:600], valid_from="2020-10-12", valid_to="2020-10-31", changeable="True", refundable="False")

    d = "VJ_CRAWL_011"
    A(d, "ticket_change", "general", "all", "Quy trình thay đổi, hoàn, hủy vé - Vietjet Air",
      "Yêu cầu thay đổi trước tối thiểu 03 giờ so với giờ khởi hành; giá vé mới bằng hoặc cao hơn; phí thay đổi không hoàn.",
      clean(doc_text(d))[:700], valid_from="2023-06-01", deadline=180, changeable="True", related=["VJ_CHANGE_FEE_DOM"])

    d = "VJ_CRAWL_012"
    A(d, "checkin_policy", "general", "domestic", "Thời gian làm thủ tục chuyến bay nội địa - Vietjet Air",
      "Quầy mở 02 giờ và đóng 40 phút trước giờ khởi hành dự kiến.",
      "Các chuyến bay nội địa Việt Nam: thời gian mở quầy 02 giờ trước giờ khởi hành dự kiến; đóng quầy 40 phút trước giờ khởi "
      "hành dự kiến. Hành khách nên có mặt tại khu vực làm thủ tục tối thiểu 90 phút trước giờ bay.", deadline=40,
      key="VJ_CHECKIN_DOM", related=["VJ_GATE"])
    A(d, "checkin_policy", "general", "international", "Thời gian làm thủ tục chuyến bay quốc tế - Vietjet Air",
      "Quầy mở 03 giờ, đóng 50 phút trước giờ khởi hành (60 phút khi khởi hành từ Nhật Bản, Hàn Quốc, Ấn Độ, Trung Quốc, Malaysia, Indonesia).",
      "Các chuyến bay quốc tế khởi hành từ Việt Nam và các nước khác (ngoại trừ Nhật Bản, Hàn Quốc, Ấn Độ): mở quầy 03 giờ, đóng "
      "quầy 50 phút trước giờ khởi hành dự kiến. Các chuyến bay quốc tế khởi hành từ Nhật Bản, Hàn Quốc, Ấn Độ, Trung Quốc, "
      "Malaysia, Indonesia: mở quầy 03 giờ, đóng quầy 60 phút trước giờ khởi hành dự kiến. Thời gian có thể thay đổi tùy sân bay.",
      deadline=50, related=["VJ_GATE"])
    A(d, "checkin_policy", "general", "all", "Thời gian đóng cửa ra tàu bay - Vietjet Air",
      "Có mặt tại cửa ra tàu bay 40-50 phút trước giờ khởi hành; cửa đóng 15-20 phút trước giờ khởi hành.",
      "Hành khách cần có mặt tại cửa ra tàu bay từ 40 (bốn mươi) đến 50 (năm mươi) phút trước giờ khởi hành dự kiến. Vietjet "
      "đóng cửa ra tàu bay từ 15 (mười lăm) đến 20 (hai mươi) phút trước giờ khởi hành dự kiến.", deadline=40, key="VJ_GATE")
    A(d, "checkin_policy", "general", "all", "Điều kiện làm thủ tục trực tuyến và tại Kiosk - Vietjet Air",
      "Không áp dụng online check-in cho khách đi cùng em bé, phụ nữ mang thai, đặt chỗ hơn 10 khách; Kiosk: hơn 9 khách.",
      "Làm thủ tục trực tuyến không áp dụng cho: hành khách đi cùng em bé (< 2 tuổi) hoặc phụ nữ đang mang thai; có hơn 10 hành "
      "khách trong cùng 1 mã đặt chỗ. Kiosk tự làm thủ tục không áp dụng cho hành khách đi cùng em bé (<2 tuổi) hoặc hơn 9 khách "
      "trong cùng một mã đặt chỗ. Khởi hành từ Tp.HCM chuyến quốc tế: in thẻ lên tàu bay khổ A4, có mặt tại quầy Online Check-in "
      "trước giờ khởi hành 60 phút; quầy ký gửi hành lý đóng 60 phút trước giờ khởi hành.", related=["VJ_CHECKIN_DOM"])

    d = "VJ_CRAWL_014"
    A(d, "checkin_policy", "general", "domestic", "Giấy tờ tùy thân chuyến bay nội địa - Vietjet Air",
      "Chấp nhận tài khoản định danh điện tử mức độ 2; trẻ em dưới 14 tuổi dùng giấy khai sinh hoặc thông tin trong VNeID của cha/mẹ.",
      "Áp dụng từ ngày 03/02/2026. Hành khách quốc tịch Việt Nam có thể dùng tài khoản định danh điện tử mức độ 2; trẻ em dưới 14 "
      "tuổi dùng thông tin nhân thân trong tài khoản định danh điện tử mức độ 2 của bố/mẹ/người giám hộ, giấy khai sinh hoặc trích "
      "lục; trẻ dưới 02 tháng tuổi chưa có giấy khai sinh dùng giấy chứng sinh. Giấy xác nhận của tổ chức xã hội chỉ có giá trị 06 "
      "tháng. Không chấp nhận giấy tờ không có ảnh (trừ giấy khai sinh, giấy chứng sinh, trích lục).", valid_from="2026-02-03")
    A(d, "checkin_policy", "general", "international", "Giấy tờ chuyến bay quốc tế - Vietjet Air",
      "Xuất trình hộ chiếu/giấy thông hành; trẻ dưới 14 tuổi phải đi cùng cha/mẹ hoặc người giám hộ.",
      "Áp dụng từ ngày 03/02/2026. Hành khách chuyến bay quốc tế phải xuất trình hộ chiếu hoặc giấy thông hành hoặc giấy tờ có giá "
      "trị xuất, nhập cảnh theo quy định của nước sở tại. Trẻ em dưới 14 tuổi phải đi cùng Cha/Mẹ, Người giám hộ, Người đại diện "
      "hợp pháp; nếu người đi cùng không phải Cha/Mẹ/Người giám hộ thì phải có giấy ủy quyền.", valid_from="2026-02-03")

    d = "VJ_CRAWL_015"
    A(d, "special_rules", "general", "all", "Dịch vụ xe lăn, khách khiếm thị, khiếm thính - Vietjet Air",
      "Đặt dịch vụ trước 24 tiếng; người đi cùng phải từ 18 tuổi trở lên.",
      "Áp dụng từ ngày 10/10/2023. Khách cần xe lăn, khách khiếm thị (BLND), khiếm thính (DEAF) phải đặt dịch vụ trước 24 tiếng so "
      "với giờ khởi hành qua Phòng vé và Trung tâm phục vụ khách hàng. Người đi cùng phải từ 18 tuổi trở lên, đủ sức khỏe để hỗ trợ.",
      valid_from="2023-10-10", deadline=1440)
    A(d, "special_rules", "general", "all", "Vận chuyển phụ nữ có thai - Vietjet Air",
      "Đến đủ 27 tuần: có thể yêu cầu giấy khám thai; trên 27 đến 32 tuần: khám không quá 07 ngày; trên 32 tuần: từ chối vận chuyển.",
      "Áp dụng từ ngày 10/10/2023. Phụ nữ có thai đến đủ 27 tuần: hãng có quyền yêu cầu giấy tờ khám thai và ký cam kết. Thai trên "
      "27 tuần đến 32 tuần: lần khám gần nhất không quá 07 ngày so với ngày khởi hành thực tế. Thai trên 32 tuần: VJC từ chối vận chuyển.",
      valid_from="2023-10-10")
    A(d, "special_rules", "general", "all", "Khách cần xác nhận sức khỏe trước chuyến bay - Vietjet Air",
      "Xác nhận sức khỏe không quá 07 ngày; khách không tự phục vụ phải có người đi cùng từ 18 tuổi.",
      "Áp dụng từ ngày 10/10/2023. Việc xác nhận sức khỏe không vượt quá 07 ngày so với ngày khởi hành thực tế. Khách không có khả "
      "năng tự đi lại, tự phục vụ bắt buộc phải có người đi cùng từ 18 tuổi trở lên, đủ sức khỏe.", valid_from="2023-10-10")
    A(d, "special_rules", "general", "all", "Vận chuyển trẻ sơ sinh (INF) - Vietjet Air",
      "Em bé từ 14 ngày tuổi đến dưới 02 tuổi; mỗi người lớn đi cùng 01 em bé.",
      "Áp dụng từ ngày 10/10/2023. Trẻ sơ sinh là hành khách từ 14 ngày tuổi đến dưới 02 tuổi tính đến ngày khởi hành. VJC từ chối vận "
      "chuyển trẻ dưới 14 ngày tuổi. Mỗi người lớn đi cùng 01 INF.", valid_from="2023-10-10", related=["VJ_SKYKIDS"])

    d = "VJ_CRAWL_016"
    A(d, "special_rules", "general", "domestic", "Dịch vụ Sky Pet - vận chuyển thú cưng - Vietjet Air",
      "Phí 4.000.000 VNĐ/lồng; tối đa 7 kg gồm lồng, lồng 35x30x20 cm; tối đa 03 lồng/chuyến.",
      "Áp dụng tất cả các chuyến bay quốc nội, tất cả các hạng vé trừ Business. Đặt dịch vụ trên 24 tiếng trước giờ khởi hành qua "
      "mọi kênh; dưới 24 tiếng chỉ tại phòng vé giờ chót và sân bay. Động vật cảnh ít nhất 10 tuần tuổi, không mang thai. Tối đa 03 "
      "lồng/chuyến bay, mỗi hành khách 01 lồng, mỗi lồng 01 động vật. Trọng lượng tối đa (bao gồm lồng) 7 kg; lồng tối đa 35 cm x 30 "
      "cm x 20 cm. Phí dịch vụ: 4.000.000 VNĐ/lồng/thú cưng.", weight=7.0, dims="35x30x20", deadline=1440)
    d = "VJ_CRAWL_017"
    A(d, "special_rules", "general", "all", "Dịch vụ Sky Kids - trẻ đi một mình (UM/YPTA) - Vietjet Air",
      "UM (06 đến dưới 12 tuổi) 1,500,000 VNĐ nội địa; YPTA (12 đến dưới 14 tuổi) 1,000,000 VNĐ nội địa.",
      "Áp dụng chặng bay thẳng quốc nội và quốc tế, tất cả các hạng vé. Trẻ từ 06 đến dưới 12 tuổi (UM) và từ 12 đến dưới 14 tuổi "
      "(YPTA); cha/mẹ đưa trẻ đến sân bay trước ít nhất 02 giờ. Đặt trên 24 tiếng qua mọi kênh. Giá theo hành trình (VNĐ, gồm chiều "
      "ngược lại): UM — Quốc nội 1,500,000; Úc, Kazakhstan, Kazakhstan - Châu Âu 3,000,000; Việt Nam - Châu Âu 4,000,000; quốc tế "
      "bay thẳng còn lại 2,500,000. YPTA — 1,000,000; 2,500,000; 3,500,000; 2,000,000. Giá đã gồm 01 suất ăn đặc biệt.",
      key="VJ_SKYKIDS", fee=None)
    d = "VJ_CRAWL_018"
    A(d, "special_rules", "general", "all", "Dịch vụ Hỗ trợ Bay cùng bạn - Vietjet Air",
      "Phí 1.000.000 VNĐ nội địa; 2.000.000 đến 3.500.000 VNĐ quốc tế.",
      "Áp dụng chặng bay thẳng quốc nội và quốc tế, tất cả các hạng vé. Đặt trên 24 tiếng qua mọi kênh; dưới 24 tiếng chỉ tại phòng "
      "vé giờ chót và sân bay. Phí: quốc nội 1.000.000 VNĐ; Úc, Kazakhstan, Kazakhstan-Châu Âu 2.500.000 VNĐ; Việt Nam - châu Âu "
      "(nối chuyến tại ALA) 3.500.000 VNĐ; quốc tế còn lại 2.000.000 VNĐ.", fee=None)
    d = "VJ_CRAWL_019"
    A(d, "special_rules", "general", "domestic", "Ưu đãi giá vé cho người cao tuổi và người khuyết tật - Vietjet Air",
      "Giảm 15% trên giá vé cơ bản cho người cao tuổi (từ đủ 60 tuổi) và người khuyết tật nặng/đặc biệt nặng.",
      "Hành khách Việt Nam là người cao tuổi (từ đủ 60 tuổi trở lên) và người khuyết tật nặng/đặc biệt nặng được giảm 15% trên giá vé cơ bản; cần xuất "
      "trình giấy tờ chứng minh (giấy xác nhận khuyết tật do UBND cấp).")
    d = "VJ_CRAWL_020"
    A(d, "special_rules", "general", "all", "Điều kiện ngồi ghế rộng chân - Vietjet Air",
      "Ghế rộng chân rộng hơn 50%; chỉ dành cho hành khách từ 15 đến 65 tuổi.",
      "Chỗ ngồi để chân rộng có không gian rộng hơn 50% so với hàng ghế thông thường. Hành khách từ 15 đến 65 tuổi, có khả năng hỗ "
      "trợ hành khách khác trong trường hợp khẩn cấp.")
    d = "VJ_CRAWL_021"
    A(d, "special_rules", "general", "all", "Dịch vụ mua thêm ghế trống - Vietjet Air",
      "Thêm 1 ghế trống từ 150.000 VNĐ (nội địa); thêm 2 ghế từ 200.000 VNĐ.",
      "Giá dịch vụ mua thêm ghế (VNĐ, theo nhóm đường bay như bảng giá chọn chỗ): Thêm 1 ghế trống 150.000 | 550.000 | 880.000 | "
      "1.080.000 | 1.250.000 | 500.000 | 700.000 | 1.260.000; Thêm 2 ghế trống 200.000 | 830.000 | 1.320.000 | 1.620.000 | "
      "1.880.000 | 730.000 | 1.000.000 | 1.890.000.", fee=None)
    d = "VJ_CRAWL_023"
    A(d, "special_rules", "general", "international", "Phòng chờ thương gia - Vietjet Air",
      "Sử dụng phòng chờ trong 03 tiếng trước giờ khởi hành.",
      "Thời gian sử dụng dịch vụ phòng chờ là 03 tiếng trước giờ khởi hành chuyến bay. Vietjet có phòng chờ đối tác tại các sân bay "
      "quốc tế như Brisbane (BNE), Melbourne (MEL), Sydney (SYD), Perth (PER), Delhi (DEL), Narita (NRT), Haneda (HND), Incheon "
      "(ICN), Đài Bắc (TPE)...")

    d = "VJ_CRAWL_010"
    A(d, "ticket_refund", "general", "international_maldives", "Hoàn thuế, phí sân bay cho công dân Maldives - Vietjet Air",
      "Hoàn chênh lệch 38 USD mỗi khoản ADF và DPT, tổng 76 USD; xử lý trong 30 ngày.",
      "Công dân Maldives đã thanh toán thuế, phí sân bay theo mức áp dụng cho công dân nước ngoài khi mua vé Vietjet khởi hành từ MLE "
      "được hoàn chênh lệch: Airport Development Fee (ADF – H9) 12 USD so với 50 USD, hoàn 38 USD; Departure Tax (DPT – BQ) 12 USD so "
      "với 50 USD, hoàn 38 USD; tổng 76 USD. Hoàn tiền trong vòng 30 ngày theo lịch kể từ ngày gửi yêu cầu.", refundable="True")
    d = "VJ_CRAWL_029"
    A(d, "checkin_policy", "general", "international_connecting", "Nối chuyến Quốc tế - Quốc tế - Vietjet Air",
      "Thời gian nối chuyến tối đa 24 giờ; MCT tại Nội Bài/Tân Sơn Nhất/Đà Nẵng 90 phút.",
      "Chỉ áp dụng cho hành trình nối chuyến Quốc tế - Quốc tế có thời gian nối chuyến tối đa 24 giờ. Thời gian nối chuyến tối thiểu "
      "(MCT) tại sân bay Nội Bài/Tân Sơn Nhất/Đà Nẵng: 90 phút. Hành khách quá cảnh từ 5 tiếng trở lên đến dưới 24 tiếng được tặng 02 "
      "voucher, mỗi voucher trị giá 250.000 VNĐ.", deadline=90, fee=None)

    d = "VJ_CRAWL_025"
    A(d, "special_rules", "general", "all", "Dịch vụ tại sân bay khi chuyến bay chậm - Vietjet Air",
      "Chậm từ 2 giờ: nước uống; từ 3 giờ: suất ăn; từ 6 giờ: bố trí nơi nghỉ.",
      "Theo Thông tư số 48/2026/TT-BXD (hiệu lực từ ngày 01/7/2026): chậm từ 2 giờ trở lên phục vụ nước uống; từ 3 giờ trở lên suất "
      "ăn, nước uống; từ 6 giờ trở lên (07:00 - trước 22:00) bố trí nơi nghỉ; từ 6 giờ trở lên (22:00 hôm trước - trước 07:00 hôm "
      "sau) bố trí chỗ ngủ, nghỉ.", valid_from="2026-07-01", key="VJ_DELAY")
    A(d, "ticket_change", "general", "all", "Đổi chuyến miễn phí khi lịch bay thay đổi - Vietjet Air",
      "Chậm/khởi hành sớm từ 02 giờ trở lên: đổi chuyến, đổi hành trình miễn phí; chuyến mới trong vòng 72 giờ.",
      "Hành khách có chuyến bay bị hủy, thay đổi lịch bay hoặc chậm từ 02 giờ trở lên (do lỗi của Vietjet Air) được đổi chuyến/"
      "hành trình miễn phí; khởi hành sớm từ 15 phút đến dưới 02 giờ được đổi chuyến. Thời gian khởi hành của chuyến bay mới không "
      "sớm hoặc muộn hơn 72 giờ so với chuyến ban đầu. Được đổi miễn phí 01 lần theo yêu cầu. Được hoàn vé khi khởi hành sớm hoặc trễ từ 05 "
      "giờ trở lên (thay đổi trước thời điểm công bố lịch bay căn cứ) hoặc từ 04 giờ trở lên (thay đổi sau thời điểm công bố lịch bay căn cứ).", valid_from="2026-07-01", changeable="True",
      related=["VJ_DELAY"])
    A(d, "ticket_refund", "general", "all", "Hoàn vé khi chuyến bay bị hủy/chậm - Vietjet Air",
      "Gửi đề nghị hoàn vé trong 60 ngày; hoàn tiền mặt/chuyển khoản không chậm hơn 21 ngày.",
      "Hành khách gửi đề nghị hoàn vé trong thời hạn không quá 60 (sáu mươi) ngày kể từ ngày khởi hành dự kiến của chuyến bay bị "
      "hủy hoặc ngày đi thực tế của chuyến bay bị chậm. Thời hạn hoàn: tiền mặt hoặc chuyển khoản không chậm hơn 21 ngày.",
      valid_from="2026-07-01", refundable="True", related=["VJ_DELAY"])


# ============================================================ SUN PHUQUOC: bảng điều kiện vé (SPA_CRAWL_069..087)
SPA_MARKETS = {  # market -> [(doc, chiều)]
    "jp": [("SPA_CRAWL_070", "Việt Nam đi Nhật Bản"), ("SPA_CRAWL_071", "Nhật Bản đi Việt Nam")],
    "kz": [("SPA_CRAWL_072", "Việt Nam đi Kazakhstan"), ("SPA_CRAWL_073", "Kazakhstan đi Việt Nam")],
    "cn": [("SPA_CRAWL_074", "Việt Nam đi Trung Quốc"), ("SPA_CRAWL_075", "Trung Quốc đi Việt Nam")],
    "hk": [("SPA_CRAWL_076", "Việt Nam đi Hồng Kông"), ("SPA_CRAWL_077", "Hồng Kông đi Việt Nam")],
    "in": [("SPA_CRAWL_078", "Việt Nam đi Ấn Độ"), ("SPA_CRAWL_079", "Ấn Độ đi Việt Nam")],
    "kr": [("SPA_CRAWL_080", "Việt Nam đi Hàn Quốc"), ("SPA_CRAWL_081", "Hàn Quốc đi Việt Nam")],
    "tw": [("SPA_CRAWL_082", "Việt Nam đi Đài Loan"), ("SPA_CRAWL_083", "Đài Loan đi Việt Nam")],
    "sea": [("SPA_CRAWL_084", "Việt Nam đi Đông Nam Á (Singapore/Thái Lan/Malaysia)"),
            ("SPA_CRAWL_085", "Malaysia đi Việt Nam"), ("SPA_CRAWL_086", "Singapore đi Việt Nam"),
            ("SPA_CRAWL_087", "Thái Lan đi Việt Nam")],
}
MARKET_VI = {"jp": "Việt Nam - Nhật Bản", "kz": "Việt Nam - Kazakhstan", "cn": "Việt Nam - Trung Quốc",
             "hk": "Việt Nam - Hồng Kông", "in": "Việt Nam - Ấn Độ", "kr": "Việt Nam - Hàn Quốc",
             "tw": "Việt Nam - Đài Loan", "sea": "Việt Nam - Đông Nam Á (Singapore/Thái Lan/Malaysia)"}
DATE_CTX = re.compile(r"từ ngày (\d{1,2}/\d{1,2}/\d{4})(?: đến (\d{1,2}/\d{1,2}/\d{4}))?")


def spa_tables(doc):
    """[(valid_from, valid_to, {fare_class: {row_label: cell}})] — mỗi bảng một phiên bản/khoang, đã khử trùng lặp."""
    soup = BeautifulSoup(doc_html(doc), "html.parser")
    out, seen = [], set()
    for t in soup.find_all("table"):
        g = grid(t)
        if not g or g[0][1] not in SPA_FARE_BY_HEADER:
            continue
        ctx = next(iter(t.find_all_previous(string=re.compile(r"Tab ẩn|Áp dụng cho vé"))), "")
        m = DATE_CTX.search(ctx)
        vf, vt = (iso(m.group(1)), iso(m.group(2)) if m.group(2) else "") if m else ("", "")
        cols = {SPA_FARE_BY_HEADER[h]: i for i, h in enumerate(g[0]) if h in SPA_FARE_BY_HEADER}
        key = (tuple(cols), vf, vt)
        if key in seen:
            continue
        seen.add(key)
        out.append((vf, vt, {f: {r[0]: r[i] for r in g[1:] if r[i]} for f, i in cols.items()}))
    return out


def pick(rows, prefix):
    return {k: v for k, v in rows.items() if k.lower().startswith(prefix.lower())}


def spa_fare_records():
    # ---- nội địa: mỗi phiên bản × hạng vé -> 1 record đổi vé + 1 record hoàn vé/no-show
    doc = "SPA_CRAWL_069"
    current = {}
    for vf, vt, fares in spa_tables(doc):
        period = f"áp dụng cho vé xuất/đổi từ {vf}" + (f" đến {vt}" if vt else "")
        for fare, rows in fares.items():
            if not vt:
                current[fare] = rows
            ch = pick(rows, "Thay đổi") | pick(rows, "Goshow") | pick(rows, "Hiệu chỉnh tên")
            rf = pick(rows, "Hoàn vé") | pick(rows, "Noshow")
            for service, part, name in (("ticket_change", ch, "Đổi vé, go-show, hiệu chỉnh tên"),
                                        ("ticket_refund", rf, "Hoàn vé và no-show")):
                txt = " ".join(f"{k}: {v}." for k, v in part.items())
                flag = yn(" ".join(v for k, v in part.items() if not k.startswith(("Goshow", "Noshow", "Hiệu"))))
                body = (f"Điều kiện vé nội địa hạng {FARE_VI[fare]} (hạng đặt chỗ {rows.get('Hạng đặt chỗ', '')}) của "
                        f"Sun PhuQuoc Airways, {period.replace('từ ', 'từ ngày ', 1)}. {txt}")
                body = body.replace(vf, "/".join(str(int(x)) for x in reversed(vf.split("-"))))
                if vt:
                    body = body.replace(vt, "/".join(str(int(x)) for x in reversed(vt.split("-"))))
                kw = {"changeable": flag} if service == "ticket_change" else {"refundable": flag}
                add("SPA", doc, service, fare, "domestic",
                    f"{name} - Sun PhuQuoc Airways {FARE_VI[fare]} (Nội địa{', bản cũ' if vt else ''})",
                    txt, body, valid_from=vf, valid_to=vt, related=["SPA_NOSHOW_RULE"], **kw)
    # baggage + dịch vụ đi kèm theo hạng (bản hiện hành, giống nhau nội địa/quốc tế)
    for fare, rows in current.items():
        carry, checked = rows["Hành lý xách tay"], rows["Hành lý ký gửi"]
        add("SPA", doc, "carry_on_baggage", fare, "all", f"Hành lý xách tay - Sun PhuQuoc Airways {FARE_VI[fare]}",
            carry, f"Hạng {FARE_VI[fare]} của Sun PhuQuoc Airways được mang hành lý xách tay: {carry}. Tiêu chuẩn này giống nhau "
            "trên đường bay nội địa và quốc tế theo bảng điều kiện vé.",
            weight=float(re.search(r"(\d+)\s*kg", carry, re.I).group(1)), fee=0, related=["SPA_CARRY_RULE"])
        add("SPA", doc, "checked_baggage", fare, "all", f"Hành lý ký gửi miễn cước - Sun PhuQuoc Airways {FARE_VI[fare]}",
            checked, f"Hạng {FARE_VI[fare]} của Sun PhuQuoc Airways được miễn cước hành lý ký gửi: {checked}. Tiêu chuẩn này "
            "giống nhau trên đường bay nội địa và quốc tế theo bảng điều kiện vé.",
            weight=23.0, fee=0, related=["SPA_CHECKED_RULE", "SPA_EXCESS_DOM"])
        svc = {k: rows[k] for k in ("Chọn ghế ngồi", "Ưu tiên làm thủ tục", "Phòng chờ thương gia", "Trẻ em (từ 02 đến dưới 12 tuổi)",
                                    "Em bé (dưới 02 tuổi)") if k in rows}
        txt = " ".join(f"{k}: {v}." for k, v in svc.items())
        add("SPA", doc, "special_rules", fare, "domestic", f"Dịch vụ đi kèm - Sun PhuQuoc Airways {FARE_VI[fare]} (Nội địa)",
            txt, f"Quyền lợi hạng {FARE_VI[fare]} trên đường bay nội địa của Sun PhuQuoc Airways: {txt}",
            related=["SPA_SEAT_DOM"])

    # ---- quốc tế: gộp 2 chiều của 1 thị trường; bản hiện hành (bảng mới nhất mỗi khoang)
    for mk, pages in SPA_MARKETS.items():
        per_fare = defaultdict(list)  # fare -> [(doc, chiều, vf, rows)]
        for doc, direction in pages:
            latest = {}
            for vf, vt, fares in spa_tables(doc):
                for fare, rows in fares.items():
                    if fare not in latest or vf > latest[fare][0]:
                        latest[fare] = (vf, rows)
            for fare, (vf, rows) in latest.items():
                per_fare[fare].append((doc, direction, vf, rows))
        for fare, items in per_fare.items():
            docs = [i[0] for i in items]
            vf = max(i[2] for i in items)
            for service, prefixes, name in (("ticket_change", ("Thay đổi", "Goshow", "Hiệu chỉnh tên"), "Đổi vé, go-show, hiệu chỉnh tên"),
                                            ("ticket_refund", ("Hoàn vé",), "Hoàn vé")):
                parts, flags = [], []
                for doc, direction, dvf, rows in items:
                    sel = {}
                    for p in prefixes:
                        sel |= pick(rows, p)
                    flags.append(yn(" ".join(v for k, v in sel.items() if not k.startswith(("Goshow", "Hiệu")))))
                    when = f" (áp dụng cho vé xuất/đổi từ ngày {'/'.join(str(int(x)) for x in reversed(dvf.split('-')))})" if dvf else ""
                    parts.append(f"Chiều {direction}{when}: " + "; ".join(f"{clean(k)}: {v}" for k, v in sel.items()) + ".")
                body = (f"Điều kiện vé hạng {FARE_VI[fare]} của Sun PhuQuoc Airways, đường bay {MARKET_VI[mk]}. " + " ".join(parts)
                        + " Phí tính theo đơn vị tiền tệ của nơi xuất vé như bảng gốc.")
                kw = {"changeable": "True" if "True" in flags else "False"} if service == "ticket_change" else \
                     {"refundable": "True" if "True" in flags else "False"}
                add("SPA", docs, service, fare, f"international_{mk}",
                    f"{name} - Sun PhuQuoc Airways {FARE_VI[fare]} ({MARKET_VI[mk]})",
                    parts[0][:250], body, valid_from=vf, related=["SPA_NOSHOW_RULE"], **kw)


# ============================================================ SUN PHUQUOC: các quy định dạng văn bản
def spa_prose():
    A = lambda *a, **k: add("SPA", *a, **k)  # noqa: E731
    A("SPA_CRAWL_029", "carry_on_baggage", "general", "all", "Quy định hành lý xách tay - Sun PhuQuoc Airways",
      "Economy và Premium Economy 01 kiện 07 kg; Business 02 kiện tổng 14 kg; Economy tổng 3 chiều 115 cm (56 x 36 x 23).",
      "Tiêu chuẩn hành lý xách tay miễn cước (ngoại trừ em bé dưới 02 tuổi): Economy 01 kiện, tối đa 07 kg, kích thước 115 cm "
      "(C56 x D36 x R23); Premium Economy 01 kiện, tối đa 07 kg; Business 02 kiện, tổng 14 kg. Hành khách được mang thêm MỘT (01) "
      "vật dụng cá nhân nhỏ (cặp, túi xách, máy tính xách tay, ô...), trọng lượng không vượt quá 03kg và được tính vào tiêu chuẩn "
      "miễn cước. Hành khách đi cùng trẻ sơ sinh được mang thêm túi đồ dùng cho trẻ không quá 3kg không bị tính phí.",
      weight=7.0, dims="56x36x23", key="SPA_CARRY_RULE")
    A("SPA_CRAWL_030", "checked_baggage", "general", "all", "Tiêu chuẩn hành lý ký gửi miễn cước - Sun PhuQuoc Airways",
      "Economy và Premium Economy 1 kiện 23kg; Business 2 kiện 23kg; mỗi kiện tối đa 23kg, tổng 3 chiều 158cm.",
      "Tiêu chuẩn hành lý ký gửi miễn cước: Economy 01 kiện 23kg; Premium Economy 01 kiện 23kg; Business 02 kiện, mỗi kiện 23kg. "
      "Mỗi kiện không quá 23kg và tổng 3 chiều không quá 158cm.", weight=23.0, dims="158cm", fee=0, key="SPA_CHECKED_RULE")
    A("SPA_CRAWL_030", "checked_baggage", "general", "international", "Hành lý của trẻ sơ sinh - Sun PhuQuoc Airways",
      "Không có tiêu chuẩn hành lý cho em bé trên nội địa, Đông Nam Á, Hồng Kông; Đông Bắc Á/Trung Quốc/Ấn Độ: 1 kiện 10kg (115cm).",
      "Em bé (dưới 2 tuổi) không có tiêu chuẩn hành lý ký gửi miễn cước trên đường bay nội địa, Đông Nam Á và Hồng Kông. Trên đường "
      "bay Đông Bắc Á, Trung Quốc, Ấn Độ, Nga, Kazakhstan: 01 kiện 10kg, tổng 3 chiều không quá 115cm, kèm 01 xe đẩy.",
      weight=10.0, dims="115cm", fee=0)
    A("SPA_CRAWL_031", "checked_baggage", "general", "domestic", "Mua trước hành lý quá cước nội địa - Sun PhuQuoc Airways",
      "Gói 10kg 140.000 VNĐ; gói 23kg 280.000 VNĐ (mua trước 3 giờ khởi hành).",
      "Mua trước hành lý ký gửi trên đường bay nội địa (trước 3 giờ bay, giá chưa bao gồm VAT): kiện nhỏ 10kg 140.000 VND; kiện "
      "tiêu chuẩn 23kg 280.000 VND; tổng 3 chiều không vượt quá 158cm.",
      deadline=180, key="SPA_EXCESS_DOM", fee=None)
    A("SPA_CRAWL_031", "checked_baggage", "general", "international", "Mua trước hành lý quá cước quốc tế - Sun PhuQuoc Airways",
      "Gói 23kg: 2.080.000 VNĐ (Đông Bắc Á/Trung Quốc/Ấn Độ), 1.450.000 VNĐ (Đông Nam Á/Hồng Kông).",
      "Mua trước hành lý ký gửi quốc tế (trước 5 giờ bay, giá chưa bao gồm VAT): kiện tiêu chuẩn 23kg trên đường bay Đông Bắc Á, Trung Quốc, Ấn Độ "
      "2.080.000 VNĐ; Đông Nam Á, Hồng Kông 1.450.000 VNĐ.", deadline=300, fee=None)
    A("SPA_CRAWL_031", "checked_baggage", "general", "domestic", "Hành lý quá cước mua tại sân bay (nội địa) - Sun PhuQuoc Airways",
      "Thêm 1 kiện tiêu chuẩn 555.000 VNĐ; quá cân 415.000 VNĐ; quá khổ 740.000 VNĐ.",
      "Mua tại sân bay trong 3 giờ trước giờ bay trên đường bay nội địa (giá chưa bao gồm VAT): thêm 01 kiện hành lý tiêu chuẩn 555.000 VNĐ; kiện quá cân (10-23kg) 415.000 VNĐ; "
      "kiện quá khổ 158-203cm và/hoặc 23-32kg 740.000 VNĐ.", fee=None)
    A("SPA_CRAWL_032", "checked_baggage", "general", "international", "Vận chuyển bộ dụng cụ golf - Sun PhuQuoc Airways",
      "Miễn phí 01 bộ golf (≤ 23kg) trên Đông Bắc Á và Đông Nam Á, trừ Economy Lite.",
      "01 bộ dụng cụ chơi golf có tổng trọng lượng không vượt quá tiêu chuẩn một kiện hành lý ký gửi thông thường (≤ 23kg), tối đa "
      "14 gậy, 12 quả bóng, 01 đôi giày. Đối với hành trình Đông Bắc Á và Đông Nam Á, miễn phí 01 bộ dụng cụ chơi Golf cho tất cả các "
      "hạng đặt chỗ trừ Economy Lite, biểu giá chiến thuật (A,X).", weight=23.0, fee=0)
    A("SPA_CRAWL_032", "checked_baggage", "general", "all", "Xe lăn, xe đẩy trẻ em và động vật sống - Sun PhuQuoc Airways",
      "Xe lăn/xe đẩy trẻ em không tính vào tiêu chuẩn hành lý; chưa chấp nhận động vật sống.",
      "Xe lăn tay/xe đẩy trẻ em không tính vào tiêu chuẩn hành lý ký gửi miễn cước nếu hành khách đi cùng trẻ sơ sinh, trẻ nhỏ hoặc "
      "cần hỗ trợ xe lăn, và được dùng đến cửa khởi hành. Sun PhuQuoc Airways chưa chấp nhận chuyên chở động vật sống.", fee=0)

    A("SPA_CRAWL_022", "ticket_refund", "general", "all", "Quy định no-show và go-show - Sun PhuQuoc Airways",
      "Không bay và không thay đổi/hoàn vé trước 3 giờ khởi hành thì bị thu phí no-show; go-show thu chênh lệch lên giá cao nhất của chuyến mới.",
      "Phí no-show là mức phí áp dụng khi khách không bay và không thực hiện thay đổi/hoàn vé 3 giờ trước giờ khởi hành của chuyến "
      "bay ghi trên vé. Hạng vé không có điều kiện no-show nhưng được hoàn/đổi thì phải hoàn hoặc đổi trước giờ bay 03 giờ. Go-show: "
      "khách có mặt tại sân bay tối thiểu trước 03 giờ so với giờ bay và muốn đổi sang chuyến sớm hơn cùng ngày, cùng hành trình; phí "
      "go-show là chênh lệch giữa giá hạng đặt chỗ trên vé và giá cao nhất trên chuyến bay mới; không thu phí no-show hoặc phí thay đổi chỗ.", deadline=180, key="SPA_NOSHOW_RULE")
    A("SPA_CRAWL_024", "ticket_change", "general", "all", "Hiệu chỉnh tên hành khách - Sun PhuQuoc Airways",
      "Được hiệu chỉnh tên 01 lần, trước giờ đóng quầy, với vé chưa sử dụng.",
      "Chỉ hiệu chỉnh tên một lần duy nhất, thực hiện trước thời điểm đóng quầy thủ tục; không áp dụng cho vé đã sử dụng một phần. "
      "Trường hợp được hiệu chỉnh: tên sai 01 ký tự ở phần họ và/hoặc 01 ký tự ở phần tên còn lại.", changeable="True")
    A("SPA_CRAWL_026", "ticket_refund", "general", "domestic", "Chính sách hoàn vé - Sun PhuQuoc Airways",
      "Hủy trước 3 giờ khởi hành để được hoàn; yêu cầu hoàn trong 12 tháng từ ngày xuất vé đầu tiên.",
      "Đường bay nội địa: vé có điều kiện được hoàn và hủy chỗ trước 03 tiếng so với giờ khởi hành được chi hoàn sau khi trừ phí hoàn "
      "vé và các phí không được hoàn; không hủy chỗ trước 03 tiếng thì tính cả phí hoàn và phí no-show. Không hoàn các dịch vụ bổ trợ. "
      "Thời hạn yêu cầu hoàn trong vòng 12 tháng kể từ ngày xuất vé lần đầu. Vé không có điều kiện được hoàn chỉ được hoàn các loại "
      "thuế phí thu hộ nhà chức trách.", deadline=180, refundable="True",
      related=["SPA_NOSHOW_RULE"])
    A("SPA_CRAWL_026", "ticket_change", "general", "all", "Chính sách thay đổi vé - Sun PhuQuoc Airways",
      "Giá vé mới bằng hoặc cao hơn; phí đổi không hoàn lại; đổi không giới hạn số lần khi vé còn hiệu lực.",
      "Phí thay đổi áp dụng theo biểu phí hiện hành cho từng thị trường cộng chênh lệch giá vé (nếu có). Mức giá đổi áp dụng phải từ "
      "bằng đến cao hơn mức giá khách đã mua. Phí thay đổi, phí chênh lệch giá vé cơ bản không được hoàn trong mọi trường hợp. Phí "
      "tính theo từng khách/mỗi lần đổi và không giới hạn số lần đổi với điều kiện vé phải còn hiệu lực.", changeable="True")
    A("SPA_CRAWL_023", "special_rules", "general", "domestic", "Thuế, phí nội địa - Sun PhuQuoc Airways",
      "Phí sân bay AX 100.000 VNĐ (80.000 VNĐ tại Đồng Hới); an ninh C4 18.181 VNĐ; VAT 8% đến 31/12/2026.",
      "Giá phục vụ hành khách nội địa (người lớn): 100.000 VNĐ tại Nội Bài, Đà Nẵng, Tân Sơn Nhất, Cam Ranh, Cát Bi, Phú Quốc, Vân Đồn; 80.000 VNĐ tại Đồng Hới; trẻ em 02 đến dưới 12 tuổi bằng 50%. Phí soi chiếu an "
      "ninh (C4): 18.181 VNĐ người lớn, 9.091 VNĐ trẻ em. Thuế VAT 8% cho vé xuất từ 15/10/2025 đến 31/12/2026, 10% từ 01/01/2027.",
      fee=None)
    A("SPA_CRAWL_012", "special_rules", "general", "domestic", "Phí chọn chỗ ngồi nội địa - Sun PhuQuoc Airways",
      "Hàng đầu 140.000 VNĐ; lối thoát hiểm/rộng chân 110.000; ghế phía trước 95.000; tiêu chuẩn 55.000 VNĐ.",
      "Phí chọn ghế nội địa: ghế hàng đầu 140.000 VNĐ; ghế lối thoát hiểm/rộng chân 110.000 VNĐ; ghế phía trước 95.000 VNĐ (miễn phí "
      "cho Plus/Flex); ghế tiêu chuẩn 55.000 VNĐ (miễn phí cho Plus/Flex). Ghế lối thoát hiểm chỉ dành cho hành khách từ 15 đến dưới 60 tuổi.",
      key="SPA_SEAT_DOM", fee=None)
    A("SPA_CRAWL_012", "special_rules", "general", "international", "Phí chọn chỗ ngồi quốc tế - Sun PhuQuoc Airways",
      "Đông Bắc Á/Trung Quốc: 25/20/15/10 USD; Hồng Kông/Đông Nam Á: 25/20/12/8 USD.",
      "Phí chọn ghế quốc tế (hàng đầu / lối thoát hiểm / phía trước / tiêu chuẩn): Đông Bắc Á, Trung Quốc 25 / 20 / 15 / 10 USD; Hồng "
      "Kông, Đông Nam Á 25 / 20 / 12 / 8 USD.")
    A("SPA_CRAWL_019", "checkin_policy", "general", "all", "Dịch vụ ưu tiên làm thủ tục (Priority Access) - Sun PhuQuoc Airways",
      "150.000 VND/khách/chặng nội địa (chưa VAT); 200.000 VND/khách/chặng quốc tế.",
      "Priority Access DOM: làm thủ tục tại quầy ưu tiên, hành lý ký gửi gắn thẻ ưu tiên, boarding tại line ưu tiên tại các sân bay "
      "nội địa SPA khai thác — 150.000 VND/khách/chặng (chưa bao gồm VAT). Priority Access INT: tương tự tại sân bay quốc tế, tối đa 2 "
      "kiện hành lý ký gửi được gắn thẻ ưu tiên — 200.000 VND/khách/chặng.", fee=None)
    A("SPA_CRAWL_015", "special_rules", "general", "domestic", "Giá phòng chờ thương gia nội địa - Sun PhuQuoc Airways",
      "Từ 230.000 VNĐ (VDO) đến 750.000 VNĐ (PQC, HAN).",
      "Giá vé phòng chờ người lớn tại ga nội địa theo sân bay khởi hành: Phú Quốc (PQC) 750.000; TP. Hồ Chí Minh (SGN) 430.000; Đà Nẵng "
      "(DAD) 400.000; Nha Trang (CXR) 380.000; Hà Nội (HAN) 750.000; Vân Đồn (VDO) 230.000; Hải Phòng (HPH) 360.000; Đồng Hới (VDH) "
      "360.000 (VNĐ). Miễn phí cho trẻ em dưới 2 tuổi; trẻ 2 đến dưới 6 tuổi miễn phí 01 trẻ/01 người lớn. Thời gian sử dụng tối đa "
      "từ 02 đến 03 giờ/lượt.", fee=None)
    A("SPA_CRAWL_020", "special_rules", "general", "all", "Dịch vụ trẻ em đi một mình (UM) - Sun PhuQuoc Airways",
      "925.000 VND nội địa (chưa VAT), 55 USD quốc tế; không nhận trẻ 02 đến dưới 04 tuổi đi một mình.",
      "Phí dịch vụ trẻ em đi một mình: hành trình nội địa 925.000 VND (chưa bao gồm VAT), quốc tế 55 USD; đặt trước ít nhất 24 giờ so "
      "với giờ khởi hành. Từ 02 đến dưới 04 tuổi: không chấp nhận vận chuyển. Từ 04 đến dưới 06 tuổi: tối đa 2 khách/chuyến, khoang "
      "Economy, bắt buộc dịch vụ trẻ em đi 1 mình và tiếp viên đi kèm. Từ 06 đến dưới 12 tuổi: khoang Economy, bắt buộc dịch vụ trẻ em "
      "đi 1 mình, không bắt buộc tiếp viên đi kèm. Từ 12 đến dưới 18 tuổi: Business & Economy, không bắt buộc. Chỉ áp dụng chuyến bay "
      "có thời gian nối chuyến không quá 6 tiếng.", deadline=1440)
    A("SPA_CRAWL_041", "special_rules", "general", "all", "Vận chuyển phụ nữ có thai - Sun PhuQuoc Airways",
      "Dưới 28 tuần: bằng chứng tuần tuổi thai và Giấy thỏa thuận trách nhiệm; 28-32 tuần: giấy tờ trong 15 ngày; 32-36 tuần: xác nhận bác sĩ trong 7 ngày.",
      "Thai dưới 28 tuần: chấp nhận vận chuyển như khách khác, cần xuất trình bằng chứng tuần tuổi thai nhi và ký Giấy thỏa thuận trách nhiệm. Đơn thai từ 28 đến dưới 32 tuần: giấy tờ có giá trị "
      "trong 15 ngày. Đơn thai từ 32 đến dưới 36 tuần hoặc song thai từ 28 đến dưới 32 tuần: xác nhận của bác sĩ có giá trị trong 7 ngày.")
    A("SPA_CRAWL_045", "checkin_policy", "general", "all", "Làm thủ tục trực tuyến - Sun PhuQuoc Airways",
      "Mở từ 24 giờ đến 1 giờ trước giờ khởi hành.",
      "Hành khách làm thủ tục trực tuyến từ 24 giờ đến 1 giờ trước thời gian khởi hành dự kiến. Không áp dụng cho hành khách đi cùng "
      "trẻ nhỏ dưới 02 tuổi. Mỗi lần chỉ làm thủ tục tối đa cho 9 hành khách trong cùng một mã đặt chỗ.", deadline=60)
    A("SPA_CRAWL_051", "checkin_policy", "general", "domestic", "Thời gian làm thủ tục tại sân bay (nội địa) - Sun PhuQuoc Airways",
      "Quầy mở từ 02 giờ đến 40 phút trước giờ khởi hành dự kiến.",
      "Chuyến bay nội địa (trong lãnh thổ Việt Nam): làm thủ tục từ 02 giờ cho đến 40 phút trước thời gian khởi hành dự kiến. Hành "
      "khách có mặt tại cửa ra máy bay ít nhất từ 30 đến 40 phút trước giờ khởi hành; đến 15 phút trước giờ bay chưa có mặt sẽ bị xử "
      "lý như khách không thực hiện chuyến bay.", deadline=40, related=["SPA_NOSHOW_RULE"])
    A("SPA_CRAWL_051", "checkin_policy", "general", "international", "Thời gian làm thủ tục tại sân bay (quốc tế) - Sun PhuQuoc Airways",
      "Quầy mở từ 03 giờ đến 50 phút trước giờ khởi hành; ICN đóng 1 giờ, AMD 04 giờ - 60 phút, HKG 1 giờ (Skypier 110 phút).",
      "Chuyến bay từ quốc tế đến Việt Nam hoặc Việt Nam đi quốc tế: làm thủ tục từ 03 giờ cho đến 50 phút trước giờ khởi hành dự kiến. "
      "Ngoại trừ: sân bay ICN đóng quầy 1 giờ trước giờ khởi hành; sân bay AMD mở từ 04 giờ đến 60 phút; sân bay HKG nhà ga chính đóng "
      "1 giờ, nhà ga Skypier đóng 110 phút trước giờ khởi hành.", deadline=50)

    d = "SPA_CRAWL_009"
    A(d, "special_rules", "general", "all", "Dịch vụ khi chuyến bay chậm - Sun PhuQuoc Airways",
      "Chậm từ 02 giờ: nước uống; từ 03 giờ: ăn uống; từ 06 giờ: bố trí nơi nghỉ.",
      "Thời gian chậm từ 02 giờ: phục vụ nước uống. Từ 03 giờ trở lên: phục vụ ăn, uống. Từ 06 giờ trở lên (từ 07 giờ đến trước 22 giờ): "
      "bố trí nơi nghỉ; từ 06 giờ trở lên (từ 22 giờ hôm trước đến trước 07 giờ hôm sau): bố trí chỗ ngủ, nghỉ.")
    A(d, "ticket_change", "general", "all", "Đổi chuyến miễn phí khi lịch bay thay đổi - Sun PhuQuoc Airways",
      "Khởi hành sớm từ 15 phút hoặc trễ từ 15 phút: đổi chuyến cùng chặng miễn phí trong ±72 giờ (nội địa) / ±07 ngày (quốc tế).",
      "Khởi hành sớm từ 15 phút đến dưới 3 giờ hoặc trễ từ 15 phút đến dưới 4 giờ: được đổi chuyến cùng chặng và đổi hành trình miễn "
      "phí. Khởi hành sớm từ 3 giờ, trễ từ 4 giờ trở lên, hủy chuyến hoặc từ chối vận chuyển do lỗi của SPA: thêm hoàn vé không thu phí. "
      "Đổi 01 lần sang chuyến khác cùng điểm đi/đến, khởi hành trong khoảng 72 giờ trước hoặc sau (nội địa) hoặc 07 ngày trước hoặc sau "
      "(quốc tế); miễn phí đổi và chênh lệch giá trong cùng hạng dịch vụ.", changeable="True")
    A(d, "ticket_refund", "general", "all", "Bồi thường ứng trước khi bị từ chối vận chuyển - Sun PhuQuoc Airways",
      "Gửi yêu cầu trong 90 ngày; SPA thực hiện bồi thường trong 21 ngày.",
      "Hành khách bị từ chối vận chuyển do lỗi của SPA gửi yêu cầu bồi thường ứng trước không hoàn lại không muộn hơn 90 ngày kể từ ngày "
      "dự kiến đi; Sun PhuQuoc Airways thực hiện bồi thường trong thời hạn 21 ngày kể từ ngày nhận yêu cầu, bằng tiền mặt, chuyển khoản "
      "hoặc điểm thưởng.", refundable="True")


# ============================================================ quy định chung CAAV (checklist 3.1 mục 7)
# Chỉ lấy quy định mà CẢ HAI hãng cùng công bố giống nhau (hoặc ghi rõ là theo văn bản nhà nước); điểm nào 2 hãng
# khác nhau (số thiết bị pin tối đa, chất lỏng nội địa, ngưỡng hoàn vé khi chậm, giờ đóng cửa ra tàu bay) là chính
# sách riêng của hãng -> không đưa vào. related = các record của hãng chịu quy định này chi phối (governed_by).
TT48 = "Thông tư số 48/2026/TT-BXD ngày 30/6/2026 của Bộ Xây dựng quy định về vận tải hàng không (có hiệu lực từ ngày 01/7/2026)"


def caav():
    a = lambda *x, **k: add("CAAV", *x, **k)
    a(("VJ_CRAWL_005", "SPA_CRAWL_032"), "carry_on_baggage", "general", "international",
      "Chất lỏng trong hành lý xách tay chuyến bay quốc tế - Quy định chung",
      "Mỗi chai/lọ không quá 100ml, đóng kín hoàn toàn; tổng không quá 01 lít chất lỏng/hành khách.",
      "Áp dụng cho chất lỏng, dung dịch đặc sánh, dung dịch xịt mang theo người và hành lý xách tay trên chuyến bay "
      "quốc tế. Dung tích mỗi chai, lọ, bình chứa không quá 100ml và phải được đóng kín hoàn toàn; mỗi hành khách "
      "mang không quá 01 lít chất lỏng. Chất lỏng mua tại cửa hàng trong khu cách ly quốc tế hoặc trên chuyến bay "
      "quốc tế được mang không giới hạn dung tích nếu đựng trong túi nhựa an ninh được dán kín. Thuốc chữa bệnh, sữa, "
      "thức ăn cho trẻ em được ngoại trừ theo điều kiện riêng. Chuyến bay nội địa: áp dụng quy định của từng hãng.",
      key="CAAV_LIQUID", related=("VJ_LIQUID", "SPA_CARRY_RULE"))
    a(("VJ_CRAWL_005", "SPA_CRAWL_032"), "carry_on_baggage", "general", "all",
      "Pin lithium và sạc dự phòng - Quy định chung",
      "Pin rời và sạc dự phòng chỉ mang theo hành lý xách tay; tối đa 02 sạc dự phòng; pin >160Wh hoặc >8g không vận chuyển.",
      "Pin lithium ion ≤100Wh hoặc pin lithium kim loại ≤2g lắp trong thiết bị: được mang theo hành lý xách tay và "
      "ký gửi (thiết bị ký gửi phải tắt nguồn hoàn toàn). Pin dự phòng và sạc dự phòng (power bank): chỉ được mang "
      "theo hành lý xách tay, không được ký gửi; mỗi hành khách tối đa 02 sạc dự phòng. Pin >100Wh và ≤160Wh hoặc "
      ">2g và ≤8g: thiết bị được chấp nhận (Sun PhuQuoc Airways yêu cầu hãng đồng ý), pin dự phòng tối đa 02 viên và chỉ trong hành lý xách tay. "
      "Pin >160Wh hoặc >8g: không vận chuyển. Số thiết bị tối đa mỗi khách do từng hãng quy định.",
      key="CAAV_LITHIUM", related=("VJ_CARRYON_GEN_ALL_002",))
    a(("VJ_CRAWL_005", "SPA_CRAWL_033"), "special_rules", "general", "all",
      "Vật phẩm nguy hiểm cấm mang lên tàu bay - Quy định chung",
      "Cấm chất nổ, khí gas, chất lỏng dễ cháy, chất độc/lây nhiễm, súng đạn và vũ khí theo người và hành lý.",
      "Không được vận chuyển theo hành lý: chất nổ; khí gas dễ cháy (gas nạp bật lửa...); chất lỏng dễ cháy (sơn, "
      "dung môi...); chất độc, chất lây nhiễm, chất phóng xạ. Súng, đạn và vũ khí như kiếm, dao không được mang theo "
      "người, hành lý xách tay. Sun PhuQuoc Airways dẫn chiếu Danh mục vật phẩm nguy hiểm cấm, hạn chế mang vào khu "
      "vực hạn chế, mang lên tàu bay ban hành kèm theo công văn số 25655/QLXNC-TTANHKQG ngày 21 tháng 9 năm 2026.",
      key="CAAV_DG", related=("CAAV_LITHIUM",))
    a(("VJ_CRAWL_014", "SPA_CRAWL_038"), "checkin_policy", "general", "domestic",
      "Giấy tờ tùy thân khi đi chuyến bay nội địa - Quy định chung",
      "Theo Thông tư số 14/2026/TT-BCA, áp dụng từ ngày 03/02/2026: khách Việt Nam dùng tài khoản định danh điện tử "
      "mức độ 2, CCCD/căn cước, hộ chiếu...; trẻ em dưới 14 tuổi dùng giấy khai sinh hoặc VNeID của bố/mẹ.",
      "Căn cứ Phụ lục IX ban hành kèm theo Thông tư số 14/2026/TT-BCA ngày 03 tháng 02 năm 2026 của Bộ trưởng Bộ Công "
      "an. Hành khách quốc tịch Việt Nam: tài khoản định danh điện tử mức độ 2; thông tin nhân thân trẻ em dưới 14 tuổi "
      "trong tài khoản định danh điện tử mức độ 2 của bố/mẹ/người giám hộ/người đi cùng; hộ chiếu, giấy thông hành, "
      "thẻ Căn cước công dân, thẻ căn cước; giấy khai sinh, trích lục (trẻ em dưới 14 tuổi); giấy chứng sinh (trẻ dưới "
      "02 tháng tuổi chưa có giấy khai sinh); giấy chứng minh của công an, quân đội; thẻ Đại biểu Quốc hội, thẻ Đảng "
      "viên, thẻ Nhà báo; giấy xác nhận nhân thân của công an (giá trị 30 ngày). Hành khách quốc tịch nước ngoài: hộ "
      "chiếu kèm giấy tờ cư trú, hoặc tài khoản định danh điện tử mức độ 2. Giấy tờ phải là bản chính còn giá trị "
      "hoặc bản điện tử có giá trị pháp lý; không chấp nhận giấy tờ không có ảnh (trừ giấy khai sinh, giấy chứng "
      "sinh, trích lục, căn cước cấp cho trẻ em dưới 06 tuổi...).",
      key="CAAV_ID_DOM", valid_from="2026-02-03", related=("VJ_CHECKIN_GEN_DOM_003",))
    a(("VJ_CRAWL_014", "SPA_CRAWL_038"), "checkin_policy", "general", "international",
      "Giấy tờ khi đi chuyến bay quốc tế - Quy định chung",
      "Xuất trình hộ chiếu, giấy thông hành hoặc giấy tờ có giá trị xuất nhập cảnh, kèm thị thực/miễn thị thực theo quy định.",
      "Hành khách trên chuyến bay quốc tế phải xuất trình hộ chiếu hoặc giấy thông hành hoặc giấy tờ khác có giá "
      "trị xuất, nhập cảnh theo quy định, cùng thị thực, giấy miễn thị thực, thẻ thường trú, thẻ tạm trú hoặc thẻ đi "
      "lại của doanh nhân APEC khi quốc gia đến yêu cầu. Thẻ căn cước/căn cước công dân chỉ dùng thay hộ chiếu nếu "
      "Việt Nam và quốc gia liên quan có điều ước, thỏa thuận cho phép.",
      key="CAAV_ID_INT", related=("VJ_CHECKIN_GEN_INT_002",))
    a(("VJ_CRAWL_025", "SPA_CRAWL_009"), "special_rules", "general", "all",
      "Dịch vụ tại sân bay khi chuyến bay bị chậm - Quy định chung",
      "Chậm từ 02 giờ: nước uống; từ 03 giờ: suất ăn; từ 06 giờ: bố trí nơi nghỉ (07:00-22:00) hoặc chỗ ngủ (22:00-07:00).",
      f"Theo {TT48}, hành khách đã có vé và xác nhận chỗ khi chuyến bay bị chậm, gián đoạn được phục vụ: chậm từ "
      "02 giờ - nước uống; chậm từ 03 giờ trở lên - ăn, uống; chậm từ 06 giờ trở lên trong khung 07:00 đến trước "
      "22:00 - bố trí nơi nghỉ phù hợp với điều kiện thực tế của cảng hàng không; chậm từ 06 giờ trở lên trong khung "
      "22:00 hôm trước đến trước 07:00 hôm sau - bố trí chỗ ngủ, nghỉ hoặc giải pháp thay thế nếu hành khách đồng ý.",
      key="CAAV_DELAY_SERVICE", valid_from="2026-07-01", related=("VJ_DELAY", "SPA_SPECIAL_GEN_ALL_003"))
    a(("VJ_CRAWL_025", "SPA_CRAWL_009"), "special_rules", "general", "all",
      "Bồi thường ứng trước không hoàn lại khi chậm kéo dài, hủy chuyến - Quy định chung",
      "Chuyến bay xuất phát từ Việt Nam: nội địa 220.000 - 440.000 VNĐ, quốc tế 28 - 165 USD theo độ dài chặng; "
      "yêu cầu trong 90 ngày, hãng chi trả trong 21 ngày.",
      f"Theo {TT48}. Mức bồi thường ứng trước không hoàn lại cho chuyến bay xuất phát trong lãnh thổ Việt Nam: "
      "nội địa dưới 500km: 220.000 VNĐ; từ 500km đến dưới 1.000km: 330.000 VNĐ; từ 1.000km trở lên: 440.000 VNĐ. "
      "Quốc tế xuất phát từ Việt Nam: dưới 1.000km: 28 USD; từ 1.000km đến dưới 2.500km: 55 USD; từ 2.500km đến "
      "dưới 5.000km: 88 USD; từ 5.000km trở lên: 165 USD. Chuyến bay chậm kéo dài sau đó bị hủy chỉ được bồi thường "
      "01 lần. Hành khách gửi yêu cầu không muộn hơn 90 ngày kể từ ngày dự kiến khởi hành; hãng thực hiện bồi thường "
      "trong 21 ngày kể từ ngày nhận yêu cầu. Phương thức: tiền mặt, chuyển khoản, thanh toán điện tử, hoặc vé miễn "
      "cước/phiếu thanh toán nếu hành khách đồng ý. Chuyến bay ngoài lãnh thổ Việt Nam: theo quy định nước sở tại.",
      key="CAAV_COMPENSATION", valid_from="2026-07-01", fee=None,
      related=("CAAV_COMP_EXEMPT", "VJ_REFUND_GEN_ALL_001", "SPA_REFUND_GEN_ALL_002"))
    a(("VJ_CRAWL_025", "SPA_CRAWL_009"), "special_rules", "general", "all",
      "Trường hợp hãng được miễn bồi thường ứng trước - Quy định chung",
      "Miễn bồi thường khi do thời tiết, an ninh, quyết định của cơ quan nhà nước, sự cố kỹ thuật trong khai thác..., "
      "hoặc đã thông báo hủy chuyến trước ít nhất 48 giờ.",
      f"Theo {TT48}. Hãng được miễn bồi thường ứng trước không hoàn lại khi: điều kiện thời tiết hoặc nguy cơ an "
      "ninh ảnh hưởng khai thác an toàn; chuyến bay không thể thực hiện theo quyết định của cơ quan nhà nước có thẩm "
      "quyền; cấp cứu hoặc tử vong sau khi đã lên tàu; tàu bay bị phá hoại; xung đột vũ trang, mất ổn định chính trị, "
      "đình công; kết cấu hạ tầng, dịch vụ bảo đảm hoạt động bay không đảm bảo; sự cố kỹ thuật trong quá trình khai "
      "thác tàu bay. Riêng hủy chuyến còn miễn khi: hành khách được đặt lại chỗ đi không sớm hơn 02 giờ và đến không "
      "muộn hơn 04 giờ so với chuyến bị hủy; đã thông báo hủy chuyến ít nhất trước 48 giờ; hành khách không đăng ký "
      "thông tin liên lạc. Chuyến bay chậm còn miễn khi hành khách được đặt lại chỗ đến không quá 04 giờ so với dự "
      "kiến, hoặc đã được xác nhận hoàn vé theo yêu cầu. Hành trình nhiều chặng: miễn nếu đến điểm cuối không quá 6 "
      "giờ so với dự kiến. Hành khách được vận chuyển miễn phí, vé giảm giá cho nhân viên/đại lý, hoặc tự nguyện "
      "từ bỏ xác nhận chỗ cũng không được bồi thường.",
      key="CAAV_COMP_EXEMPT", valid_from="2026-07-01")
    a(("VJ_CRAWL_025", "SPA_CRAWL_009"), "special_rules", "general", "all",
      "Hành khách bị từ chối vận chuyển do lỗi của hãng - Quy định chung",
      "Hãng thu xếp chuyến bay thay thế và bồi thường ứng trước không thấp hơn mức của Thông tư số 48/2026/TT-BXD.",
      f"Theo {TT48}. Hành khách đã có vé và xác nhận chỗ trên chuyến bay xuất phát trong lãnh thổ Việt Nam nhưng bị "
      "từ chối vận chuyển do lỗi của hãng (ví dụ số khách làm thủ tục vượt số ghế thực tế) được thu xếp chuyến bay "
      "thay thế và bồi thường ứng trước không hoàn lại không thấp hơn mức quy định. Hãng không phải bồi thường khi "
      "từ chối vận chuyển theo Luật Hàng không dân dụng Việt Nam: do tình trạng sức khỏe gây nguy hại cho chuyến "
      "bay; ngăn ngừa lây lan dịch bệnh; hành khách không chấp hành quy định an toàn, an ninh hàng không; gây mất "
      "trật tự, uy hiếp an toàn bay; say rượu, bia, chất kích thích không làm chủ được hành vi; vì lý do an ninh; "
      "theo yêu cầu của cơ quan nhà nước có thẩm quyền.",
      key="CAAV_DENIED_BOARDING", valid_from="2026-07-01", related=("CAAV_COMPENSATION", "SPA_REFUND_GEN_ALL_002"))
    a(("VJ_CRAWL_025", "SPA_CRAWL_009"), "ticket_change", "general", "all",
      "Thay đổi số hiệu chuyến bay được xem là hủy chuyến - Quy định chung",
      "Đổi số hiệu chuyến bay = hủy chuyến, trừ khi đổi để bảo đảm hoạt động bay hoặc theo yêu cầu cơ quan có thẩm quyền.",
      f"Theo {TT48}. Việc thay đổi số hiệu chuyến bay được xem là hủy chuyến, trừ trường hợp thay đổi số hiệu để "
      "bảo đảm hoạt động bay hoặc theo yêu cầu của cơ quan có thẩm quyền. Trường hợp ngoại trừ này mà làm thay đổi "
      "giờ khởi hành thì quyền lợi hành khách được xác định theo mức thay đổi giờ khởi hành trong chính sách đổi "
      "chuyến, hoàn vé của từng hãng.",
      key="CAAV_FLIGHT_NO_CHANGE", valid_from="2026-07-01",
      related=("CAAV_COMPENSATION", "VJ_CHANGE_GEN_ALL_002", "SPA_CHANGE_GEN_ALL_003"))


# ============================================================ kiểm tra & ghi file
def numbers(text):
    """Tập số đã chuẩn hóa: bỏ dấu phân cách nghìn và số 0 đầu ('07kg' -> '7', '1.519' -> '1519')."""
    out = set()
    for m in re.finditer(r"\d+(?:[.,]\d+)*", text):
        out.add(re.sub(r"[.,]", "", m.group()).lstrip("0") or "0")
    return out


def grounding_errors(al):
    errs = []
    for r in RECORDS[al]:
        src = set().union(*(numbers(doc_text(d)) for d in r["_docs"]))
        text = " ".join([r["title"], r["summary"], r["body"]])
        for f in ("weight_limit_kg", "fee_vnd"):
            if r[f] not in ("", 0):
                text += f" {int(float(r[f]))}"
        miss = numbers(text) - src
        if miss:
            errs.append((r["title"], sorted(miss)))
    return errs


def finalize(al):
    counters, keymap = defaultdict(int), {}
    for r in RECORDS[al]:
        route = r["route_scope"].replace("international", "INT").replace("domestic", "DOM").upper()
        prefix = f"{al}_{SVC[r['service']]}_{FARE[r['fare_class']]}_{route}"
        counters[prefix] += 1
        r["record_id"] = f"{prefix}_{counters[prefix]:03d}"
        if r["_key"]:
            keymap[r["_key"]] = r["record_id"]
    return keymap


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    vj_fare_table(); vj_fee_tables(); vj_prose()
    spa_fare_records(); spa_prose()
    caav()
    header = next(csv.reader(TEMPLATE.open(encoding="utf-8")))
    keymap = {}
    for al in RECORDS:
        keymap |= finalize(al)
    all_ids = {r["record_id"] for recs in RECORDS.values() for r in recs}
    bad = 0
    for al, fname in (("VJ", "policies_vietjet.csv"), ("SPA", "policies_sunphuquoc.csv"), ("CAAV", "caav_general.csv")):
        errs = grounding_errors(al)
        for title, miss in errs:
            print(f"  [số không có trong nguồn] {title}: {miss}")
        bad += len(errs)
        ids = [r["record_id"] for r in RECORDS[al]]
        assert len(ids) == len(set(ids)), "record_id trùng"
        for r in RECORDS[al]:
            missing = [k for k in r["_related"] if k not in keymap and k not in all_ids]
            assert not missing, (r["title"], missing)
            rel = [keymap.get(k, k) for k in r["_related"]]
            r["related_topics"] = ";".join(k for k in rel if k != r["record_id"])
        if not errs:
            with (POL / fname).open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
                w.writeheader()
                w.writerows(RECORDS[al])
        print(f"{AL_VI[al]}: {len(RECORDS[al])} records, {len(errs)} lỗi grounding -> {'đã ghi ' + fname if not errs else 'KHÔNG ghi'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

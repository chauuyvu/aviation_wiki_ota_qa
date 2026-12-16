"""Gộp dữ liệu crawl của Vietjet Air & Sun PhuQuoc Airways vào 1 file Excel có giải thích.

Đọc: data/raw/crawled/crawl_manifest.json + các file .txt (do scripts/crawl_airline_pages.py tạo)
Ghi: data/raw/crawled/crawled_airline_info.xlsx
Chạy: python scripts/build_crawled_excel.py
"""
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent))
from crawl_airline_pages import CATEGORY_VI, MIN_WORDS, OUT, ROOT  # noqa: E402

XLSX = OUT / "crawled_airline_info.xlsx"
EXCEL_CELL_MAX = 32000  # Excel giới hạn 32.767 ký tự/ô

F = "Arial"
H_FILL = PatternFill("solid", fgColor="1F4E78")
SEC_FILL = PatternFill("solid", fgColor="DDEBF7")
TOTAL_FILL = PatternFill("solid", fgColor="F2F2F2")
THIN = Border(*(Side(style="thin", color="BFBFBF"),) * 4)
WRAP_TOP = Alignment(wrap_text=True, vertical="top")

DATA_COLS = [  # (tiêu đề cột, độ rộng, giải thích cho sheet Giai_thich)
    ("STT", 6, "Số thứ tự dòng trong sheet."),
    ("doc_id", 15, "Mã tài liệu duy nhất. VJ_CRAWL_xxx = Vietjet Air, SPA_CRAWL_xxx = Sun PhuQuoc Airways. Cũng là tiền tố tên file trong thư mục."),
    ("category", 20, "Mã nhóm nghiệp vụ (tiếng Anh, viết thường) — dùng cho code ở bước 2B. Bảng tra mã ở cuối sheet này."),
    ("nhom_noi_dung", 30, "Tên nhóm nghiệp vụ bằng tiếng Việt cho dễ đọc (dịch từ cột category)."),
    ("title", 45, "Tiêu đề trang đúng như trên website của hãng."),
    ("source_url", 55, "Link trang web gốc mà khách hàng nhìn thấy (bấm vào để mở và đối chiếu)."),
    ("fetch_url", 55, "Địa chỉ máy thực sự tải dữ liệu. Vietjet: API nội dung (vietjetcms-api) mà chính website Vietjet gọi. Sun PhuQuoc: trùng với source_url."),
    ("raw_file", 55, "File gốc đã lưu trong repo (.html giữ nguyên định dạng bảng; .json cho FAQ Vietjet)."),
    ("text_file", 55, "File chữ sạch (.txt) đã bỏ menu, quảng cáo, footer — đây là file dùng cho bước 2B (nạp vào Wiki KB). Trùng cột local_file trong sources.csv."),
    ("captured_date", 13, "Ngày tải dữ liệu (YYYY-MM-DD). Chính sách hãng thay đổi theo thời gian nên phải ghi ngày."),
    ("language", 9, "Ngôn ngữ trang: vi = tiếng Việt."),
    ("so_tu", 9, "Số từ trong file .txt (đếm bằng Python, tách theo khoảng trắng). Dùng để đo khối lượng dữ liệu."),
    ("so_ky_tu", 11, "Số ký tự trong file .txt."),
    ("noi_dung", 90, "TOÀN BỘ nội dung chữ của trang (giống hệt file .txt). Một ô Excel chỉ chứa tối đa ~32.000 ký tự, nên trang dài hơn "
                     "(2 bản Điều lệ vận chuyển) được nối tiếp sang các cột 'noi_dung (phần 2)', 'noi_dung (phần 3)' ngay bên phải — đọc liền mạch từ trái sang phải."),
]


def style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(name=F, bold=True, color="FFFFFF")
        cell.fill = H_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = THIN


def data_sheet(wb, name, docs):
    ws = wb.create_sheet(name)
    for i, (h, w, _) in enumerate(DATA_COLS, 1):
        ws.cell(row=1, column=i, value=h)
        ws.column_dimensions[get_column_letter(i)].width = w
    style_header(ws, 1, len(DATA_COLS))
    for r, d in enumerate(docs, 2):
        text = (ROOT / d["local_file"]).read_text(encoding="utf-8")
        parts = [text[i:i + EXCEL_CELL_MAX] for i in range(0, len(text), EXCEL_CELL_MAX)] or [""]
        vals = [r - 1, d["doc_id"], d["category"], CATEGORY_VI.get(d["category"], "Thông tin chung"), d["title"],
                d["source_url"], d["fetch_url"], d["raw_file"], d["local_file"], d["captured_date"], "vi",
                d["words"], d["chars"], *parts]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = Font(name=F, size=10)
            cell.alignment = WRAP_TOP
            cell.border = THIN
        link = ws.cell(row=r, column=6)
        link.hyperlink = d["source_url"]
        link.font = Font(name=F, size=10, color="0563C1", underline="single")
        for c in (12, 13):
            ws.cell(row=r, column=c).number_format = "#,##0"
        ws.row_dimensions[r].height = 60
    for c in range(len(DATA_COLS) + 1, ws.max_column + 1):  # cột nối tiếp cho trang quá dài
        ws.cell(row=1, column=c, value=f"noi_dung (phần {c - len(DATA_COLS) + 1})")
        ws.column_dimensions[get_column_letter(c)].width = 90
    style_header(ws, 1, ws.max_column)
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ws.max_column)}{len(docs) + 1}"
    return ws


def summary_sheet(wb, categories):
    ws = wb.create_sheet("Tong_hop")
    ws["A1"] = "TỔNG HỢP KHỐI LƯỢNG DỮ LIỆU CRAWL (tự tính bằng công thức từ 2 sheet dữ liệu)"
    ws["A1"].font = Font(name=F, bold=True, size=13)

    hdr = ["Hãng bay", "Số tài liệu", "Tổng số từ", "TB số từ / tài liệu", "Tổng số ký tự", "Số tài liệu FAQ"]
    for i, h in enumerate(hdr, 1):
        ws.cell(row=3, column=i, value=h)
    style_header(ws, 3, len(hdr))
    for r, (label, sh) in enumerate([("Vietjet Air", "Vietjet_Air"), ("Sun PhuQuoc Airways", "Sun_PhuQuoc")], 4):
        ws.cell(row=r, column=1, value=label)
        ws.cell(row=r, column=2, value=f"=COUNTA({sh}!B:B)-1")
        ws.cell(row=r, column=3, value=f"=SUM({sh}!L:L)")
        ws.cell(row=r, column=4, value=f"=IF(B{r}>0,C{r}/B{r},0)")
        ws.cell(row=r, column=5, value=f"=SUM({sh}!M:M)")
        ws.cell(row=r, column=6, value=f'=COUNTIF({sh}!C:C,"faq")')
    ws["A6"] = "TỔNG CỘNG"
    for col in "BCEF":
        ws[f"{col}6"] = f"=SUM({col}4:{col}5)"
    ws["D6"] = "=IF(B6>0,C6/B6,0)"
    for r in (4, 5, 6):
        for c in range(1, 7):
            cell = ws.cell(row=r, column=c)
            cell.font = Font(name=F, bold=(r == 6))
            cell.border = THIN
            if r == 6:
                cell.fill = TOTAL_FILL
            if c > 1:
                cell.number_format = "#,##0"

    ws["A9"] = "THEO NHÓM NGHIỆP VỤ"
    ws["A9"].font = Font(name=F, bold=True, size=12)
    hdr2 = ["category (mã)", "Nhóm nội dung", "Vietjet: số tài liệu", "Sun PhuQuoc: số tài liệu",
            "Tổng số tài liệu", "Vietjet: số từ", "Sun PhuQuoc: số từ", "Tổng số từ"]
    for i, h in enumerate(hdr2, 1):
        ws.cell(row=10, column=i, value=h)
    style_header(ws, 10, len(hdr2))
    first = 11
    for r, cat in enumerate(categories, first):
        ws.cell(row=r, column=1, value=cat)
        ws.cell(row=r, column=2, value=CATEGORY_VI.get(cat, "Thông tin chung"))
        ws.cell(row=r, column=3, value=f"=COUNTIF(Vietjet_Air!$C:$C,$A{r})")
        ws.cell(row=r, column=4, value=f"=COUNTIF(Sun_PhuQuoc!$C:$C,$A{r})")
        ws.cell(row=r, column=5, value=f"=C{r}+D{r}")
        ws.cell(row=r, column=6, value=f"=SUMIF(Vietjet_Air!$C:$C,$A{r},Vietjet_Air!$L:$L)")
        ws.cell(row=r, column=7, value=f"=SUMIF(Sun_PhuQuoc!$C:$C,$A{r},Sun_PhuQuoc!$L:$L)")
        ws.cell(row=r, column=8, value=f"=F{r}+G{r}")
    last = first + len(categories) - 1
    tr = last + 1
    ws.cell(row=tr, column=1, value="TỔNG CỘNG")
    for c in range(3, 9):
        col = get_column_letter(c)
        ws.cell(row=tr, column=c, value=f"=SUM({col}{first}:{col}{last})")
    for r in range(first, tr + 1):
        for c in range(1, 9):
            cell = ws.cell(row=r, column=c)
            cell.font = Font(name=F, bold=(r == tr))
            cell.border = THIN
            if r == tr:
                cell.fill = TOTAL_FILL
            if c > 2:
                cell.number_format = "#,##0"
    ws.cell(row=tr + 2, column=1, value="Kiểm tra chéo:")
    ws.cell(row=tr + 2, column=2,
            value=f'=IF(AND(E{tr}=B6,H{tr}=C6),"KHỚP — tổng theo nhóm bằng tổng theo hãng","LỆCH — kiểm tra lại cột category")')
    for c in (1, 2):
        ws.cell(row=tr + 2, column=c).font = Font(name=F, bold=True)
    for col, w in zip("ABCDEFGH", (24, 52, 20, 22, 16, 16, 18, 14)):
        ws.column_dimensions[col].width = w
    return ws


def errors_sheet(wb, errors):
    ws = wb.create_sheet("Loi_va_bo_qua")
    hdr = ["Hãng", "Trang / nhóm trang", "Loại", "Lý do"]
    for i, h in enumerate(hdr, 1):
        ws.cell(row=1, column=i, value=h)
    style_header(ws, 1, 4)
    rows = [(a, u, "Tải được nhưng loại", f"{msg}. Nội dung chính nằm trong ảnh nên không có chữ để dùng; "
             "thông tin tương ứng đã có ở trang khác (vd. Quy định hành lý).") for a, u, msg in errors]
    rows += [  # các nhóm trang cố ý KHÔNG thu thập (lọc khi chọn URL)
        ("vietjet_air", "/vi/pages/* (≈4.000 bài trong sitemap)", "Cố ý bỏ qua",
         "Đa số là tin tức, khuyến mãi, cẩm nang du lịch — không phải quy định chính thức. Chỉ lấy vài bài quy định "
         "(chất lỏng, trọng lượng xách tay) và các trang menu 'Quy định, Chính sách', 'Dịch vụ khác', 'Dịch vụ cao cấp'."),
        ("vietjet_air", "Cookies, Quyền riêng tư, Quà lưu niệm, Hàng miễn thuế, Dịch vụ hàng hóa, Đại lý, Nhà đầu tư, Tuyển dụng",
         "Cố ý bỏ qua", "Không liên quan tới hỏi–đáp vé/hành lý/thủ tục của hành khách."),
        ("vietjet_air", "Điều lệ vận chuyển - Vietjet Thái Lan", "Cố ý bỏ qua",
         "Thuộc hãng Thai Vietjet (pháp nhân khác), không phải Vietjet Air."),
        ("vietjet_air", "e-Forms, Tìm vật phẩm bỏ quên, Săn vé giá rẻ", "Cố ý bỏ qua",
         "Là công cụ/biểu mẫu tương tác, không có nội dung chính sách."),
        ("sun_phuquoc_airways", "explore/offers, travel-guide, loyalty, elevate-experience, about-us",
         "Cố ý bỏ qua", "Khuyến mãi, blog, khách sạn/khu vui chơi, chương trình hội viên, tin công ty — không phải quy định."),
        ("sun_phuquoc_airways", "legal/cookies-policy, privacy-policy, withdrawal-of-data-sharing, conditions-of-cargo-carriage",
         "Cố ý bỏ qua", "Chính sách dữ liệu cá nhân & vận chuyển hàng hóa — ngoài phạm vi hỏi–đáp hành khách."),
        ("sun_phuquoc_airways", "additional-services: esim, vận chuyển hoa đào/mai, vé Sun World", "Cố ý bỏ qua",
         "Sản phẩm bán kèm không phải dịch vụ bay."),
    ]
    for r, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = Font(name=F, size=10)
            cell.alignment = WRAP_TOP
            cell.border = THIN
    for col, w in zip("ABCD", (20, 60, 20, 90)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    return ws


def guide_sheet(wb, captured_date, categories):
    ws = wb.create_sheet("Giai_thich", 0)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 120
    rows = [
        ("title", "GIẢI THÍCH FILE DỮ LIỆU CRAWL — VIETJET AIR & SUN PHUQUOC AIRWAYS"),
        ("", f"Bước 2A-Real, 2 mục đầu của checklist 3.1 trong PROJECT_WORKFLOW.md. Ngày thu thập: {captured_date}. Người phụ trách: Lưu Gia Huy."),
        ("sec", "1. FILE NÀY ĐỂ LÀM GÌ?"),
        ("Mục đích", "Thu thập (crawl) toàn bộ trang CHÍNH SÁCH CHÍNH THỨC trên website của 2 hãng (hành lý, điều kiện vé, phí, hoàn/đổi vé, "
                     "check-in, giấy tờ, dịch vụ đặc biệt, FAQ...) và lưu lại thành văn bản sạch. Đây là 'nguyên liệu thô' để bước 2B "
                     "biến thành các trang Wiki tri thức và để trích ra 300 policy records + 100 FAQ."),
        ("Nói ngắn gọn", "Mỗi dòng trong sheet Vietjet_Air / Sun_PhuQuoc = 1 trang web của hãng đã được tải về, kèm link gốc, "
                         "đường dẫn file đã lưu, số từ và toàn bộ nội dung chữ."),
        ("File tổng hợp", "Đây là FILE DUY NHẤT chứa đủ 100% dữ liệu crawl của cả 2 hãng (không cắt chữ nào). "
                          "Các file .txt/.html trong thư mục chỉ là bản lưu từng trang riêng lẻ để code đọc."),
        ("sec", "2. KẾT QUẢ (tự cập nhật theo sheet Tong_hop)"),
        ("Vietjet Air", '="Đã thu thập "&Tong_hop!B4&" tài liệu, tổng "&Tong_hop!C4&" từ (trong đó "&Tong_hop!F4&" tài liệu là nhóm FAQ)."'),
        ("Sun PhuQuoc Airways", '="Đã thu thập "&Tong_hop!B5&" tài liệu, tổng "&Tong_hop!C5&" từ (trong đó "&Tong_hop!F5&" tài liệu là nhóm FAQ)."'),
        ("Tổng cộng", '="Tổng "&Tong_hop!B6&" tài liệu, "&Tong_hop!C6&" từ."'),
        ("sec", "3. CÁC SHEET TRONG FILE"),
        ("Giai_thich", "Sheet này — đọc trước tiên."),
        ("Tong_hop", "Bảng đếm tự động bằng công thức Excel: số tài liệu, số từ theo từng hãng và theo từng nhóm nghiệp vụ. "
                     "Nếu sửa/xóa dòng ở 2 sheet dữ liệu thì số liệu ở đây tự đổi theo. Ô 'Kiểm tra chéo' báo KHỚP nếu 2 cách đếm cho cùng kết quả."),
        ("Vietjet_Air", "Danh sách tài liệu đã crawl của Vietjet Air (mã VJ_CRAWL_xxx)."),
        ("Sun_PhuQuoc", "Danh sách tài liệu đã crawl của Sun PhuQuoc Airways (mã SPA_CRAWL_xxx)."),
        ("Loi_va_bo_qua", "Trang tải lỗi/bị loại và các nhóm trang CỐ Ý không lấy, kèm lý do — để thầy/bạn cùng nhóm biết phạm vi thu thập là có chủ đích, không phải bị sót."),
        ("sec", "4. MÌNH ĐÃ LÀM NHƯ THẾ NÀO? (từng bước)"),
        ("Bước 1 — Đọc yêu cầu", "Đọc PROJECT_WORKFLOW.md mục 3.2 (danh sách trang cần lấy) và 3.3.A (quy chuẩn: lưu vào data/raw/crawled/<hãng>/ "
                                 "và ghi nhật ký vào sources.csv với 8 cột doc_id, airline, category, title, source_url, local_file, captured_date, language)."),
        ("Bước 2 — Kiểm tra được phép crawl", "Đọc robots.txt của 2 website. Vietjet không cấm gì. Sun PhuQuoc chỉ cấm /payment, /traveler, /vat-invoice và "
                                               "các đường dẫn nội bộ — mình không đụng tới các đường dẫn này. Script nghỉ 1 giây giữa 2 lần tải để không làm phiền server."),
        ("Bước 3 — Vietjet Air", "Website vietjetair.com là ứng dụng React: tải HTML về chỉ thấy khung trống, nội dung được trình duyệt gọi từ "
                                 "API vietjetcms-api.vietjetair.com. Mình tìm ra API này trong file JavaScript của trang, rồi gọi thẳng: "
                                 "/post/<slug> để lấy từng trang chính sách, /faq/categories + /faqs để lấy toàn bộ câu hỏi thường gặp. "
                                 "Danh sách trang được chọn tay từ menu chân trang 'Quy định, Chính sách', 'Dịch vụ khác', 'Chuyến bay', "
                                 "'Dịch vụ cao cấp' và vài bài quy định trong sitemap (chất lỏng, trọng lượng xách tay)."),
        ("Bước 4 — Sun PhuQuoc Airways", "Website sunphuquocairways.com trả về HTML có sẵn nội dung. Mình đọc sitemap tiếng Việt (421 link), "
                                         "lọc giữ các mục chính sách: ticket-info (điều kiện giá vé theo từng tuyến, phí, đổi/hoàn, sửa tên, dịch vụ bổ sung), "
                                         "travel-info (hành lý, giấy tờ & quy định nhập cảnh từng nước, check-in, dịch vụ đặc biệt, phòng chờ), "
                                         "legal (điều lệ vận chuyển, điều khoản hoàn/hủy/đổi, thanh toán), support-center (FAQ, hướng dẫn) và trang giới thiệu hạng ghế."),
        ("Bước 5 — Làm sạch nội dung", "Bỏ phần lặp lại trên mọi trang (thanh menu, khung tìm chuyến bay, footer, script). Mỗi hàng của bảng "
                                       "(vd. bảng phí đổi vé theo hạng) được ghi thành 1 dòng dạng 'ô 1 | ô 2 | ô 3' để không mất cấu trúc bảng. "
                                       "FAQ Vietjet được ghi theo cặp 'Hỏi: … / Đáp: …'."),
        ("Bước 5b — Lấy nội dung tab ẩn (Sun PhuQuoc)", "Nhiều trang Sun PhuQuoc giấu nội dung trong tab/accordion chỉ hiện khi bấm "
                                                      "(vd. bảng điều kiện vé Business/Premium Economy, câu trả lời FAQ, các bản quy định cũ). "
                                                      "HTML tải về không có sẵn phần này, nhưng dữ liệu nằm trong khối JSON __NEXT_DATA__ của trang. "
                                                      "Script đọc khối JSON đó, lấy các đoạn chưa xuất hiện trên trang và nối vào cuối file .txt "
                                                      "với nhãn '[Tab ẩn: đường dẫn tab]' (trong .html là thẻ <section data-source=\"__NEXT_DATA__\">)."),
        ("Bước 6 — Kiểm tra chất lượng", f"Trang nào sau khi làm sạch còn dưới {MIN_WORDS} từ (tức là nội dung chủ yếu là ảnh hoặc chỉ là link) "
                                          "thì bị loại và ghi vào sheet Loi_va_bo_qua. Trang menu 'Điều lệ vận chuyển' của Vietjet chỉ là mục lục, "
                                          "nên mình lấy thẳng bản điều lệ đầy đủ mà nó trỏ tới."),
        ("Bước 7 — Lưu kết quả", "Mỗi trang lưu 2 file: file gốc (.html, hoặc .json cho FAQ Vietjet) và file chữ sạch (.txt). Ghi sources.csv "
                                 "đúng 8 cột theo quy chuẩn, crawl_manifest.json (thêm số từ, link API), và xuất file Excel này."),
        ("sec", "5. THƯ MỤC & FILE TRONG REPO"),
        ("data/raw/crawled/vietjet/", "VJ_CRAWL_xxx_<tên-trang>.html (gốc) + .txt (chữ sạch); FAQ: VJ_CRAWL_xxx_faq_<nhóm>.json + .txt"),
        ("data/raw/crawled/sun_phuquoc/", "SPA_CRAWL_xxx_<đường-dẫn-trang>.html (phần nội dung chính của trang) + .txt (chữ sạch)"),
        ("data/raw/crawled/sources.csv", "Nhật ký nguồn — đúng 8 cột theo quy chuẩn 3.3.A, mỗi dòng 1 tài liệu."),
        ("data/raw/crawled/crawl_manifest.json", "Bản đầy đủ hơn của sources.csv (thêm fetch_url, raw_file, số từ, danh sách lỗi) cho script đọc."),
        ("scripts/crawl_airline_pages.py", "Script crawl. Chạy lại: python scripts/crawl_airline_pages.py (≈3 phút) — sẽ xóa kết quả cũ và tải mới."),
        ("scripts/build_crawled_excel.py", "Script tạo file Excel này từ kết quả crawl: python scripts/build_crawled_excel.py"),
        ("sec", "6. Ý NGHĨA TỪNG CỘT (sheet Vietjet_Air và Sun_PhuQuoc)"),
        *[(h, desc) for h, _, desc in DATA_COLS],
        ("sec", "7. BẢNG MÃ NHÓM NGHIỆP VỤ (cột category)"),
        *[(c, CATEGORY_VI.get(c, "Thông tin chung (điều khoản đặt chỗ, hướng dẫn đặt vé...)")) for c in categories],
        ("sec", "8. LƯU Ý / HẠN CHẾ CẦN BIẾT"),
        ("Bảng có ô gộp", "Ở file .txt, bảng có ô gộp (vd. 1 ô '7kg' áp dụng chung cho 2 hạng vé) sẽ có ít cột hơn hàng tiêu đề. "
                          "Khi điền policy records, nếu thấy cột bị lệch hãy mở file .html gốc (giữ nguyên ô gộp) hoặc link source_url để đối chiếu."),
        ("Nội dung trong ảnh", "Một số thông tin hãng chỉ đăng dạng ảnh (vd. bảng giá mua trước hành lý Vietjet) — script không đọc được chữ trong ảnh."),
        ("Ngày hiệu lực", "Nhiều trang ghi 'Áp dụng từ ngày …' và có cả bảng quy định cũ lẫn mới (vd. điều kiện vé nội địa Sun PhuQuoc có 2 giai đoạn). "
                          "Khi tạo policy records cần tách theo valid_from / valid_to."),
        ("Website thay đổi", "Dữ liệu đúng tại ngày captured_date. Hãng có thể sửa chính sách bất cứ lúc nào; chạy lại script để cập nhật."),
        ("Số từ", "Đếm theo khoảng trắng trên file .txt — là số liệu ước lượng volume. Số token/chunk chính xác sẽ do Volume Profiler (bước A1) đo."),
        ("sec", "9. BƯỚC TIẾP THEO"),
        ("Đã làm", "Mục 3-4 checklist 3.1: policy records đã chuẩn hóa từ dữ liệu này — xem data/raw/policies/policies_records.xlsx."),
        ("Tiếp theo", "faq_vietjet.csv, faq_sunphuquoc.csv (~50 câu mỗi hãng) — mục 5-6 của checklist 3.1."),
    ]
    for r, (a, b) in enumerate(rows, 1):
        if a == "title":
            ws.cell(row=r, column=1, value=b).font = Font(name=F, bold=True, size=14, color="1F4E78")
            continue
        if a == "sec":
            ws.cell(row=r, column=1, value=b)
            for c in (1, 2):
                ws.cell(row=r, column=c).fill = SEC_FILL
                ws.cell(row=r, column=c).font = Font(name=F, bold=True, size=12)
            continue
        ca, cb = ws.cell(row=r, column=1, value=a), ws.cell(row=r, column=2, value=b)
        ca.font = Font(name=F, bold=True)
        cb.font = Font(name=F)
        ca.alignment = cb.alignment = WRAP_TOP
    return ws


def main():
    m = json.loads((OUT / "crawl_manifest.json").read_text(encoding="utf-8"))
    docs = [{**d, "captured_date": m["captured_date"]} for d in m["docs"]]
    vj = [d for d in docs if d["airline"] == "vietjet_air"]
    spa = [d for d in docs if d["airline"] == "sun_phuquoc_airways"]
    categories = [c for c in CATEGORY_VI if any(d["category"] == c for d in docs)]
    categories += sorted({d["category"] for d in docs} - set(categories))

    wb = Workbook()
    wb.remove(wb.active)
    data_sheet(wb, "Vietjet_Air", vj)
    data_sheet(wb, "Sun_PhuQuoc", spa)
    summary_sheet(wb, categories)
    errors_sheet(wb, m["errors"])
    guide_sheet(wb, m["captured_date"], categories)
    wb.move_sheet("Tong_hop", offset=-2)  # thứ tự: Giai_thich, Tong_hop, Vietjet_Air, Sun_PhuQuoc, Loi_va_bo_qua
    wb.calculation.fullCalcOnLoad = True  # Excel tự tính công thức khi mở file
    wb.save(XLSX)
    print(f"Đã ghi {XLSX.relative_to(ROOT)}: {len(vj)} Vietjet + {len(spa)} Sun PhuQuoc, sheets={wb.sheetnames}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

"""Xuất 2 file policy CSV ra 1 file Excel dễ đọc, có sheet giải thích: data/raw/policies/policies_records.xlsx.
CSV vẫn là bản chuẩn cho code; Excel chỉ để người đọc/đối chiếu. Chạy sau build_policy_records.py."""
import csv
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).parent))
from build_crawled_excel import F, SEC_FILL, THIN, TOTAL_FILL, WRAP_TOP, style_header  # noqa: E402
from build_policy_records import POL, ROOT  # noqa: E402

XLSX = POL / "policies_records.xlsx"
SHEETS = [("Vietjet_Air", "policies_vietjet.csv"), ("Sun_PhuQuoc", "policies_sunphuquoc.csv"), ("CAAV_chung", "caav_general.csv")]
COLS = [  # (cột, độ rộng, giải thích)
    ("record_id", 30, "Mã record duy nhất: <HÃNG>_<NGHIỆP VỤ>_<HẠNG VÉ>_<TUYẾN>_<số thứ tự>. VD: VJ_CHANGE_ECO_ALL_001."),
    ("airline", 18, "vietjet_air hoặc sun_phuquoc_airways."),
    ("service", 17, "Nghiệp vụ, đúng 6 giá trị của schema: carry_on_baggage (xách tay), checked_baggage (ký gửi, kể cả quá cước/quá khổ), "
                    "ticket_change (đổi chuyến/đổi tên/nâng hạng), ticket_refund (hoàn vé, bảo lưu, no-show), checkin_policy (làm thủ tục, ưu tiên, "
                    "giấy tờ), special_rules (dịch vụ đặc biệt, ghế, phòng chờ, thuế phí, phụ thu)."),
    ("fare_class", 20, "Hạng vé THẬT của hãng. Vietjet: eco, deluxe, skyboss, skyboss_business. Sun PhuQuoc: economy_lite, economy_classic, "
                       "economy_flex, economy_plus, premium_economy_plus, premium_economy_flex, business_elite, business_prime. "
                       "general = áp dụng cho mọi hạng vé."),
    ("route_scope", 24, "Phạm vi đường bay. Phần đầu là 1 trong 3 giá trị schema (domestic / international / all), phần sau dấu _ là vùng cụ thể. "
                        "Vietjet: all_lt7h = Nhóm 1 (nội địa + quốc tế dưới 7 tiếng), international_ge7h = Nhóm 2 (từ 7 tiếng, Úc/Kazakhstan/Châu Âu), "
                        "international_sea = Đông Nam Á, ... Sun PhuQuoc: international_jp = Việt Nam–Nhật Bản (cả 2 chiều), international_sea = Đông Nam Á..."),
    ("valid_from", 12, "Ngày bắt đầu hiệu lực (YYYY-MM-DD) lấy từ câu 'Áp dụng từ ngày …' trên trang. Trống = trang không ghi ngày."),
    ("valid_to", 12, "Ngày hết hiệu lực. TRỐNG = đang hiệu lực, chưa có ngày kết thúc. Có ngày = bản cũ (hoặc chương trình có thời hạn)."),
    ("status", 11, "active = đang áp dụng; superseded = đã hết hiệu lực/bị thay thế (valid_to < ngày thu thập)."),
    ("title", 45, "Tiêu đề trang Wiki tương lai: nghiệp vụ - hãng - hạng vé (tuyến)."),
    ("summary", 55, "Tóm tắt 1-2 câu để hiển thị nhanh / trả lời ngắn."),
    ("body", 90, "Nội dung đầy đủ. Với record sinh từ bảng, nội dung ô được chép NGUYÊN VĂN từ bảng của hãng."),
    ("weight_limit_kg", 10, "Giới hạn kg (chỉ điền khi record có đúng 1 mức kg rõ ràng)."),
    ("dimensions_cm", 12, "Kích thước tối đa (dài x rộng x cao, hoặc tổng 3 chiều như '158cm')."),
    ("fee_vnd", 12, "Phí bằng VND (số nguyên). Chỉ điền khi record có ĐÚNG 1 mức phí VND; 0 = miễn phí. Phí ngoại tệ (USD, JPY...) "
                    "hoặc nhiều mức phí thì để trống và ghi chi tiết trong body."),
    ("refundable", 10, "True/False: có được hoàn tiền không. Trống = có điều kiện (vd. Vietjet Nhóm 1 chỉ hoàn cho hành trình Ấn Độ)."),
    ("changeable", 10, "True/False: có được đổi không (đổi chuyến hoặc đổi tên tùy record)."),
    ("deadline_min", 10, "Hạn chót tính bằng PHÚT trước giờ khởi hành. VD 180 = phải làm trước 3 giờ; 40 = quầy đóng 40 phút trước giờ bay."),
    ("related_topics", 30, "Mã các record liên quan (cách nhau bằng ;) — sẽ thành liên kết giữa các trang Wiki. Chỉ trỏ tới record có thật trong file."),
    ("source_url", 50, "Link trang gốc của hãng để đối chiếu. Record gộp nhiều trang (2 chiều bay) thì các link nối bằng ;."),
    ("captured_date", 12, "Ngày thu thập dữ liệu."),
]
SERVICES = ["carry_on_baggage", "checked_baggage", "ticket_change", "ticket_refund", "checkin_policy", "special_rules"]


def data_sheet(wb, name, rows):
    ws = wb.create_sheet(name)
    for c, (h, w, _) in enumerate(COLS, 1):
        ws.cell(row=1, column=c, value=h)
        ws.column_dimensions[ws.cell(row=1, column=c).column_letter].width = w
    style_header(ws, 1, len(COLS))
    for r, row in enumerate(rows, 2):
        for c, (h, _, _) in enumerate(COLS, 1):
            v = row[h]
            if h in ("weight_limit_kg", "fee_vnd", "deadline_min") and v != "":
                v = float(v) if h == "weight_limit_kg" else int(v)
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = Font(name=F, size=10)
            cell.alignment = WRAP_TOP
            cell.border = THIN
            if h == "fee_vnd":
                cell.number_format = "#,##0"
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions


def summary_sheet(wb):
    ws = wb.create_sheet("Tong_hop")
    ws["A1"] = "SỐ POLICY RECORDS THEO NGHIỆP VỤ (công thức COUNTIF, tự cập nhật khi sửa 2 sheet dữ liệu)"
    ws["A1"].font = Font(name=F, bold=True, size=13)
    head = ["service", "Vietjet_Air", "Sun_PhuQuoc", "Tổng"]
    for c, h in enumerate(head, 1):
        ws.cell(row=3, column=c, value=h)
    style_header(ws, 3, 4)
    for i, s in enumerate(SERVICES + ["TỔNG", "  trong đó active", "  trong đó superseded"], 4):
        r = i
        ws.cell(row=r, column=1, value=s)
        for c, sh in ((2, "Vietjet_Air"), (3, "Sun_PhuQuoc")):
            if s == "TỔNG":
                f = f"=SUM({'BC'[c - 2]}4:{'BC'[c - 2]}9)"
            elif s.strip().startswith("trong đó"):
                f = f'=COUNTIF({sh}!H:H,"{s.split()[-1]}")'
            else:
                f = f'=COUNTIF({sh}!C:C,A{r})'
            ws.cell(row=r, column=c, value=f)
        ws.cell(row=r, column=4, value=f"=B{r}+C{r}")
        for c in range(1, 5):
            cell = ws.cell(row=r, column=c)
            cell.font = Font(name=F, bold=(s == "TỔNG"))
            cell.border = THIN
            if s == "TỔNG":
                cell.fill = TOTAL_FILL
    ws["A14"] = "Kiểm tra chéo: tổng theo nghiệp vụ = số dòng dữ liệu?"
    ws["A14"].font = Font(name=F, bold=True)
    ws["B14"] = '=IF(AND(B10=COUNTA(Vietjet_Air!A:A)-1,C10=COUNTA(Sun_PhuQuoc!A:A)-1),"KHỚP","LỆCH")'
    for col, w in zip("ABCD", (34, 14, 14, 10)):
        ws.column_dimensions[col].width = w


def guide_sheet(wb, counts, captured):
    ws = wb.create_sheet("Giai_thich", 0)
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 120
    rows = [
        ("title", "GIẢI THÍCH FILE POLICY RECORDS — VIETJET AIR & SUN PHUQUOC AIRWAYS"),
        ("", f"Mục 3-4 checklist 3.1 (Giai đoạn 2A-Real) trong PROJECT_WORKFLOW.md. Dữ liệu thu thập ngày {captured}. Người làm: Lưu Gia Huy."),
        ("sec", "1. POLICY RECORD LÀ GÌ?"),
        ("Định nghĩa", "Mỗi dòng = 1 quy định nhỏ, rõ ràng của hãng, gắn với 1 nghiệp vụ + 1 hạng vé + 1 phạm vi tuyến + 1 khoảng thời gian hiệu lực. "
                       "VD: 'Phí đổi vé hạng Economy Flex chặng Việt Nam - Nhật Bản'. Ở bước 2B, mỗi record sẽ thành 1 trang Wiki có infobox."),
        ("Khác file crawl thế nào", "File crawl (crawled_airline_info.xlsx) là nguyên văn từng trang web dài. File này cắt các trang đó thành "
                                    "từng quy định riêng và điền vào các cột có cấu trúc (kg, phí, hạn chót, hạng vé...) để máy tra cứu được."),
        ("File chuẩn cho code", "data/raw/policies/policies_vietjet.csv và policies_sunphuquoc.csv (UTF-8, đúng 20 cột của policies_template.csv). "
                                "File Excel này chỉ để đọc — sửa dữ liệu thì sửa script rồi chạy lại, không sửa tay CSV."),
        ("sec", "2. KẾT QUẢ"),
        ("Vietjet Air", f"{counts['Vietjet_Air']} records (xem sheet Tong_hop để thấy chia theo nghiệp vụ)."),
        ("Sun PhuQuoc Airways", f"{counts['Sun_PhuQuoc']} records."),
        ("Quy định chung CAAV", f"{counts['CAAV_chung']} records (sheet CAAV_chung, file caav_general.csv, airline = caav_general) — mục 7 checklist. "
                                "Chỉ lấy quy định mà CẢ 2 hãng công bố giống nhau hoặc ghi rõ căn cứ văn bản nhà nước (Thông tư 14/2026/TT-BCA về giấy tờ, "
                                "Thông tư 48/2026/TT-BXD về chậm/hủy chuyến và bồi thường). Điểm 2 hãng khác nhau (giờ đóng cửa ra tàu bay, chất lỏng nội địa, "
                                "số thiết bị pin tối đa, ngưỡng hoàn vé khi chậm) là chính sách riêng của hãng nên không đưa vào. "
                                "Cột related_topics của CAAV = các record của 2 hãng chịu quy định đó chi phối (cạnh KG governed_by)."),
        ("Kiểm tra số liệu", "Script tự kiểm tra: MỌI con số trong title/summary/body và cột kg/phí đều phải xuất hiện trong trang nguồn đã crawl. "
                             "Kết quả: 0 số bịa/sai. Các record viết tay còn được đối chiếu từng câu với văn bản gốc."),
        ("sec", "3. MÌNH ĐÃ LÀM NHƯ THẾ NÀO?"),
        ("Cách 1 — Tự động từ bảng", "Các bảng trên web (điều kiện vé theo hạng, bảng phí theo vùng) được đọc từ file .html gốc, trải ô gộp, rồi "
                                     "mỗi ô (hạng vé × nghiệp vụ × tuyến) thành 1 record, nội dung chép nguyên văn. "
                                     "Vietjet: bảng Điều kiện vé (4 hạng × 2 nhóm tuyến) + bảng Phí và lệ phí (hành lý, ghế, đổi vé, bảo lưu, hoàn vé, "
                                     "đến muộn, bỏ chỗ, phụ thu xăng dầu...). Sun PhuQuoc: bảng điều kiện vé nội địa (3 phiên bản) và 18 trang "
                                     "điều kiện vé quốc tế, kể cả bảng Business/Premium Economy nằm trong tab ẩn."),
        ("Cách 2 — Viết tay từ văn bản", "Quy định dạng đoạn văn (kích thước hành lý, pin lithium, check-in, giấy tờ, phụ nữ có thai, trẻ đi một mình, "
                                         "thú cưng, bồi thường chậm chuyến...) được tóm tắt thành record, giữ đúng con số và điều kiện của hãng."),
        ("Gộp 2 nhóm tuyến Vietjet", "Nếu Nhóm 1 và Nhóm 2 có nội dung giống hệt nhau thì gộp thành 1 record route_scope = all; khác nhau thì tách 2 record."),
        ("Gộp 2 chiều bay Sun PhuQuoc", "Mỗi thị trường quốc tế có 2 trang (VD: Việt Nam đi Nhật Bản / Nhật Bản đi Việt Nam, tính phí bằng USD và JPY). "
                                         "Mình gộp 2 chiều vào 1 record, body ghi rõ từng chiều và ngày áp dụng của chiều đó; valid_from = ngày muộn nhất."),
        ("Phiên bản cũ", "Bản quy định cũ vẫn giữ (status = superseded, có valid_to) để hệ thống trả lời được câu hỏi theo thời gian, "
                         "VD điều kiện vé nội địa Sun PhuQuoc giai đoạn 15/10/2025-04/12/2025, phụ thu xăng dầu Nhật Bản các kỳ trước, "
                         "khuyến mãi +2kg xách tay Vietjet 05/2023."),
        ("sec", "4. Ý NGHĨA TỪNG CỘT (2 sheet dữ liệu)"),
        *[(h, d) for h, _, d in COLS],
        ("sec", "5. LƯU Ý / ĐIỂM CẦN THỐNG NHẤT VỚI BẠN UY (bước A2/A3)"),
        ("fare_class", "Dùng mã hạng vé thật của hãng (theo kế hoạch A3), chưa có trong enum FareClass hiện tại của src/schema.py — cần cập nhật schema."),
        ("route_scope", "Có hậu tố vùng (international_sea, all_lt7h...). Khi nạp vào schema hiện tại: lấy phần trước dấu _ đầu tiên."),
        ("valid_to trống", "schema.TemporalWindow hiện bắt buộc có valid_to; record đang hiệu lực để trống — cần cho phép None hoặc dùng ngày xa."),
        ("Phí ngoại tệ", "fee_vnd chỉ chứa VND; phí USD/JPY/CNY/KRW/HKD/INR/TWD/MYR/SGD/THB nằm trong body."),
        ("Không lấy", "Bảng thuế sân bay quốc tế theo từng sân bay của Vietjet (hơn 100 dòng, ít giá trị hỏi đáp) và bảng Việt Nam - Đài Loan bản 21/01/2026 "
                      "(đã có bản 03/3/2026 thay thế) chưa đưa vào."),
        ("sec", "6. FILE & SCRIPT"),
        ("scripts/build_policy_records.py", "Sinh 3 file CSV (2 hãng + CAAV) từ dữ liệu crawl + kiểm tra số liệu. Chạy: python scripts/build_policy_records.py"),
        ("scripts/build_policy_excel.py", "Sinh file Excel này từ 2 file CSV. Chạy: python scripts/build_policy_excel.py"),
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
        ca.font, cb.font = Font(name=F, bold=True), Font(name=F)
        ca.alignment = cb.alignment = WRAP_TOP


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = {name: list(csv.DictReader((POL / f).open(encoding="utf-8"))) for name, f in SHEETS}
    wb = Workbook()
    wb.remove(wb.active)
    for name, _ in SHEETS:
        data_sheet(wb, name, data[name])
    summary_sheet(wb)
    guide_sheet(wb, {k: len(v) for k, v in data.items()}, data["Vietjet_Air"][0]["captured_date"])
    wb.move_sheet("Tong_hop", offset=-3)  # Giai_thich, Tong_hop, Vietjet_Air, Sun_PhuQuoc, CAAV_chung
    wb.calculation.fullCalcOnLoad = True
    wb.save(XLSX)
    print(f"Đã ghi {XLSX.relative_to(ROOT)}: sheets={wb.sheetnames}")


if __name__ == "__main__":
    main()

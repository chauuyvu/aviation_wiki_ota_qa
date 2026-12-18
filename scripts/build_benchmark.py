"""Giai đoạn C1: bộ Benchmark 4 tier -> data/benchmark/benchmark_queries.csv (140 câu)

- Tier 1-2 (100 câu): 100 FAQ thật trong data/raw/faq, câu hỏi + đáp án giữ NGUYÊN VĂN
  (anti-leakage: không sửa câu hỏi theo từ điển đồng nghĩa).
  gt_primary_ids = related_record_ids; FAQ chưa có policy record trả lời -> doc_id trang crawl chứa đáp án.
  gt_key_facts = các con số kèm đơn vị trích tự động từ đáp án; gt_intent suy theo luật (tier + từ khóa phí).
- Tier 3-4 (40 câu): câu thử thách TỰ SOẠN (notes ghi "challenge"), đáp án chỉ dựa trên policy record thật.
  Self-check: mọi gt_key_facts có nguyên văn trong record đáp án và trong gt_answer; gt_kg_ids là láng giềng
  1-hop (related_topics) của gt_primary_ids; câu có mốc thời gian phải rơi đúng khoảng hiệu lực của record,
  câu không có mốc thời gian chỉ dùng record đang active.
Mọi dòng được kiểm bằng src.schema.BenchmarkQuery.
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from build_faq import DOCS, SPA_PICK, VJ_PICK  # noqa: E402
from src.schema import BenchmarkQuery, QueryIntent, QueryTier  # noqa: E402

POL, FAQ = ROOT / "data" / "raw" / "policies", ROOT / "data" / "raw" / "faq"
OUT = ROOT / "data" / "benchmark" / "benchmark_queries.csv"
COLS = ["qid", "tier", "query", "ref_year", "gt_primary_ids", "gt_kg_ids", "gt_airlines", "gt_services",
        "gt_fare_classes", "gt_intent", "gt_answer", "gt_key_facts", "source_doc_id", "notes"]
VJ, SPA = "vietjet_air", "sun_phuquoc_airways"
T3, T4 = QueryTier.TIER_3_TEMPORAL_CROSS.value, QueryTier.TIER_4_MULTIHOP_KG.value
SINGLE, MULTI, COMP, TEMP, FEE = (i.value for i in QueryIntent)
FACT_RE = re.compile(r"\d[\d.,]*\s?(?:kg|Kg|KG|ml|lít|giờ|tiếng|phút|ngày|tuần|tháng|năm|tuổi|VNĐ|VND|đồng|USD|%|cm|Wh|kiện|lần)")
FEE_RE = re.compile(r"\b(phí|lệ phí|giá|bao nhiêu tiền|bồi thường)\b")

# (tier, intent, query, gt_primary_ids, gt_kg_ids, gt_airlines, gt_answer, gt_key_facts, ref_date | None)
CHALLENGE = [
    # Tier 3a - so sánh chéo 2 hãng
    (T3, COMP, "Hành lý xách tay miễn cước của vé Eco Vietjet và vé Economy Lite Sun PhuQuoc khác nhau thế nào?",
     ["VJ_CARRYON_ECO_ALL_001", "SPA_CARRYON_LITE_ALL_001"], [], [VJ, SPA],
     "Không khác về trọng lượng: Vietjet Eco được 07kg; Sun PhuQuoc Economy Lite cũng 07kg (01 kiện xách tay và 01 phụ kiện).",
     ["07kg", "01 kiện xách tay và 01 phụ kiện"], None),
    (T3, COMP, "Vé Eco của Vietjet có hành lý ký gửi miễn cước không, còn Economy Lite của Sun PhuQuoc thì sao?",
     ["VJ_CHECKED_ECO_ALL_001", "SPA_CHECKED_LITE_ALL_001"], [], [VJ, SPA],
     "Vietjet Eco: hành lý ký gửi chưa bao gồm. Sun PhuQuoc Economy Lite: 01 kiện - 23kg miễn cước.",
     ["chưa bao gồm", "01 kiện - 23kg"], None),
    (T3, COMP, "Quầy làm thủ tục chuyến nội địa của Vietjet và Sun PhuQuoc đóng trước giờ bay bao nhiêu phút?",
     ["VJ_CHECKIN_GEN_DOM_002", "SPA_CHECKIN_GEN_DOM_001"], [], [VJ, SPA],
     "Cả hai hãng đều đóng quầy 40 phút trước giờ khởi hành dự kiến.", ["40 phút"], None),
    (T3, COMP, "Phí chọn chỗ ngồi tiêu chuẩn trên chuyến nội địa của Vietjet so với Sun PhuQuoc chênh nhau bao nhiêu?",
     ["VJ_SPECIAL_GEN_DOM_002", "SPA_SPECIAL_GEN_DOM_002"], [], [VJ, SPA],
     "Vietjet: chỗ tiêu chuẩn 30,000 VND; Sun PhuQuoc: ghế tiêu chuẩn 55.000 VNĐ, tức Sun PhuQuoc cao hơn 25.000 VNĐ.",
     ["30,000 VND", "55.000 VNĐ"], None),
    (T3, COMP, "Mua thêm hành lý ký gửi chặng nội địa: gói 20kg của Vietjet và gói 23kg của Sun PhuQuoc giá bao nhiêu?",
     ["VJ_CHECKED_GEN_DOM_001", "SPA_CHECKED_GEN_DOM_001"], [], [VJ, SPA],
     "Vietjet gói 20kg: 200,000 VND nếu mua trong 24 tiếng sau đặt vé, 250,000 VND nếu mua sau đó; "
     "Sun PhuQuoc gói 23kg: 280.000 VNĐ (mua trước 3 giờ khởi hành).",
     ["200,000 VND", "250,000 VND", "280.000 VNĐ"], None),
    (T3, COMP, "Cho trẻ đi một mình chặng nội địa thì phí dịch vụ của Vietjet và Sun PhuQuoc là bao nhiêu?",
     ["VJ_SPECIAL_GEN_ALL_009", "SPA_SPECIAL_GEN_ALL_001"], [], [VJ, SPA],
     "Vietjet Sky Kids: UM (06 đến dưới 12 tuổi) 1,500,000 VNĐ, YPTA (12 đến dưới 14 tuổi) 1,000,000 VNĐ; "
     "Sun PhuQuoc: 925.000 VND nội địa (chưa VAT).",
     ["1,500,000 VNĐ", "1,000,000 VNĐ", "925.000 VND"], None),
    (T3, COMP, "Mang thai 30 tuần thì bay Vietjet và bay Sun PhuQuoc cần giấy xác nhận trong thời hạn bao lâu?",
     ["VJ_SPECIAL_GEN_ALL_006", "SPA_SPECIAL_GEN_ALL_002"], [], [VJ, SPA],
     "Vietjet: trên 27 đến 32 tuần cần giấy khám không quá 07 ngày; Sun PhuQuoc: 28-32 tuần cần giấy tờ trong 15 ngày.",
     ["07 ngày", "15 ngày"], None),
    # Tier 3b - bẫy chéo hãng: nhắc hãng đối thủ trước, hỏi về hãng còn lại
    (T3, SINGLE, "Sun PhuQuoc cho hạng Business mang 14kg xách tay, vậy hạng Business của Vietjet được mang bao nhiêu kg?",
     ["VJ_CARRYON_BUS_ALL_001"], [], [VJ], "Vietjet hạng Business được mang 18 Kg hành lý xách tay.", ["18 Kg"], None),
    (T3, SINGLE, "Vietjet không cho đổi tên vé Eco, vậy Sun PhuQuoc có cho hiệu chỉnh tên hành khách không?",
     ["SPA_CHANGE_GEN_ALL_001"], [], [SPA],
     "Có: Sun PhuQuoc cho hiệu chỉnh tên 01 lần, trước giờ đóng quầy, với vé chưa sử dụng.",
     ["01 lần", "trước giờ đóng quầy"], None),
    (T3, FEE, "Vietjet nội địa thu phí bỏ chỗ 120.000 đồng, còn vé Economy Flex nội địa của Sun PhuQuoc bị no-show thì mất bao nhiêu?",
     ["SPA_REFUND_FLEX_DOM_001"], [], [SPA], "Sun PhuQuoc Economy Flex nội địa: phí no-show 450.000VNĐ.", ["450.000VNĐ"], None),
    (T3, FEE, "Sun PhuQuoc chưa nhận chở động vật sống, còn Vietjet gửi thú cưng chặng nội địa thì phí bao nhiêu?",
     ["VJ_SPECIAL_GEN_DOM_004"], [], [VJ], "Vietjet Sky Pet: phí 4.000.000 VNĐ/lồng, tối đa 7 kg gồm lồng.",
     ["4.000.000 VNĐ/lồng", "7 kg"], None),
    (T3, SINGLE, "Vietjet đóng quầy quốc tế 50 phút trước giờ bay, còn Sun PhuQuoc khởi hành từ Incheon (ICN) thì đóng quầy lúc nào?",
     ["SPA_CHECKIN_GEN_INT_001"], [], [SPA],
     "Sun PhuQuoc: quầy ICN đóng 1 giờ trước giờ khởi hành (sân bay quốc tế thông thường: 50 phút).", ["ICN đóng 1 giờ"], None),
    # Tier 3c - bẫy thời gian: đáp án là phiên bản chính sách đúng thời điểm hỏi
    (T3, TEMP, "Vé Vietjet chặng Nhật Bản - Việt Nam xuất ngày 15/07/2026 thì phụ thu xăng dầu bao nhiêu?",
     ["VJ_SPECIAL_GEN_INT_JP_004"], [], [VJ], "18,200 JPY (áp dụng vé xuất 01/07/2026 đến 30/08/2026).", ["18,200 JPY"],
     date(2026, 7, 15)),
    (T3, TEMP, "Vé Vietjet từ Nhật Bản về Việt Nam xuất tháng 12/2026 chịu phụ thu nhiên liệu bao nhiêu yên?",
     ["VJ_SPECIAL_GEN_INT_JP_002"], [], [VJ], "14,900 JPY (vé xuất 01/11/2026 đến 31/12/2026).", ["14,900 JPY"],
     date(2026, 12, 15)),
    (T3, TEMP, "Hồi tháng 6/2025 mua vé Vietjet chặng Nhật Bản - Việt Nam thì phụ thu xăng dầu là bao nhiêu?",
     ["VJ_SPECIAL_GEN_INT_JP_008"], [], [VJ], "7,500 JPY (vé xuất 01/04/2025 đến 31/07/2025).", ["7,500 JPY"],
     date(2025, 6, 15)),
    (T3, TEMP, "Vé Vietjet Nhật Bản - Việt Nam xuất ngày 20/5/2026 bị phụ thu xăng dầu bao nhiêu?",
     ["VJ_SPECIAL_GEN_INT_JP_005"], [], [VJ], "16,500 JPY (vé xuất 09/05/2026 đến 30/06/2026).", ["16,500 JPY"],
     date(2026, 5, 20)),
    (T3, TEMP, "Đặt vé Vietjet hạng Eco cuối tháng 5/2023 thì được mang tổng cộng bao nhiêu kg hành lý xách tay?",
     ["VJ_CARRYON_GEN_ALL_003"], [], [VJ], "09kg: vé đặt từ 15/05 - 31/05/2023 được tặng thêm 02kg, tổng 09kg.",
     ["09kg", "02kg"], date(2023, 5, 25)),
    (T3, TEMP, "Vé Economy Flex nội địa của Sun PhuQuoc mua vào tháng 1/2026 thì phí hoàn vé là bao nhiêu?",
     ["SPA_REFUND_FLEX_DOM_002"], [], [SPA], "450.000VNĐ (bản chính sách áp dụng 05/12/2025 - 02/02/2026).",
     ["450.000VNĐ"], date(2026, 1, 15)),
    (T3, TEMP, "Sau ngày 01/7/2026, chuyến bay Vietjet bị chậm 3 tiếng thì hành khách được phục vụ gì?",
     ["VJ_SPECIAL_GEN_ALL_013"], [], [VJ], "Được phục vụ suất ăn: từ 3 giờ: suất ăn (chậm từ 2 giờ: nước uống).",
     ["từ 3 giờ: suất ăn"], date(2026, 7, 10)),
    (T3, TEMP, "Vé Deluxe mua trong chương trình tháng 10/2020 của Vietjet có được hoàn vé không?",
     ["VJ_CHANGE_DLX_ALL_003"], [], [VJ],
     "Không: vé Deluxe mua trong chương trình 12-31/10/2020 được đổi tên, không áp dụng hoàn vé.",
     ["không áp dụng hoàn vé"], date(2020, 10, 20)),
    # Tier 4 - multi-hop KG: trang hãng (primary) + 1 bước liên kết (quy định CAAV / trang phí / ngoại lệ)
    (T4, FEE, "Bay quốc tế với Vietjet, tôi để chai nước hoa 150ml trong hành lý xách tay được không?",
     ["VJ_CARRYON_GEN_INT_002"], ["CAAV_CARRYON_GEN_INT_001"], [VJ],
     "Không được: chuyến quốc tế mỗi chai/lọ không quá 100 ml, tổng tối đa 01 lít chất lỏng/hành khách.",
     ["100 ml", "01 lít"], None),
    (T4, FEE, "Sạc dự phòng 150Wh bay Vietjet có được bỏ vào hành lý ký gửi không, mang tối đa mấy cái?",
     ["VJ_CARRYON_GEN_ALL_002"], ["CAAV_CARRYON_GEN_ALL_001"], [VJ],
     "Không được ký gửi, sạc dự phòng chỉ mang theo hành lý xách tay; loại >100Wh đến ≤160Wh: tối đa 2.",
     [">100Wh đến ≤160Wh: tối đa 2", "không được ký gửi"], None),
    (T4, FEE, "Vé Eco Vietjet chặng nội địa muốn đổi ngày bay thì phải báo trước bao lâu và mất phí bao nhiêu?",
     ["VJ_CHANGE_ECO_ALL_001"], ["VJ_CHANGE_GEN_DOM_001"], [VJ],
     "Thông báo trước tối thiểu 03 giờ so với giờ khởi hành; phí thay đổi 350,000 VND (tính theo khách/chặng bay) "
     "cộng chênh lệch giá vé nếu có.", ["03 giờ", "350,000 VND"], None),
    (T4, FEE, "Vé Eco Vietjet nội địa muốn hoàn bảo lưu tiền vé thì phải báo trước bao lâu và mất phí bao nhiêu?",
     ["VJ_REFUND_ECO_ALL_LT7H_001"], ["VJ_REFUND_GEN_DOM_001"], [VJ],
     "Thông báo trước ít nhất 24 giờ so với giờ khởi hành; phụ thu hoàn bảo lưu 350,000 VND (tính theo khách/chặng bay).",
     ["24 giờ", "350,000 VND"], None),
    (T4, MULTI, "Bay quốc tế Vietjet thì quầy thủ tục đóng lúc nào, và cửa ra tàu bay đóng trước giờ bay bao lâu?",
     ["VJ_CHECKIN_GEN_INT_001"], ["VJ_CHECKIN_GEN_ALL_001"], [VJ],
     "Quầy đóng 50 phút trước giờ khởi hành (60 phút khi khởi hành từ Nhật Bản, Hàn Quốc, Ấn Độ, Trung Quốc, "
     "Malaysia, Indonesia); cửa ra tàu bay đóng 15-20 phút trước giờ khởi hành.", ["50 phút", "15-20 phút"], None),
    (T4, FEE, "Chuyến Vietjet của tôi bị hủy vào tháng 8/2026, ngoài hoàn vé tôi có được bồi thường tiền không?",
     ["VJ_REFUND_GEN_ALL_001"], ["CAAV_SPECIAL_GEN_ALL_003"], [VJ],
     "Có thể được bồi thường ứng trước không hoàn lại theo Thông tư 48/2026/TT-BXD (nếu không thuộc trường hợp miễn): "
     "nội địa từ 220.000 VNĐ đến 440.000 VNĐ tùy độ dài chặng; đề nghị hoàn vé gửi trong 60 ngày.",
     ["220.000 VNĐ", "440.000 VNĐ", "60 ngày"], date(2026, 8, 15)),
    (T4, FEE, "Chuyến nội địa Sun PhuQuoc trên 1.000km bị hủy, tôi được bồi thường ứng trước bao nhiêu và phải gửi yêu cầu trong bao lâu?",
     ["SPA_REFUND_GEN_ALL_002"], ["CAAV_SPECIAL_GEN_ALL_003"], [SPA],
     "Nội địa từ 1.000km trở lên: 440.000 VNĐ (nếu không thuộc trường hợp miễn bồi thường); gửi yêu cầu trong 90 ngày, "
     "hãng chi trả trong 21 ngày.", ["440.000 VNĐ", "90 ngày", "21 ngày"], None),
    (T4, FEE, "Chuyến Sun PhuQuoc bị hủy vì thời tiết xấu thì hãng có phải bồi thường ứng trước không?",
     ["CAAV_SPECIAL_GEN_ALL_003"], ["CAAV_SPECIAL_GEN_ALL_004"], [SPA],
     "Không: hãng được miễn bồi thường ứng trước khi do điều kiện thời tiết ảnh hưởng khai thác an toàn.",
     ["điều kiện thời tiết"], None),
    (T4, FEE, "Vietjet đổi số hiệu chuyến bay của tôi, như vậy có được tính là hủy chuyến không?",
     ["VJ_CHANGE_GEN_ALL_002"], ["CAAV_CHANGE_GEN_ALL_001"], [VJ],
     "Có: thay đổi số hiệu chuyến bay được xem là hủy chuyến, trừ khi đổi để bảo đảm hoạt động bay hoặc theo yêu cầu "
     "cơ quan có thẩm quyền.", ["được xem là hủy chuyến"], None),
    (T4, FEE, "Chuyến Sun PhuQuoc của tôi bị chậm 6 tiếng, lúc đó đã 23 giờ đêm thì được hỗ trợ gì?",
     ["SPA_SPECIAL_GEN_ALL_003"], ["CAAV_SPECIAL_GEN_ALL_002"], [SPA],
     "Chậm từ 06 giờ trong khung 22:00 đến trước 07:00 hôm sau: được bố trí chỗ ngủ, nghỉ (ngoài nước uống và ăn uống).",
     ["từ 06 giờ", "chỗ ngủ"], None),
    (T4, FEE, "Bay quốc tế Sun PhuQuoc, tôi mang mỹ phẩm dạng lỏng trong hành lý xách tay thì giới hạn thế nào?",
     ["SPA_CARRYON_GEN_ALL_001"], ["CAAV_CARRYON_GEN_INT_001"], [SPA],
     "Mỗi chai/lọ không quá 100ml, đóng kín hoàn toàn; tổng không quá 01 lít chất lỏng/hành khách.",
     ["100ml", "01 lít"], None),
    (T4, MULTI, "Bé 10 tuổi đi chuyến nội địa Vietjet cùng bố mẹ thì cần giấy tờ gì?",
     ["VJ_CHECKIN_GEN_DOM_003"], ["CAAV_CHECKIN_GEN_DOM_001"], [VJ],
     "Trẻ em dưới 14 tuổi dùng giấy khai sinh hoặc thông tin trong VNeID (định danh điện tử mức độ 2) của cha/mẹ.",
     ["dưới 14 tuổi", "giấy khai sinh"], None),
    (T4, FEE, "Đi Vietjet sang Thái Lan tôi dùng căn cước công dân thay hộ chiếu được không?",
     ["VJ_CHECKIN_GEN_INT_002"], ["CAAV_CHECKIN_GEN_INT_001"], [VJ],
     "Phải xuất trình hộ chiếu/giấy thông hành; căn cước chỉ dùng thay hộ chiếu nếu Việt Nam và quốc gia liên quan "
     "có điều ước, thỏa thuận cho phép.", ["hộ chiếu", "điều ước, thỏa thuận"], None),
    (T4, FEE, "Vé Eco Vietjet bay nội địa không có ký gửi, muốn mua thêm gói 20kg thì giá bao nhiêu?",
     ["VJ_CHECKED_ECO_ALL_001"], ["VJ_CHECKED_GEN_DOM_001"], [VJ],
     "Vé Eco chưa bao gồm ký gửi; gói 20kg nội địa 200,000 VND nếu mua trong 24 tiếng sau đặt vé, 250,000 VND nếu mua "
     "sau đó đến trước 3 giờ; tại sân bay 300,000/15kg.", ["200,000 VND", "250,000 VND", "300,000/15kg"], None),
    (T4, MULTI, "Vé Economy Lite Sun PhuQuoc được xách tay mấy kg và vali xách tay tối đa kích thước bao nhiêu?",
     ["SPA_CARRYON_LITE_ALL_001"], ["SPA_CARRYON_GEN_ALL_001"], [SPA],
     "07kg (01 kiện xách tay và 01 phụ kiện); kiện xách tay tổng 3 chiều 115 cm (56 x 36 x 23).", ["07kg", "56 x 36 x 23"], None),
    (T4, FEE, "Vé Economy Flex nội địa Sun PhuQuoc mà tôi bỏ chuyến không báo trước thì mất phí gì?",
     ["SPA_REFUND_GEN_ALL_001"], ["SPA_REFUND_FLEX_DOM_001"], [SPA],
     "Không bay và không thay đổi/hoàn vé trước 3 giờ khởi hành thì bị thu phí no-show: 450.000VNĐ với Economy Flex nội địa.",
     ["trước 3 giờ", "450.000VNĐ"], None),
    (T4, FEE, "Vé Economy Lite Sun PhuQuoc nội địa được ký gửi bao nhiêu, nếu mang dư thì mua trước gói 10kg giá bao nhiêu?",
     ["SPA_CHECKED_LITE_ALL_001"], ["SPA_CHECKED_GEN_DOM_001"], [SPA],
     "Được 01 kiện - 23kg miễn cước; gói 10kg mua trước giá 140.000 VNĐ (mua trước 3 giờ khởi hành).",
     ["01 kiện - 23kg", "140.000 VNĐ"], None),
    (T4, FEE, "Còn 2 tiếng nữa là bay mà tôi hủy vé Sun PhuQuoc nội địa thì có được hoàn không hay bị tính no-show?",
     ["SPA_REFUND_GEN_DOM_001"], ["SPA_REFUND_GEN_ALL_001"], [SPA],
     "Phải hủy trước 3 giờ khởi hành mới được hoàn; không thay đổi/hoàn vé trước 3 giờ khởi hành thì bị thu phí no-show.",
     ["3 giờ", "no-show"], None),
    (T4, MULTI, "Chuyến Vietjet của tôi bị lùi 3 tiếng, tôi có được đổi chuyến miễn phí không và trong lúc chờ được phục vụ gì?",
     ["VJ_CHANGE_GEN_ALL_002"], ["VJ_SPECIAL_GEN_ALL_013"], [VJ],
     "Chậm từ 02 giờ trở lên: được đổi chuyến, đổi hành trình miễn phí (chuyến mới trong vòng 72 giờ); trong lúc chờ: "
     "nước uống, và từ 3 giờ: suất ăn.", ["02 giờ", "72 giờ", "từ 3 giờ: suất ăn"], None),
    (T4, FEE, "Nghe nói chất lỏng lên máy bay chỉ được chai 100ml, bay nội địa Vietjet có bị giới hạn vậy không?",
     ["VJ_CARRYON_GEN_DOM_002"], ["VJ_CARRYON_GEN_INT_002"], [VJ],
     "Không: chuyến nội địa Vietjet không giới hạn dung tích chất lỏng (miễn đáp ứng trọng lượng/kích thước hành lý); "
     "giới hạn 100 ml mỗi chai chỉ áp dụng chuyến quốc tế.", ["không giới hạn dung tích", "100 ml"], None),
]


def load_records():
    recs = {}
    for f in ("policies_vietjet", "policies_sunphuquoc", "caav_general"):
        recs.update({r["record_id"]: r for r in csv.DictReader((POL / f"{f}.csv").open(encoding="utf-8"))})
    nb = {k: set(filter(None, r["related_topics"].split(";"))) for k, r in recs.items()}
    for k, v in list(nb.items()):
        for t in v:
            nb.setdefault(t, set()).add(k)  # cạnh KG vô hướng: A liên kết B thì B cũng là láng giềng của A
    return recs, nb


def faq_rows(recs):
    src = {f"FAQ_{p}_{n:03d}": pick[0] for p, picks in (("VJ", VJ_PICK), ("SPA", SPA_PICK))
           for n, pick in enumerate(picks, 1)}
    rows = []
    for f in ("faq_vietjet", "faq_sunphuquoc"):
        for r in csv.DictReader((FAQ / f"{f}.csv").open(encoding="utf-8")):
            rel = list(filter(None, r["related_record_ids"].split(";")))
            tier1 = r["tier_hint"] == "Tier 1"
            intent = FEE if FEE_RE.search(r["question"].lower()) else (SINGLE if tier1 else MULTI)
            rows.append({
                "qid": f"BQ_{r['faq_id']}",
                "tier": (QueryTier.TIER_1_SINGLE if tier1 else QueryTier.TIER_2_COLLOQUIAL).value,
                "query": r["question"], "ref_year": 2026,
                "gt_primary_ids": rel or [src[r["faq_id"]]], "gt_kg_ids": [],
                "gt_airlines": [r["airline"]], "gt_services": [r["category"]],
                "gt_fare_classes": [] if r["fare_class_hint"] == "general" else [r["fare_class_hint"]],
                "gt_intent": intent, "gt_answer": r["official_answer"],
                "gt_key_facts": list(dict.fromkeys(m.group().strip() for m in FACT_RE.finditer(r["official_answer"]))),
                "source_doc_id": src[r["faq_id"]],
                "notes": f"faq {r['faq_id']}" + ("" if rel else "; gt = trang crawl (chưa có policy record)"),
            })
    return rows


def challenge_rows(recs, nb):
    rows, n = [], {T3: 0, T4: 0}
    for tier, intent, q, prim, kg, airlines, ans, facts, ref in CHALLENGE:
        used = [recs[i] for i in prim + kg]  # KeyError = id không tồn tại
        text = " ".join(r["title"] + " " + r["summary"] + " " + r["body"] for r in used).casefold()
        for fact in facts:
            assert fact.casefold() in text, (q, "fact không có trong record", fact)
            assert fact.casefold() in ans.casefold(), (q, "fact không có trong gt_answer", fact)
            assert ";" not in fact, fact
        for k in kg:
            assert any(k in nb[p] for p in prim), (q, k, "không phải láng giềng 1-hop")
        for r in used:
            if ref:  # câu có mốc thời gian: record phải hiệu lực đúng ngày đó
                assert date.fromisoformat(r["valid_from"] or "1900-01-01") <= ref <= \
                       date.fromisoformat(r["valid_to"] or "2999-12-31"), (q, r["record_id"], ref)
            else:
                assert r["status"] == "active", (q, r["record_id"], "dùng record superseded")
        n[tier] += 1
        rows.append({
            "qid": f"BQ_T{tier[5]}_{n[tier]:03d}", "tier": tier, "query": q, "ref_year": ref.year if ref else 2026,
            "gt_primary_ids": prim, "gt_kg_ids": kg, "gt_airlines": airlines,
            "gt_services": sorted({r["service"] for r in used}),
            "gt_fare_classes": sorted({r["fare_class"] for r in used} - {"general"}),
            "gt_intent": intent, "gt_answer": ans, "gt_key_facts": facts, "source_doc_id": "",
            "notes": "challenge (tự soạn, đáp án từ policy record)" + (f"; ref_date={ref}" if ref else ""),
        })
    return rows


def main():
    recs, nb = load_records()
    rows = faq_rows(recs) + challenge_rows(recs, nb)

    assert len({r["qid"] for r in rows}) == len(rows) and len({r["query"] for r in rows}) == len(rows)
    for r in rows:
        assert r["query"].endswith("?"), r["qid"]
        assert all(i in recs or i in DOCS for i in r["gt_primary_ids"] + r["gt_kg_ids"]), r["qid"]
        BenchmarkQuery.model_validate(r)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows({k: ";".join(v) if isinstance(v, list) else v for k, v in r.items()} for r in rows)

    by = lambda key: {v: sum(r[key] == v for r in rows) for v in dict.fromkeys(r[key] for r in rows)}  # noqa: E731
    print(f"{OUT.relative_to(ROOT)}: {len(rows)} câu")
    print("  theo tier  :", by("tier"))
    print("  theo intent:", by("gt_intent"))
    print("  gt là trang crawl (FAQ chưa có record):", sum(r["gt_primary_ids"][0] in DOCS for r in rows),
          "| có gt_kg_ids:", sum(bool(r["gt_kg_ids"]) for r in rows),
          "| có key facts:", sum(bool(r["gt_key_facts"]) for r in rows))


if __name__ == "__main__":
    main()

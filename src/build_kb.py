"""
Builder for the curated Vietnamese Aviation Wiki Knowledge Base (Paper 1 — C1 & C2).

Generates a structured, schema-validated Wiki KB of 156 pages:
  - 120 Core Versioned Policy Leaves:
      4 Vietnamese airlines x 5 service domains x 3 fare classes x 2 validity periods
      (Active: 2025-01-01..2026-12-31, Superseded: 2022-01-01..2024-12-31)
  - 8 CAAV General Aviation Regulation Pages (shared across carriers)
  - 28 Carrier-Specific Auxiliary Fee / Exception / Procedure Pages (7 per airline)

All text is written in consistent, natural Vietnamese with authentic aviation terms
so downstream lexical and dense baselines operate on an even playing field.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from src.schema import (
    AirlineCode,
    FareClass,
    InfoboxAttributes,
    PolicyStatus,
    RelationType,
    RouteScope,
    SemanticLink,
    ServiceDomain,
    TemporalWindow,
    TreeMetadata,
    WikiPolicyPage,
)

AIRLINE_META: dict[AirlineCode, dict[str, Any]] = {
    AirlineCode.VIETNAM_AIRLINES: {
        "prefix": "VNA",
        "name": "Vietnam Airlines",
        "synonyms": ["Vietnam Airlines", "VNA", "VN", "Hãng hàng không Quốc gia Việt Nam", "hãng quốc gia"],
    },
    AirlineCode.VIETJET_AIR: {
        "prefix": "VJ",
        "name": "Vietjet Air",
        "synonyms": ["Vietjet Air", "Vietjet", "VJ", "VJC", "hãng bay Vietjet"],
    },
    AirlineCode.BAMBOO_AIRWAYS: {
        "prefix": "QH",
        "name": "Bamboo Airways",
        "synonyms": ["Bamboo Airways", "Bamboo", "QH", "BAV", "Tre Việt"],
    },
    AirlineCode.VIETRAVEL_AIRLINES: {
        "prefix": "VU",
        "name": "Vietravel Airlines",
        "synonyms": ["Vietravel Airlines", "Vietravel", "VU", "VTA"],
    },
    AirlineCode.CAAV_GENERAL: {
        "prefix": "CAAV",
        "name": "Cục Hàng không Việt Nam (CAAV)",
        "synonyms": ["CAAV", "Cục Hàng không", "quy định chung hàng không", "an ninh hàng không"],
    },
}

SERVICE_META: dict[ServiceDomain, dict[str, Any]] = {
    ServiceDomain.CARRY_ON_BAGGAGE: {
        "code": "CARRYON",
        "name": "Hành lý xách tay",
        "synonyms": ["hành lý xách tay", "xách tay", "carry-on baggage", "cabin baggage", "túi xách lên máy bay"],
    },
    ServiceDomain.CHECKED_BAGGAGE: {
        "code": "CHECKED",
        "name": "Hành lý ký gửi",
        "synonyms": ["hành lý ký gửi", "ký gửi", "checked baggage", "hành lý gửi khoang"],
    },
    ServiceDomain.TICKET_REFUND: {
        "code": "REFUND",
        "name": "Hoàn vé",
        "synonyms": ["hoàn vé", "hủy vé", "trả vé", "ticket refund", "hoàn tiền vé"],
    },
    ServiceDomain.TICKET_CHANGE: {
        "code": "CHANGE",
        "name": "Đổi vé và đổi lịch bay",
        "synonyms": ["đổi vé", "đổi ngày bay", "đổi giờ bay", "thay đổi hành trình", "ticket change", "reschedule"],
    },
    ServiceDomain.CHECKIN_POLICY: {
        "code": "CHECKIN",
        "name": "Làm thủ tục chuyến bay (Check-in)",
        "synonyms": ["làm thủ tục", "check-in", "quầy thủ tục", "thẻ lên tàu bay", "boarding pass"],
    },
    ServiceDomain.SPECIAL_RULES: {
        "code": "SPECIAL",
        "name": "Quy định đặc biệt và phụ phí",
        "synonyms": ["quy định đặc biệt", "phụ phí", "ngoại lệ", "an ninh hàng không"],
    },
}

FARE_META: dict[FareClass, dict[str, Any]] = {
    FareClass.ECONOMY_SAVER: {
        "code": "ECO_SAVER",
        "name": "Phổ thông Tiết kiệm (Economy Saver)",
        "synonyms": ["Phổ thông Tiết kiệm", "Economy Saver", "Eco", "hạng tiết kiệm", "vé siêu tiết kiệm"],
    },
    FareClass.ECONOMY_FLEX: {
        "code": "ECO_FLEX",
        "name": "Phổ thông Linh hoạt (Economy Flex)",
        "synonyms": ["Phổ thông Linh hoạt", "Economy Flex", "Deluxe", "hạng linh hoạt"],
    },
    FareClass.BUSINESS: {
        "code": "BUSINESS",
        "name": "Thương gia (Business)",
        "synonyms": ["Thương gia", "Business", "Business Class", "SkyBoss", "hạng thương gia"],
    },
    FareClass.GENERAL: {
        "code": "GENERAL",
        "name": "Áp dụng chung mọi hạng vé",
        "synonyms": ["áp dụng chung", "mọi hạng vé", "tất cả hành khách"],
    },
}

# ==============================================================================
# 1. CAAV GENERAL AVIATION REGULATION PAGES (8 pages)
# ==============================================================================
def build_caav_pages() -> list[WikiPolicyPage]:
    t_gen = TemporalWindow(valid_from=date(2022, 1, 1), valid_to=date(2026, 12, 31))
    specs = [
        (
            "CAAV_LIQUID_RULE",
            "Quy định mang chất lỏng, gel và dung dịch xịt trong hành lý xách tay (CAAV)",
            ServiceDomain.SPECIAL_RULES,
            InfoboxAttributes(extra={"max_container_ml": 100, "max_total_liters": 1.0, "bag_type": "túi nhựa trong suốt có khóa kéo"}),
            ["chất lỏng", "nước hoa", "mỹ phẩm", "gel", "100ml", "liquid restriction"],
            "Mỗi chai chất lỏng/gel xách tay trên chuyến bay quốc tế tối đa 100ml, tổng không quá 1 lít; chuyến bay nội địa Việt Nam được mang chất lỏng không nguy hại theo hạn mức trọng lượng xách tay.",
            "Theo quy định an ninh của Cục Hàng không Việt Nam (CAAV), trên các chuyến bay quốc tế hành khách chỉ được mang chất lỏng, chất đặc sánh (gel) và dung dịch xịt trong hành lý xách tay với dung tích mỗi bình chứa tối đa 100ml, tổng dung tích không vượt quá 1 lít và phải đặt gọn trong một túi nhựa trong suốt có khóa kéo. Đối với chuyến bay nội địa Việt Nam, chất lỏng không thuộc danh mục nguy hiểm (như nước uống, sữa, mỹ phẩm) không giới hạn 100ml nhưng vẫn phải tuân thủ giới hạn trọng lượng và kích thước hành lý xách tay của từng hãng. Các chất lỏng có nồng độ cồn trên 70% bị cấm tuyệt đối.",
            [],
        ),
        (
            "CAAV_LITHIUM_BATTERY_RULE",
            "Quy định mang pin Lithium và sạc dự phòng trên máy bay (CAAV)",
            ServiceDomain.SPECIAL_RULES,
            InfoboxAttributes(extra={"max_wh_free": 100, "max_wh_approval": 160, "allowed_in_checked": False}),
            ["pin lithium", "sạc dự phòng", "pin dự phòng", "power bank", "lithium battery"],
            "Pin sạc dự phòng tuyệt đối không được để trong hành lý ký gửi; chỉ mang theo hành lý xách tay (<=100Wh miễn phép, 100-160Wh cần hãng duyệt).",
            "Theo quy định an toàn bay của Cục Hàng không Việt Nam (CAAV), pin lithium rời và pin sạc dự phòng bị cấm tuyệt đối trong hành lý ký gửi do nguy cơ cháy nổ trong khoang hàng. Hành khách bắt buộc phải mang theo trong hành lý xách tay: pin công suất dưới 100Wh được mang tối đa 20 viên/người (tùy điều kiện hãng), pin công suất từ 100Wh đến 160Wh phải khai báo và được hãng hàng không chấp thuận trước (tối đa 2 viên), và pin trên 160Wh bị cấm vận chuyển dưới mọi hình thức.",
            [],
        ),
        (
            "CAAV_ID_DOCUMENT_DOMESTIC",
            "Quy định giấy tờ tùy thân khi làm thủ tục chuyến bay nội địa (CAAV)",
            ServiceDomain.CHECKIN_POLICY,
            InfoboxAttributes(extra={"vneid_level_required": 2, "min_age_id": 14}),
            ["giấy tờ tùy thân", "CCCD", "VNeID", "hộ chiếu", "giấy khai sinh", "id document"],
            "Hành khách từ đủ 14 tuổi đi nội địa cần CCCD/Hộ chiếu/tài khoản định danh điện tử VNeID mức 2; trẻ em dưới 14 tuổi cần giấy khai sinh bản chính hoặc bản sao trích lục.",
            "Hành khách mang quốc tịch Việt Nam từ đủ 14 tuổi trở lên khi làm thủ tục chuyến bay nội địa phải xuất trình một trong các giấy tờ còn hiệu lực: Căn cước công dân (CCCD), Hộ chiếu, Giấy phép lái xe, hoặc tài khoản định danh điện tử VNeID mức độ 2. Hành khách chưa đủ 14 tuổi xuất trình Giấy khai sinh (bản chính hoặc bản sao trích lục) hoặc Hộ chiếu. Trẻ em dưới 1 tháng tuổi chưa có giấy khai sinh dùng Giấy chứng sinh. Giấy tờ phải còn nguyên vẹn, rõ ảnh và đúng họ tên trên vé.",
            [],
        ),
        (
            "CAAV_BOARDING_GATE_CLOSE",
            "Quy định thời gian đóng cửa khởi hành (Boarding Gate) tại sân bay (CAAV)",
            ServiceDomain.CHECKIN_POLICY,
            InfoboxAttributes(deadline_before_departure_min=15, extra={"boarding_start_min": 40}),
            ["cửa khởi hành", "boarding gate", "đóng cửa lên máy bay", "ra cửa muộn", "gate close"],
            "Cửa khởi hành đóng 15 phút trước giờ cất cánh dự kiến; hành khách có mặt muộn sẽ bị từ chối lên tàu bay.",
            "Sau khi hoàn tất thủ tục check-in và qua cửa an ninh, hành khách phải có mặt tại cửa khởi hành (boarding gate) ít nhất 30-40 phút trước giờ bay. Cửa khởi hành trên tất cả các chuyến bay nội địa và quốc tế tại Việt Nam đóng đúng 15 phút trước giờ khởi hành dự kiến. Hành khách đến muộn sau thời điểm đóng cửa sẽ bị từ chối vận chuyển (tính là bỏ chuyến - no-show) và hành lý ký gửi sẽ bị dỡ khỏi máy bay.",
            [],
        ),
        (
            "CAAV_OVERSIZE_GENERAL",
            "Quy định xử lý hành lý xách tay quá kích thước hoặc quá trọng lượng tại cửa khởi hành",
            ServiceDomain.SPECIAL_RULES,
            InfoboxAttributes(extra={"gate_check_mandatory": True}),
            ["hành lý quá khổ", "quá kích thước", "oversize baggage", "cân hành lý tại cửa ra máy bay"],
            "Hành lý xách tay vượt quá kích thước hoặc trọng lượng quy định sẽ bị buộc chuyển sang ký gửi tại cửa khởi hành và thu phí cao hơn mức mua trước.",
            "Tại quầy thủ tục hoặc cửa khởi hành (boarding gate), nhân viên hãng có quyền kiểm tra lại trọng lượng và kích thước hành lý xách tay bằng khung đo tiêu chuẩn. Nếu hành lý vượt quá hạn mức cho phép của hạng vé, hành khách bắt buộc phải chuyển kiện hành lý đó sang khoang ký gửi và thanh toán phí hành lý quá cước tại sân bay (thường cao hơn từ 50% đến 100% so với mức mua trước trực tuyến).",
            [],
        ),
        (
            "CAAV_SPECIAL_BAGGAGE_RULE",
            "Quy định chung về hành lý đặc biệt, dụng cụ thể thao và xe đẩy trẻ em (CAAV)",
            ServiceDomain.SPECIAL_RULES,
            InfoboxAttributes(extra={"advance_notice_hours": 24, "stroller_free_for_infant": True}),
            ["hành lý đặc biệt", "xe đẩy em bé", "bộ gậy golf", "nhạc cụ", "special baggage"],
            "Hành lý đặc biệt cồng kềnh cần đăng ký trước tối thiểu 24 giờ; xe đẩy gập gọn cho trẻ em dưới 2 tuổi thường được hỗ trợ vận chuyển miễn phí.",
            "Hành lý đặc biệt bao gồm dụng cụ thể thao (bộ gậy golf, xe đạp, ván lướt sóng), nhạc cụ cỡ lớn, xe lăn và hành lý có tổng kích thước 3 chiều vượt mức tiêu chuẩn ký gửi. Hành khách cần thông báo và đăng ký trước với hãng hoặc đại lý OTA ít nhất 24 giờ trước giờ khởi hành để xác nhận tải khoang. Xe đẩy gập gọn dành cho trẻ nhỏ đi cùng thường được các hãng hỗ trợ vận chuyển miễn phí theo diện ký gửi tại cửa máy bay.",
            [],
        ),
        (
            "CAAV_DANGEROUS_GOODS_PROHIBITED",
            "Danh mục vật phẩm nguy hiểm bị cấm mang lên máy bay (CAAV)",
            ServiceDomain.SPECIAL_RULES,
            InfoboxAttributes(extra={"sharp_objects_in_cabin": False, "flammables_allowed": False}),
            ["vật phẩm bị cấm", "đồ sắc nhọn", "dao kéo", "chất cháy nổ", "prohibited items"],
            "Dao, kéo sắc nhọn bị cấm tuyệt đối trong hành lý xách tay (chỉ được ký gửi nếu đóng gói an toàn); chất cháy nổ và vũ khí bị cấm hoàn toàn.",
            "Các vật phẩm sắc nhọn (dao, kéo lưỡi dài trên 6cm, dao rọc giấy), gậy gộc, dụng cụ có thể gây sát thương bị cấm mang theo trong hành lý xách tay và chỉ được phép vận chuyển dưới dạng hành lý ký gửi đã bọc kỹ. Chất nổ, pháo hoa, bình gas mini, sơn dễ cháy, bật lửa khò và hóa chất ăn mòn bị cấm tuyệt đối trong cả hành lý xách tay lẫn hành lý ký gửi.",
            [],
        ),
        (
            "CAAV_DELAY_COMPENSATION_RULE",
            "Quyền lợi hành khách khi chuyến bay bị chậm hoặc hủy chuyến (Thông tư Bộ GTVT / CAAV)",
            ServiceDomain.SPECIAL_RULES,
            InfoboxAttributes(extra={"water_delay_hours": 2, "meal_delay_hours": 3, "free_refund_delay_hours": 5, "hotel_delay_hours": 6}),
            ["chậm chuyến", "hủy chuyến", "delay", "bồi thường delay", "hoàn vé do delay"],
            "Chuyến bay chậm từ 2 giờ phục vụ nước uống, từ 3 giờ phục vụ ăn, từ 5 giờ hành khách có quyền yêu cầu hoàn vé miễn phí hoàn toàn.",
            "Theo Thông tư của Bộ Giao thông Vận tải và hướng dẫn của Cục Hàng không Việt Nam, khi chuyến bay bị chậm do lỗi của hãng vận chuyển: chậm từ 2 giờ trở lên phải phục vụ nước uống; chậm từ 3 giờ trở lên phải phục vụ ăn nhẹ; chậm từ 6 giờ trở lên (trong khung 7h-22h) phải bố trí nơi nghỉ phù hợp. Đặc biệt, nếu chuyến bay bị chậm từ 5 giờ trở lên hoặc bị hủy, hành khách có quyền yêu cầu hoàn trả toàn bộ tiền vé (bao gồm cả hạng vé không hoàn) mà không mất phí hoàn vé.",
            [],
        ),
    ]

    pages: list[WikiPolicyPage] = []
    for pid, title, svc, infobox, syns, summary, body, links in specs:
        pages.append(
            WikiPolicyPage(
                page_id=pid,
                title=title,
                is_auxiliary=True,
                categories=["CAAV", "Quy định chung", SERVICE_META[svc]["name"]],
                metadata=TreeMetadata(
                    airline=AirlineCode.CAAV_GENERAL,
                    service=svc,
                    fare_class=FareClass.GENERAL,
                    route_scope=RouteScope.ALL,
                    temporal=t_gen,
                    status=PolicyStatus.ACTIVE,
                ),
                tree_path=f"Aviation > caav_general > {svc.value} > general",
                infobox=infobox,
                synonyms=syns,
                semantic_links=links,
                summary=summary,
                body=body,
                source_ref="Cục Hàng không Việt Nam (CAAV) - Quy định An ninh & Vận chuyển Hàng không",
            )
        )
    return pages


# ==============================================================================
# 2. CARRIER-SPECIFIC AUXILIARY FEE / EXCEPTION / PROCEDURE PAGES (28 pages)
# ==============================================================================
CARRIER_AUX_SPECS: dict[AirlineCode, list[dict[str, Any]]] = {
    AirlineCode.VIETNAM_AIRLINES: [
        {
            "suffix": "CABIN_DIMENSIONS",
            "service": ServiceDomain.CARRY_ON_BAGGAGE,
            "title": "Kích thước tiêu chuẩn hành lý xách tay của Vietnam Airlines",
            "infobox": InfoboxAttributes(dimensions_cm="56x36x23", extra={"accessory_dimensions_cm": "40x30x15", "max_total_cm": 115}),
            "synonyms": ["kích thước hành lý xách tay VNA", "size vali xách tay Vietnam Airlines", "56x36x23"],
            "summary": "Kiện chính tối đa 56x36x23cm (tổng 3 chiều <=115cm) và 1 phụ kiện tối đa 40x30x15cm.",
            "body": "Vietnam Airlines quy định kích thước tối đa của mỗi kiện hành lý xách tay chính là 56cm x 36cm x 23cm (tổng 3 chiều không vượt quá 115cm). Phụ kiện cá nhân đi kèm (túi xách tay, cặp laptop, ba lô nhỏ) có kích thước tối đa 40cm x 30cm x 15cm và phải đặt vừa dưới ghế phía trước.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_OVERSIZE_GENERAL", description="Xử lý quá khổ tại cửa ra máy bay")],
        },
        {
            "suffix": "EXCESS_BAGGAGE_FEE",
            "service": ServiceDomain.CHECKED_BAGGAGE,
            "title": "Biểu phí mua thêm hành lý ký gửi và hành lý quá cân Vietnam Airlines",
            "infobox": InfoboxAttributes(fee_vnd=600000, extra={"prepaid_23kg_vnd": 350000, "airport_23kg_vnd": 600000, "overweight_23_to_32kg_vnd": 450000}),
            "synonyms": ["phí mua thêm hành lý VNA", "phí quá cân Vietnam Airlines", "hành lý quá cước VNA"],
            "summary": "Mua trước gói 23kg nội địa khoảng 350.000 VND; mua tại sân bay khoảng 600.000 VND; phụ thu quá cân (23-32kg) khoảng 450.000 VND/kiện.",
            "body": "Trên chặng nội địa Vietnam Airlines, hành khách mua trước gói hành lý ký gửi 23kg qua website/app hoặc đại lý OTA trước giờ bay ít nhất 6 tiếng có giá khoảng 350.000 VND/kiện (chưa gồm VAT tùy chặng). Nếu mua trực tiếp tại sân bay, mức phí tăng lên khoảng 600.000 VND/kiện 23kg. Trường hợp kiện tiêu chuẩn 23kg bị vượt cân lên mức từ trên 23kg đến tối đa 32kg sẽ áp dụng phí quá cân khoảng 450.000 VND/kiện.",
            "links": [SemanticLink(relation=RelationType.SEE_ALSO, target_id="VNA_SPECIAL_SPORTS_FEE", description="Phí hành lý đặc biệt/thể thao")],
        },
        {
            "suffix": "NOSHOW_PENALTY",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy định và mức phí bỏ chuyến (No-show) của Vietnam Airlines",
            "infobox": InfoboxAttributes(fee_vnd=500000, extra={"noshow_domestic_vnd": 500000, "cancel_before_hours": 3}),
            "synonyms": ["phí no-show VNA", "bỏ chuyến Vietnam Airlines", "lỡ chuyến VNA", "trễ chuyến VNA"],
            "summary": "Hành khách không hủy chỗ trước giờ bay ít nhất 3 giờ sẽ bị tính phí bỏ chuyến (no-show) 500.000 VND cho chặng nội địa (nếu hạng vé được phép đổi/hoàn).",
            "body": "Với Vietnam Airlines, hành khách không làm thủ tục hoặc không thông báo hủy chỗ trước giờ khởi hành tối thiểu 3 giờ bị xem là bỏ chuyến (no-show). Đối với các hạng vé được phép đổi hoặc hoàn (Phổ thông Linh hoạt, Thương gia), hành khách phải đóng phí no-show 500.000 VND trên chặng nội địa cộng thêm phí đổi/hoàn và chênh lệch giá vé nếu có. Riêng hạng Phổ thông Tiết kiệm (Economy Saver) khi bị no-show sẽ mất toàn bộ giá trị vé và không được đổi hay hoàn.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_BOARDING_GATE_CLOSE", description="Mất chuyến do trễ cửa khởi hành")],
        },
        {
            "suffix": "FARE_DIFFERENCE_RULE",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy tắc tính chênh lệch giá vé khi đổi chuyến Vietnam Airlines",
            "infobox": InfoboxAttributes(extra={"refund_if_cheaper": False, "same_or_higher_booking_class": True}),
            "synonyms": ["chênh lệch giá vé VNA", "fare difference Vietnam Airlines", "đổi sang chuyến đắt hơn VNA"],
            "summary": "Khi đổi vé Vietnam Airlines, hành khách đóng phí đổi (nếu có) cộng chênh lệch sang hạng đặt chỗ bằng hoặc cao hơn; nếu chuyến mới rẻ hơn không hoàn phần dư.",
            "body": "Khi thay đổi ngày bay hoặc giờ bay trên Vietnam Airlines, hành khách phải thanh toán tổng gồm: phí thay đổi theo điều kiện hạng vé + phần chênh lệch giá vé và thuế phí phát sinh nếu chuyến bay mới có giá cao hơn. Vé chỉ được phép đổi sang hạng đặt chỗ có giá bằng hoặc cao hơn; trường hợp giá vé chuyến mới thấp hơn sẽ không được hoàn lại phần tiền chênh lệch.",
            "links": [],
        },
        {
            "suffix": "REFUND_PROCESSING_TIME",
            "service": ServiceDomain.TICKET_REFUND,
            "title": "Thời gian xử lý hoàn tiền vé máy bay của Vietnam Airlines",
            "infobox": InfoboxAttributes(extra={"processing_working_days_min": 7, "processing_working_days_max": 15, "refund_to_original_payment": True}),
            "synonyms": ["bao lâu nhận tiền hoàn VNA", "thời gian hoàn vé Vietnam Airlines", "refund processing time VNA"],
            "summary": "Tiền hoàn vé Vietnam Airlines được chuyển về phương thức thanh toán ban đầu trong vòng 7-15 ngày làm việc (tùy ngân hàng phát hành thẻ).",
            "body": "Sau khi yêu cầu hoàn vé đủ điều kiện được xác nhận qua website hoặc đại lý OTA xuất vé, Vietnam Airlines xử lý lệnh hoàn tiền về tài khoản hoặc thẻ thanh toán ban đầu trong vòng 7 đến 15 ngày làm việc đối với thẻ nội địa/quốc tế. Đối với vé mua qua OTA, tiền hoàn sẽ đi qua kênh đại lý xuất vé trước khi chuyển trả hành khách.",
            "links": [SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_DELAY_COMPENSATION_RULE", description="Hoàn vé miễn phí khi chậm chuyến trên 5 giờ")],
        },
        {
            "suffix": "ONLINE_CHECKIN_RULE",
            "service": ServiceDomain.CHECKIN_POLICY,
            "title": "Quy định làm thủ tục trực tuyến (Online Check-in) của Vietnam Airlines",
            "infobox": InfoboxAttributes(extra={"open_before_hours": 24, "close_before_hours": 1}),
            "synonyms": ["check-in online VNA", "làm thủ tục trực tuyến Vietnam Airlines", "web check-in VNA"],
            "summary": "Mở làm thủ tục trực tuyến từ 24 giờ đến 1 giờ trước giờ khởi hành; hành khách có ký gửi vẫn phải đến quầy gửi hành lý trước giờ đóng quầy 40 phút.",
            "body": "Vietnam Airlines mở tính năng làm thủ tục trực tuyến (qua website, ứng dụng di động hoặc kiosk sân bay) từ 24 giờ đến 1 giờ trước giờ khởi hành dự kiến. Hành khách không có hành lý ký gửi có thể đi thẳng tới khu vực soi chiếu an ninh với thẻ lên máy bay điện tử. Hành khách có hành lý ký gửi phải đến quầy gửi hành lý (bag drop) trước giờ đóng quầy 40 phút với chuyến bay nội địa.",
            "links": [SemanticLink(relation=RelationType.REQUIRES, target_id="CAAV_ID_DOCUMENT_DOMESTIC", description="Giấy tờ tùy thân hợp lệ")],
        },
        {
            "suffix": "SPECIAL_SPORTS_FEE",
            "service": ServiceDomain.SPECIAL_RULES,
            "title": "Chính sách vận chuyển bộ gậy golf và hành lý thể thao Vietnam Airlines",
            "infobox": InfoboxAttributes(fee_vnd=600000, extra={"golf_max_weight_kg": 23, "golf_included_in_standard_allowance": True}),
            "synonyms": ["mang bộ gậy golf VNA", "hành lý thể thao Vietnam Airlines", "phí golf VNA"],
            "summary": "Bộ gậy golf <=23kg có thể tính như 1 kiện trong tiêu chuẩn hành lý ký gửi miễn cước (nếu hạng vé có ký gửi) hoặc đóng phí gói đặc biệt 600.000 VND.",
            "body": "Vietnam Airlines cho phép hành khách mang 1 bộ dụng cụ chơi golf (tối đa 23kg) tính vào tiêu chuẩn hành lý ký gửi miễn cước của hạng vé (Phổ thông Linh hoạt và Thương gia). Nếu vượt quá số kiện miễn cước hoặc đi hạng Phổ thông Tiết kiệm không gồm ký gửi, hành khách cần đăng ký trước 24 giờ và thanh toán phí hành lý đặc biệt khoảng 600.000 VND/chặng nội địa.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_SPECIAL_BAGGAGE_RULE", description="Quy định đăng ký hành lý đặc biệt CAAV")],
        },
    ],
    AirlineCode.VIETJET_AIR: [
        {
            "suffix": "CABIN_DIMENSIONS",
            "service": ServiceDomain.CARRY_ON_BAGGAGE,
            "title": "Kích thước tiêu chuẩn hành lý xách tay của Vietjet Air",
            "infobox": InfoboxAttributes(dimensions_cm="56x36x23", extra={"small_bag_dimensions_cm": "30x20x10", "strict_total_weight_check": True}),
            "synonyms": ["kích thước xách tay Vietjet", "size vali Vietjet", "56x36x23 Vietjet"],
            "summary": "Kiện chính tối đa 56x36x23cm và 1 túi nhỏ tối đa 30x20x10cm, tổng trọng lượng cả 2 kiện không vượt quá hạn mức hạng vé (7kg cho Eco).",
            "body": "Vietjet Air quy định hành lý xách tay chính có kích thước tối đa 56cm x 36cm x 23cm, kèm 1 túi xách nhỏ (hoặc túi đựng laptop) không vượt quá 30cm x 20cm x 10cm (hoặc 40x30x10cm cho túi laptop). Lưu ý quan trọng: tổng trọng lượng của cả kiện chính và túi nhỏ cộng lại không được vượt quá giới hạn hạng vé (7kg đối với hạng Eco, tối đa 10kg với Deluxe trên một số chặng và 14kg với SkyBoss Business).",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_OVERSIZE_GENERAL", description="Xử lý vượt cân tại cửa khởi hành")],
        },
        {
            "suffix": "EXCESS_BAGGAGE_FEE",
            "service": ServiceDomain.CHECKED_BAGGAGE,
            "title": "Biểu phí mua thêm hành lý ký gửi và phí quá cân tại sân bay Vietjet Air",
            "infobox": InfoboxAttributes(fee_vnd=440000, extra={"prepaid_20kg_vnd": 220000, "airport_20kg_vnd": 440000, "airport_extra_per_kg_vnd": 50000}),
            "synonyms": ["phí mua hành lý Vietjet", "mua ký gửi VJ", "phí quá cân Vietjet tại sân bay"],
            "summary": "Mua trước gói 20kg online khoảng 220.000 VND; mua tại sân bay từ 440.000 VND trở lên và tính phí từng kg vượt (~50.000 VND/kg).",
            "body": "Hành khách bay Vietjet Air nên mua trước gói hành lý ký gửi qua website, ứng dụng hoặc OTA trước giờ khởi hành ít nhất 3 tiếng: gói 20kg nội địa khoảng 220.000 VND (chưa thuế VAT tùy thời điểm). Nếu mua trực tiếp tại sân bay hoặc bị phạt quá cân xách tay tại cửa ra máy bay, mức phí tăng gấp đôi (từ 440.000 VND cho gói cơ bản hoặc khoảng 50.000 VND cho mỗi kg vượt quá).",
            "links": [SemanticLink(relation=RelationType.SEE_ALSO, target_id="VJ_SPECIAL_SPORTS_FEE", description="Phí hành lý quá khổ/thể thao Vietjet")],
        },
        {
            "suffix": "NOSHOW_PENALTY",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy định bỏ chuyến (No-show) và trễ giờ đổi vé của Vietjet Air",
            "infobox": InfoboxAttributes(change_deadline_hours=3, extra={"eco_noshow_forfeit": True, "skyboss_change_after_flight_allowed": True}),
            "synonyms": ["no-show Vietjet", "bỏ chuyến VJ", "trễ chuyến Vietjet có đổi được không"],
            "summary": "Hạng Eco và Deluxe phải đổi trước giờ bay ít nhất 3 tiếng; nếu bỏ chuyến (no-show) sẽ mất giá trị vé. Riêng SkyBoss/Business có chính sách bảo lưu hoặc đổi linh hoạt có điều kiện.",
            "body": "Vietjet Air yêu cầu hành khách hạng Eco và Deluxe thực hiện thay đổi chuyến bay chậm nhất 3 giờ trước giờ khởi hành dự kiến. Nếu hành khách không làm thủ tục hoặc đến muộn sau giờ đóng quầy (no-show), vé Eco/Deluxe không được hoàn tiền và không được đổi sang chuyến kế tiếp. Riêng hạng SkyBoss Business được hỗ trợ bảo lưu định danh hoặc thay đổi có điều kiện nếu báo kịp thời theo quy định hạng vé.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_BOARDING_GATE_CLOSE", description="Quy định đóng cửa khởi hành 15 phút")],
        },
        {
            "suffix": "FARE_DIFFERENCE_RULE",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy định thu chênh lệch giá vé khi đổi chuyến Vietjet Air",
            "infobox": InfoboxAttributes(extra={"refund_if_cheaper": False, "change_deadline_hours": 3}),
            "synonyms": ["chênh lệch giá vé Vietjet", "đổi ngày bay Vietjet có mất tiền chênh lệch không"],
            "summary": "Mọi hạng vé Vietjet (kể cả Deluxe/SkyBoss miễn phí đổi) đều phải trả phần chênh lệch giá vé nếu chuyến bay mới có giá cao hơn; không hoàn dư nếu rẻ hơn.",
            "body": "Khi đổi ngày bay, giờ bay hoặc chặng bay trên Vietjet Air, kể cả các hạng vé được miễn phí dịch vụ đổi (Deluxe, SkyBoss), hành khách vẫn bắt buộc thanh toán phần chênh lệch giá vé nếu chuyến bay mới có mức giá cao hơn vé ban đầu. Trường hợp chuyến bay mới có giá thấp hơn, Vietjet không hoàn trả phần chênh lệch dư.",
            "links": [],
        },
        {
            "suffix": "REFUND_PROCESSING_TIME",
            "service": ServiceDomain.TICKET_REFUND,
            "title": "Chính sách bảo lưu định danh (Credit Shell) và hoàn vé Vietjet Air",
            "infobox": InfoboxAttributes(credit_shell_days=365, extra={"business_credit_shell_days": 730, "cash_refund_only_on_airline_fault": True}),
            "synonyms": ["credit shell Vietjet", "bảo lưu định danh VJ", "hoàn vé Vietjet bằng tiền mặt hay bảo lưu"],
            "summary": "Vietjet hoàn vé tự nguyện chủ yếu dưới dạng bảo lưu định danh (Credit Shell, hạn 365 ngày với Deluxe và 2 năm với SkyBoss Business); hoàn tiền mặt áp dụng khi hãng chậm >5h/hủy chuyến.",
            "body": "Đối với yêu cầu hoàn vé tự nguyện từ hành khách đủ điều kiện (hạng Deluxe, SkyBoss), Vietjet Air áp dụng hình thức hoàn bảo lưu định danh (Credit Shell) mang tên hành khách để mua vé mới trong thời hạn 365 ngày (Deluxe) hoặc 2 năm (SkyBoss Business) sau khi trừ phí bảo lưu. Hoàn tiền mặt về tài khoản ngân hàng chỉ áp dụng khi chuyến bay bị chậm từ 5 giờ trở lên hoặc bị hủy do lỗi hãng (xử lý trong 15-30 ngày làm việc).",
            "links": [SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_DELAY_COMPENSATION_RULE", description="Hoàn tiền miễn phí khi chuyến bay chậm >5 giờ")],
        },
        {
            "suffix": "ONLINE_CHECKIN_RULE",
            "service": ServiceDomain.CHECKIN_POLICY,
            "title": "Quy định làm thủ tục trực tuyến (Online Check-in) của Vietjet Air",
            "infobox": InfoboxAttributes(extra={"open_before_hours": 24, "close_before_hours": 1}),
            "synonyms": ["check-in online Vietjet", "làm thủ tục trực tuyến VJ", "app check-in Vietjet"],
            "summary": "Mở từ 24 giờ đến 1 giờ trước giờ bay nội địa; không áp dụng cho hành khách đi cùng em bé dưới 2 tuổi hoặc cần hỗ trợ đặc biệt.",
            "body": "Vietjet Air cho phép làm thủ tục trực tuyến qua website hoặc ứng dụng Vietjet từ 24 giờ đến 1 giờ trước giờ khởi hành cho các chuyến bay nội địa xuất phát từ các sân bay chính. Tính năng này không áp dụng cho hành khách mang thai, đi cùng trẻ sơ sinh dưới 2 tuổi, hành khách cần hỗ trợ y tế/xe lăn hoặc đoàn quá 9 khách (phải làm thủ tục trực tiếp tại quầy).",
            "links": [SemanticLink(relation=RelationType.REQUIRES, target_id="CAAV_ID_DOCUMENT_DOMESTIC", description="Giấy tờ tùy thân khi lên máy bay")],
        },
        {
            "suffix": "SPECIAL_SPORTS_FEE",
            "service": ServiceDomain.SPECIAL_RULES,
            "title": "Phí hành lý quá khổ và dụng cụ thể thao của Vietjet Air",
            "infobox": InfoboxAttributes(fee_vnd=450000, extra={"skyboss_business_free_golf": True, "max_dimension_cm": "200x119x81"}),
            "synonyms": ["hành lý quá khổ Vietjet", "mang bộ golf VJ", "phí hành lý cồng kềnh Vietjet"],
            "summary": "Hạng SkyBoss Business được miễn phí 1 bộ gậy golf; các hạng Eco/Deluxe phải mua gói hành lý quá khổ với phí khoảng 450.000 VND/chặng.",
            "body": "Hành khách hạng SkyBoss Business của Vietjet Air được miễn phí vận chuyển 1 bộ dụng cụ chơi golf (không quá 15kg-23kg tùy quy định kích thước). Các hạng Eco và Deluxe khi mang hành lý quá khổ hoặc dụng cụ thể thao (kích thước vượt 119x119x81cm nhưng trong giới hạn 200x119x81cm) phải mua gói hành lý quá khổ trước giờ bay với mức phí khoảng 450.000 VND/chặng nội địa.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_SPECIAL_BAGGAGE_RULE", description="Quy định chung hành lý đặc biệt CAAV")],
        },
    ],
    AirlineCode.BAMBOO_AIRWAYS: [
        {
            "suffix": "CABIN_DIMENSIONS",
            "service": ServiceDomain.CARRY_ON_BAGGAGE,
            "title": "Kích thước tiêu chuẩn hành lý xách tay của Bamboo Airways",
            "infobox": InfoboxAttributes(dimensions_cm="56x36x23", extra={"personal_item_cm": "40x30x10"}),
            "synonyms": ["kích thước xách tay Bamboo", "size vali Bamboo Airways", "56x36x23 QH"],
            "summary": "Kiện xách tay chính tối đa 56x36x23cm và 1 vật dụng cá nhân nhỏ tối đa 40x30x10cm.",
            "body": "Bamboo Airways quy định kích thước mỗi kiện hành lý xách tay chính không vượt quá 56cm x 36cm x 23cm. Ngoài kiện chính (7kg với hạng Phổ thông; 2 kiện x 7kg với hạng Thương gia), hành khách có thể mang 1 vật dụng cá nhân nhỏ (tối đa 40x30x10cm) nằm trong giới hạn trọng lượng quy định của hạng vé.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_OVERSIZE_GENERAL", description="Chuyển ký gửi nếu vượt khung đo")],
        },
        {
            "suffix": "EXCESS_BAGGAGE_FEE",
            "service": ServiceDomain.CHECKED_BAGGAGE,
            "title": "Biểu phí mua thêm hành lý ký gửi và quá cân của Bamboo Airways",
            "infobox": InfoboxAttributes(fee_vnd=450000, extra={"prepaid_20kg_vnd": 250000, "airport_20kg_vnd": 450000, "max_single_piece_kg": 32}),
            "synonyms": ["mua thêm hành lý Bamboo", "phí ký gửi QH", "phí quá cân Bamboo Airways"],
            "summary": "Mua trước gói 20kg nội địa khoảng 250.000 VND; mua tại sân bay khoảng 450.000 VND; mỗi kiện không vượt quá 32kg.",
            "body": "Hành khách Bamboo Airways mua trước gói hành lý ký gửi 20kg qua website/OTA trước giờ khởi hành tối thiểu 3 giờ có giá khoảng 250.000 VND/chặng nội địa. Mua trực tiếp tại sân bay có mức phí khoảng 450.000 VND/gói 20kg hoặc tính theo từng kg vượt. Theo quy định an toàn bốc xếp, mỗi kiện hành lý ký gửi đơn lẻ không được nặng quá 32kg.",
            "links": [SemanticLink(relation=RelationType.SEE_ALSO, target_id="QH_SPECIAL_SPORTS_FEE", description="Phí bộ golf và hành lý đặc biệt Bamboo")],
        },
        {
            "suffix": "NOSHOW_PENALTY",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy định phí bỏ chuyến (No-show) của Bamboo Airways",
            "infobox": InfoboxAttributes(fee_vnd=450000, extra={"cancel_before_hours": 3, "saver_max_noshow_forfeit": True}),
            "synonyms": ["no-show Bamboo", "bỏ chuyến QH", "lỡ chuyến Bamboo Airways"],
            "summary": "Không báo hủy trước 3 giờ trước giờ bay bị tính phí bỏ chuyến 450.000 VND (hạng Linh hoạt/Thương gia); hạng Economy Saver Max mất vé.",
            "body": "Hành khách Bamboo Airways không làm thủ tục hoặc hủy chỗ trong vòng 3 giờ trước giờ khởi hành bị áp dụng quy định bỏ chuyến (no-show). Hạng Phổ thông Linh hoạt và Thương gia phải đóng phí no-show 450.000 VND/chặng nội địa cộng phí đổi/hoàn nếu muốn sử dụng tiếp giá trị vé. Hạng Economy Saver Max bị mất toàn bộ giá trị vé khi no-show.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_BOARDING_GATE_CLOSE", description="Đóng cửa lên máy bay trước 15 phút")],
        },
        {
            "suffix": "FARE_DIFFERENCE_RULE",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy tắc tính chênh lệch giá vé khi đổi chuyến Bamboo Airways",
            "infobox": InfoboxAttributes(extra={"refund_if_cheaper": False}),
            "synonyms": ["chênh lệch giá vé Bamboo", "đổi vé QH tính tiền thế nào"],
            "summary": "Đổi vé Bamboo Airways luôn thu chênh lệch sang hạng giá bằng hoặc cao hơn (nếu có); không hoàn phần dư nếu chuyến mới rẻ hơn.",
            "body": "Khi đổi ngày bay hoặc hành trình với các hạng vé được phép của Bamboo Airways (Economy Flex, Business), hành khách thanh toán phí đổi theo hạng vé (nếu có) cộng toàn bộ phần chênh lệch giá vé và thuế phí phát sinh. Hãng không hoàn lại tiền thừa nếu chuyến bay mới có giá thấp hơn.",
            "links": [],
        },
        {
            "suffix": "REFUND_PROCESSING_TIME",
            "service": ServiceDomain.TICKET_REFUND,
            "title": "Thời gian và phương thức xử lý hoàn vé Bamboo Airways",
            "infobox": InfoboxAttributes(extra={"processing_working_days_min": 10, "processing_working_days_max": 15}),
            "synonyms": ["thời gian hoàn tiền Bamboo", "hoàn vé QH mất bao lâu"],
            "summary": "Hoàn vé về phương thức thanh toán ban đầu mất khoảng 10-15 ngày làm việc kể từ khi hồ sơ hoàn được duyệt.",
            "body": "Các vé đủ điều kiện hoàn của Bamboo Airways (Phổ thông Linh hoạt, Thương gia) sau khi trừ phí hoàn sẽ được giải ngân về tài khoản hoặc thẻ thanh toán ban đầu trong khoảng 10 đến 15 ngày làm việc. Nếu mua qua đại lý OTA, hành khách gửi yêu cầu hoàn qua OTA để đối soát và nhận tiền hoàn.",
            "links": [SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_DELAY_COMPENSATION_RULE", description="Hoàn miễn phí khi chậm chuyến >5 giờ")],
        },
        {
            "suffix": "ONLINE_CHECKIN_RULE",
            "service": ServiceDomain.CHECKIN_POLICY,
            "title": "Quy định làm thủ tục trực tuyến (Online Check-in) Bamboo Airways",
            "infobox": InfoboxAttributes(extra={"open_before_hours": 24, "close_before_hours": 1}),
            "synonyms": ["check-in online Bamboo", "làm thủ tục trực tuyến QH"],
            "summary": "Mở check-in trực tuyến từ 24 giờ đến 1 giờ trước giờ khởi hành nội địa; quầy gửi hành lý đóng trước 40 phút.",
            "body": "Bamboo Airways hỗ trợ làm thủ tục trực tuyến từ 24 giờ đến 1 giờ trước giờ bay dự kiến cho các chuyến bay nội địa. Hành khách không ký gửi có thể dùng thẻ lên máy bay trên điện thoại đi thẳng qua cửa an ninh; hành khách có ký gửi cần đến quầy bag-drop trước giờ đóng quầy 40 phút.",
            "links": [SemanticLink(relation=RelationType.REQUIRES, target_id="CAAV_ID_DOCUMENT_DOMESTIC", description="Giấy tờ tùy thân hợp lệ")],
        },
        {
            "suffix": "SPECIAL_SPORTS_FEE",
            "service": ServiceDomain.SPECIAL_RULES,
            "title": "Chính sách vận chuyển bộ gậy golf và hành lý đặc biệt Bamboo Airways",
            "infobox": InfoboxAttributes(fee_vnd=500000, extra={"golf_max_weight_kg": 23}),
            "synonyms": ["mang bộ gậy golf Bamboo", "phí thể thao QH"],
            "summary": "Bộ gậy golf <=23kg được tính vào hành lý miễn cước nếu hạng vé có ký gửi hoặc mua gói dịch vụ thể thao khoảng 500.000 VND/chặng.",
            "body": "Bamboo Airways cho phép vận chuyển 1 bộ dụng cụ chơi golf không vượt quá 23kg; nếu hành khách đi hạng vé không có hành lý ký gửi hoặc vượt tiêu chuẩn miễn cước, mức phí dịch vụ hành lý thể thao nội địa khoảng 500.000 VND/chặng và cần đăng ký trước tối thiểu 24 giờ.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_SPECIAL_BAGGAGE_RULE", description="Quy định đăng ký hành lý đặc biệt CAAV")],
        },
    ],
    AirlineCode.VIETRAVEL_AIRLINES: [
        {
            "suffix": "CABIN_DIMENSIONS",
            "service": ServiceDomain.CARRY_ON_BAGGAGE,
            "title": "Kích thước tiêu chuẩn hành lý xách tay của Vietravel Airlines",
            "infobox": InfoboxAttributes(dimensions_cm="56x36x23", extra={"max_total_cm": 115}),
            "synonyms": ["kích thước xách tay Vietravel", "size vali VU", "56x36x23 Vietravel"],
            "summary": "Mỗi kiện hành lý xách tay không vượt quá 56x36x23cm (tổng 3 chiều <=115cm).",
            "body": "Vietravel Airlines quy định kích thước tối đa cho hành lý xách tay là 56cm x 36cm x 23cm (tổng 3 chiều không quá 115cm). Hạng Phổ thông Tiết kiệm mang tối đa 7kg, hạng Phổ thông Linh hoạt và Hạng Cao cấp (Premium/Business) mang tối đa 12kg xách tay.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_OVERSIZE_GENERAL", description="Xử lý hành lý quá khổ tại sân bay")],
        },
        {
            "suffix": "EXCESS_BAGGAGE_FEE",
            "service": ServiceDomain.CHECKED_BAGGAGE,
            "title": "Biểu phí mua thêm hành lý ký gửi và quá cân của Vietravel Airlines",
            "infobox": InfoboxAttributes(fee_vnd=420000, extra={"prepaid_20kg_vnd": 230000, "airport_20kg_vnd": 420000}),
            "synonyms": ["mua thêm hành lý Vietravel", "phí ký gửi VU", "phí quá cân Vietravel Airlines"],
            "summary": "Mua trước gói 20kg nội địa khoảng 230.000 VND; mua trực tiếp tại sân bay khoảng 420.000 VND.",
            "body": "Hành khách bay Vietravel Airlines có thể mua trước gói hành lý ký gửi 20kg qua website hoặc đại lý OTA trước giờ khởi hành ít nhất 3 tiếng với giá khoảng 230.000 VND/chặng nội địa. Khi mua tại sân bay hoặc phát sinh hành lý quá cân tại quầy/cửa khởi hành, mức phí tăng lên khoảng 420.000 VND cho gói 20kg.",
            "links": [SemanticLink(relation=RelationType.SEE_ALSO, target_id="VU_SPECIAL_SPORTS_FEE", description="Phí hành lý đặc biệt Vietravel")],
        },
        {
            "suffix": "NOSHOW_PENALTY",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy định bỏ chuyến (No-show) của Vietravel Airlines",
            "infobox": InfoboxAttributes(fee_vnd=400000, change_deadline_hours=3),
            "synonyms": ["no-show Vietravel", "bỏ chuyến VU", "trễ chuyến Vietravel Airlines"],
            "summary": "Thay đổi phải thực hiện trước giờ bay tối thiểu 3 giờ; bỏ chuyến (no-show) áp dụng phí 400.000 VND cho hạng được phép đổi hoặc mất vé với hạng tiết kiệm.",
            "body": "Vietravel Airlines yêu cầu mọi yêu cầu đổi vé hoặc hủy chỗ phải thực hiện trước giờ khởi hành tối thiểu 3 tiếng. Hành khách bỏ chuyến (no-show) ở hạng Phổ thông Tiết kiệm sẽ mất toàn bộ giá trị vé; các hạng Linh hoạt và Cao cấp nếu được hỗ trợ xử lý sau giờ bay sẽ chịu phí no-show 400.000 VND cộng chênh lệch giá vé.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_BOARDING_GATE_CLOSE", description="Đóng cửa lên máy bay 15 phút trước giờ bay")],
        },
        {
            "suffix": "FARE_DIFFERENCE_RULE",
            "service": ServiceDomain.TICKET_CHANGE,
            "title": "Quy tắc tính chênh lệch giá vé khi đổi chuyến Vietravel Airlines",
            "infobox": InfoboxAttributes(extra={"refund_if_cheaper": False, "change_deadline_hours": 3}),
            "synonyms": ["chênh lệch giá vé Vietravel", "đổi ngày bay VU mất phí gì"],
            "summary": "Thu phí đổi theo hạng vé (nếu có) cộng chênh lệch sang giá vé mới cao hơn; không hoàn dư nếu chuyến mới rẻ hơn.",
            "body": "Khi thay đổi ngày giờ bay trên Vietravel Airlines (tối thiểu 3 giờ trước giờ khởi hành), hành khách thanh toán phí thay đổi theo điều kiện hạng vé cộng chênh lệch giá vé nếu chuyến mới cao hơn. Hãng không hoàn lại phần tiền thừa nếu chuyến bay mới có giá thấp hơn.",
            "links": [],
        },
        {
            "suffix": "REFUND_PROCESSING_TIME",
            "service": ServiceDomain.TICKET_REFUND,
            "title": "Chính sách hoàn vé sang voucher du lịch và hoàn tiền Vietravel Airlines",
            "infobox": InfoboxAttributes(credit_shell_days=365, extra={"processing_working_days": 15}),
            "synonyms": ["voucher Vietravel", "thời gian hoàn vé VU", "hoàn vé Vietravel mất bao lâu"],
            "summary": "Hạng Phổ thông Linh hoạt hoàn sang Travel Voucher hiệu lực 365 ngày; hạng Cao cấp hoàn tiền trong 15 ngày làm việc sau khi trừ phí hoàn.",
            "body": "Đối với Vietravel Airlines, hạng Phổ thông Linh hoạt hỗ trợ hoàn vé sang voucher du lịch (Travel Voucher) có thời hạn sử dụng 365 ngày sau khi trừ phí hoàn 350.000 VND. Hạng Cao cấp (Premium/Business) hỗ trợ hoàn tiền về phương thức thanh toán ban đầu trong khoảng 15 ngày làm việc sau khi trừ phí 300.000 VND.",
            "links": [SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_DELAY_COMPENSATION_RULE", description="Hoàn miễn phí khi chậm chuyến >5 giờ")],
        },
        {
            "suffix": "ONLINE_CHECKIN_RULE",
            "service": ServiceDomain.CHECKIN_POLICY,
            "title": "Quy định làm thủ tục trực tuyến (Online Check-in) Vietravel Airlines",
            "infobox": InfoboxAttributes(extra={"open_before_hours": 24, "close_before_hours": 1}),
            "synonyms": ["check-in online Vietravel", "làm thủ tục trực tuyến VU"],
            "summary": "Mở làm thủ tục trực tuyến từ 24 giờ đến 1 giờ trước giờ bay nội địa; hành khách có ký gửi cần đến quầy trước 40 phút.",
            "body": "Vietravel Airlines mở cổng làm thủ tục trực tuyến qua website từ 24 giờ đến 1 giờ trước giờ bay dự kiến trên các chặng nội địa chính. Hành khách không có hành lý ký gửi có thể đi thẳng tới cửa an ninh; hành khách có ký gửi phải gửi hành lý tại quầy trước giờ đóng quầy 40 phút.",
            "links": [SemanticLink(relation=RelationType.REQUIRES, target_id="CAAV_ID_DOCUMENT_DOMESTIC", description="Giấy tờ tùy thân bắt buộc")],
        },
        {
            "suffix": "SPECIAL_SPORTS_FEE",
            "service": ServiceDomain.SPECIAL_RULES,
            "title": "Chính sách vận chuyển dụng cụ thể thao và hành lý quá khổ Vietravel Airlines",
            "infobox": InfoboxAttributes(fee_vnd=450000, extra={"advance_notice_hours": 24}),
            "synonyms": ["hành lý đặc biệt Vietravel", "mang bộ golf VU"],
            "summary": "Đăng ký trước tối thiểu 24 giờ; phí xử lý hành lý quá khổ/dụng cụ thể thao khoảng 450.000 VND/chặng nội địa.",
            "body": "Hành khách Vietravel Airlines mang theo bộ gậy golf, xe đạp hoặc hành lý quá khổ cần đăng ký trước tối thiểu 24 giờ qua tổng đài hoặc đại lý OTA và thanh toán phí xử lý hành lý đặc biệt khoảng 450.000 VND/chặng nội địa.",
            "links": [SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_SPECIAL_BAGGAGE_RULE", description="Quy định chung hành lý đặc biệt CAAV")],
        },
    ],
}


def build_carrier_auxiliary_pages() -> list[WikiPolicyPage]:
    t_gen = TemporalWindow(valid_from=date(2022, 1, 1), valid_to=date(2026, 12, 31))
    pages: list[WikiPolicyPage] = []
    for airline, items in CARRIER_AUX_SPECS.items():
        prefix = AIRLINE_META[airline]["prefix"]
        aname = AIRLINE_META[airline]["name"]
        for spec in items:
            svc: ServiceDomain = spec["service"]
            pid = f"{prefix}_{spec['suffix']}"
            pages.append(
                WikiPolicyPage(
                    page_id=pid,
                    title=spec["title"],
                    is_auxiliary=True,
                    categories=[aname, SERVICE_META[svc]["name"], "Phụ phí & Ngoại lệ"],
                    metadata=TreeMetadata(
                        airline=airline,
                        service=svc,
                        fare_class=FareClass.GENERAL,
                        route_scope=RouteScope.DOMESTIC,
                        temporal=t_gen,
                        status=PolicyStatus.ACTIVE,
                    ),
                    tree_path=f"Aviation > {airline.value} > {svc.value} > general",
                    infobox=spec["infobox"],
                    synonyms=spec["synonyms"],
                    semantic_links=spec["links"],
                    summary=spec["summary"],
                    body=spec["body"],
                    source_ref=f"Biểu phí & Điều lệ vận chuyển {aname}",
                )
            )
    return pages


# ==============================================================================
# 3. CORE VERSIONED POLICY LEAVES (120 pages = 4 airlines x 5 services x 3 fares x 2 periods)
# ==============================================================================
# Structure: CORE_DATA[airline][service][fare] = {
#   "active": (summary, body, InfoboxAttributes),
#   "old":    (summary, body, InfoboxAttributes),
# }
CORE_DATA: dict[AirlineCode, dict[ServiceDomain, dict[FareClass, dict[str, tuple[str, str, InfoboxAttributes]]]]] = {
    AirlineCode.VIETNAM_AIRLINES: {
        ServiceDomain.CARRY_ON_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Tổng 12kg gồm 1 kiện 10kg và 1 phụ kiện 2kg.",
                    "Hành khách hạng Phổ thông Tiết kiệm (Economy Saver) của Vietnam Airlines được mang miễn phí tối đa 12kg hành lý xách tay, bao gồm 1 kiện chính không quá 10kg và 1 phụ kiện cá nhân không quá 2kg.",
                    InfoboxAttributes(weight_limit_kg=12.0, accessory_weight_kg=2.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tổng 10kg hành lý xách tay (quy định cũ giai đoạn 2022-2024).",
                    "Theo quy định cũ áp dụng giai đoạn 2022-2024, hành khách hạng Phổ thông Tiết kiệm của Vietnam Airlines chỉ được mang tổng cộng tối đa 10kg hành lý xách tay (đã được thay thế bởi hạn mức 12kg từ năm 2025).",
                    InfoboxAttributes(weight_limit_kg=10.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Tổng 12kg gồm 1 kiện 10kg và 1 phụ kiện 2kg.",
                    "Hành khách hạng Phổ thông Linh hoạt (Economy Flex) của Vietnam Airlines được mang miễn phí tối đa 12kg hành lý xách tay, gồm 1 kiện chính tối đa 10kg và 1 phụ kiện cá nhân tối đa 2kg.",
                    InfoboxAttributes(weight_limit_kg=12.0, accessory_weight_kg=2.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tổng 10kg hành lý xách tay (quy định cũ giai đoạn 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hành khách hạng Phổ thông Linh hoạt của Vietnam Airlines được mang tối đa 10kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=10.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Tổng 18kg gồm 2 kiện chính và 1 phụ kiện cá nhân.",
                    "Hành khách hạng Thương gia (Business) của Vietnam Airlines được mang miễn phí tối đa 18kg hành lý xách tay, gồm tối đa 2 kiện chính (mỗi kiện không quá 10kg) và 1 phụ kiện cá nhân.",
                    InfoboxAttributes(weight_limit_kg=18.0, pieces=2, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tổng 14kg hành lý xách tay (quy định cũ giai đoạn 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hành khách hạng Thương gia của Vietnam Airlines được mang tối đa 14kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=14.0, pieces=2, dimensions_cm="56x36x23"),
                ),
            },
        },
        ServiceDomain.CHECKED_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không bao gồm hành lý ký gửi miễn cước (0kg), cần mua thêm nếu có nhu cầu.",
                    "Hạng Phổ thông Tiết kiệm (Economy Saver) của Vietnam Airlines hiện hành (2025-2026) không bao gồm hành lý ký gửi miễn cước (0kg). Hành khách có nhu cầu ký gửi phải mua thêm gói 23kg trước chuyến bay hoặc tại sân bay.",
                    InfoboxAttributes(weight_limit_kg=0.0, pieces=0),
                ),
                "old": (
                    "Bao gồm 23kg hành lý ký gửi miễn cước (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, vé Phổ thông Tiết kiệm của Vietnam Airlines từng bao gồm sẵn 1 kiện 23kg hành lý ký gửi miễn cước trước khi hãng tách riêng gói ký gửi từ năm 2025.",
                    InfoboxAttributes(weight_limit_kg=23.0, pieces=1),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Bao gồm miễn phí 1 kiện 23kg hành lý ký gửi.",
                    "Hạng Phổ thông Linh hoạt (Economy Flex) của Vietnam Airlines bao gồm miễn phí 1 kiện hành lý ký gửi có trọng lượng tối đa 23kg (tổng 3 chiều không quá 158cm).",
                    InfoboxAttributes(weight_limit_kg=23.0, pieces=1),
                ),
                "old": (
                    "Bao gồm 20kg hành lý ký gửi hệ cân (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Vietnam Airlines áp dụng mức 20kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=20.0, pieces=1),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Bao gồm miễn phí 1 kiện 32kg hành lý ký gửi trên chặng nội địa.",
                    "Hạng Thương gia (Business) của Vietnam Airlines trên chặng nội địa bao gồm miễn phí 1 kiện hành lý ký gửi tối đa 32kg và được gắn thẻ ưu tiên trả hành lý.",
                    InfoboxAttributes(weight_limit_kg=32.0, pieces=1),
                ),
                "old": (
                    "Bao gồm 30kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Thương gia của Vietnam Airlines áp dụng mức 30kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=30.0, pieces=1),
                ),
            },
        },
        ServiceDomain.TICKET_REFUND: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không được phép hoàn vé.",
                    "Vé hạng Phổ thông Tiết kiệm (Economy Saver) của Vietnam Airlines không được phép hoàn vé trong điều kiện tự nguyện của hành khách (chỉ được hoàn miễn phí nếu chuyến bay chậm trên 5 giờ hoặc hủy do lỗi hãng).",
                    InfoboxAttributes(refundable=False),
                ),
                "old": (
                    "Được hoàn vé với phí 600.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, một số mức giá Phổ thông Tiết kiệm của Vietnam Airlines cho phép hoàn vé với mức phí 600.000 VND.",
                    InfoboxAttributes(refundable=True, fee_vnd=600000),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Được phép hoàn vé với phí 360.000 VND.",
                    "Vé hạng Phổ thông Linh hoạt (Economy Flex) của Vietnam Airlines được phép hoàn vé trước giờ bay với mức phí hoàn 360.000 VND/chặng nội địa (chưa bao gồm VAT nếu áp dụng).",
                    InfoboxAttributes(refundable=True, fee_vnd=360000),
                ),
                "old": (
                    "Được hoàn vé với phí 500.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Vietnam Airlines áp dụng phí hoàn vé là 500.000 VND.",
                    InfoboxAttributes(refundable=True, fee_vnd=500000),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Được phép hoàn vé trước giờ khởi hành với phí 360.000 VND.",
                    "Vé hạng Thương gia (Business) của Vietnam Airlines được phép hoàn vé trước giờ khởi hành với mức phí 360.000 VND/vé (phí cao hơn nếu hoàn trong giai đoạn cao điểm Tết theo thông báo hãng).",
                    InfoboxAttributes(refundable=True, fee_vnd=360000),
                ),
                "old": (
                    "Hoàn vé miễn phí (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, vé hạng Thương gia Linh hoạt của Vietnam Airlines được hoàn vé miễn phí trước giờ khởi hành.",
                    InfoboxAttributes(refundable=True, fee_vnd=0),
                ),
            },
        },
        ServiceDomain.TICKET_CHANGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Được đổi vé với phí 360.000 VND cộng chênh lệch giá vé.",
                    "Vé hạng Phổ thông Tiết kiệm (Economy Saver) của Vietnam Airlines được phép đổi ngày bay hoặc giờ bay trước giờ khởi hành ít nhất 3 tiếng với phí đổi 360.000 VND cộng chênh lệch giá vé phát sinh.",
                    InfoboxAttributes(changeable=True, fee_vnd=360000, change_deadline_hours=3),
                ),
                "old": (
                    "Không được phép đổi vé (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, vé siêu tiết kiệm của Vietnam Airlines không được phép thay đổi ngày giờ bay.",
                    InfoboxAttributes(changeable=False),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Miễn phí đổi vé trước giờ khởi hành, chỉ thu chênh lệch giá vé (nếu có).",
                    "Vé hạng Phổ thông Linh hoạt (Economy Flex) của Vietnam Airlines được miễn phí thay đổi ngày bay và giờ bay trước giờ khởi hành; hành khách chỉ cần thanh toán phần chênh lệch giá vé nếu chuyến bay mới cao hơn.",
                    InfoboxAttributes(changeable=True, fee_vnd=0, change_deadline_hours=3),
                ),
                "old": (
                    "Phí đổi vé 360.000 VND cộng chênh lệch giá vé (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Vietnam Airlines thu phí đổi vé 360.000 VND cộng chênh lệch giá vé.",
                    InfoboxAttributes(changeable=True, fee_vnd=360000),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Miễn phí đổi vé không giới hạn số lần trước giờ khởi hành, cộng chênh lệch giá vé.",
                    "Vé hạng Thương gia (Business) của Vietnam Airlines được miễn phí thay đổi ngày giờ bay không giới hạn số lần trước giờ khởi hành, chỉ thu chênh lệch giá vé nếu có.",
                    InfoboxAttributes(changeable=True, fee_vnd=0),
                ),
                "old": (
                    "Phí đổi vé 100.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Thương gia tiêu chuẩn của Vietnam Airlines thu phí đổi vé 100.000 VND/lần.",
                    InfoboxAttributes(changeable=True, fee_vnd=100000),
                ),
            },
        },
        ServiceDomain.CHECKIN_POLICY: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Quầy thủ tục nội địa đóng 40 phút trước giờ khởi hành.",
                    "Đối với hành khách hạng Phổ thông Tiết kiệm của Vietnam Airlines, quầy làm thủ tục chuyến bay nội địa mở trước 2 giờ và đóng đúng 40 phút trước giờ khởi hành dự kiến.",
                    InfoboxAttributes(deadline_before_departure_min=40),
                ),
                "old": (
                    "Quầy thủ tục nội địa đóng 30 phút trước giờ khởi hành (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy thủ tục nội địa của Vietnam Airlines đóng 30 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=30),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Quầy thủ tục nội địa đóng 40 phút trước giờ khởi hành; hỗ trợ check-in online trước 24 giờ.",
                    "Hành khách hạng Phổ thông Linh hoạt của Vietnam Airlines làm thủ tục tại quầy đóng trước 40 phút đối với chặng nội địa và có thể check-in trực tuyến từ 24 giờ đến 1 giờ trước giờ bay.",
                    InfoboxAttributes(deadline_before_departure_min=40),
                ),
                "old": (
                    "Quầy thủ tục nội địa đóng 30 phút trước giờ khởi hành (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy thủ tục nội địa của Vietnam Airlines cho hạng Phổ thông Linh hoạt đóng 30 phút trước giờ bay.",
                    InfoboxAttributes(deadline_before_departure_min=30),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Quầy ưu tiên SkyPriority đóng 40 phút trước giờ khởi hành nội địa.",
                    "Hành khách hạng Thương gia của Vietnam Airlines được phục vụ tại quầy ưu tiên SkyPriority (lối đi ưu tiên qua an ninh và phòng chờ Bông Sen), thời gian đóng quầy nội địa là 40 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=40, extra={"priority_counter": True, "lounge_access": True}),
                ),
                "old": (
                    "Quầy ưu tiên đóng 30 phút trước giờ khởi hành (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy ưu tiên hạng Thương gia của Vietnam Airlines đóng 30 phút trước giờ khởi hành nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=30, extra={"priority_counter": True}),
                ),
            },
        },
    },
    AirlineCode.VIETJET_AIR: {
        ServiceDomain.CARRY_ON_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Tối đa 7kg hành lý xách tay.",
                    "Hành khách hạng Phổ thông Tiết kiệm (Eco) của Vietjet Air được mang miễn phí tối đa 7kg hành lý xách tay (gồm 1 kiện chính và 1 túi nhỏ cộng lại không quá 7kg).",
                    InfoboxAttributes(weight_limit_kg=7.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "7kg kiện chính kèm 2kg túi nhỏ (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, Vietjet Air từng linh hoạt cho phép 7kg kiện chính và 1 túi nhỏ khoảng 2kg trên một số chặng trước khi siết chặt tổng 7kg từ năm 2025.",
                    InfoboxAttributes(weight_limit_kg=7.0, accessory_weight_kg=2.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Tối đa 7kg hành lý xách tay (một số chặng Deluxe hỗ trợ tới 10kg theo đường bay).",
                    "Hạng Phổ thông Linh hoạt (Deluxe) của Vietjet Air bao gồm 7kg hành lý xách tay cho chặng nội địa/ngắn (và nâng lên tối đa 10kg trên các chặng bay dài trên 7 tiếng theo thông báo hãng).",
                    InfoboxAttributes(weight_limit_kg=7.0, pieces=1, dimensions_cm="56x36x23", extra={"long_haul_deluxe_kg": 10.0}),
                ),
                "old": (
                    "Giới hạn cứng 7kg hành lý xách tay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Deluxe của Vietjet Air áp dụng giới hạn cứng 7kg hành lý xách tay trên tất cả các đường bay.",
                    InfoboxAttributes(weight_limit_kg=7.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Tối đa 14kg hành lý xách tay cho hạng SkyBoss Business.",
                    "Hành khách hạng Thương gia (SkyBoss Business) của Vietjet Air được mang miễn phí tối đa 14kg hành lý xách tay (tối đa 18kg trên đường bay dài quốc tế).",
                    InfoboxAttributes(weight_limit_kg=14.0, pieces=2, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tối đa 10kg hành lý xách tay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng SkyBoss của Vietjet Air áp dụng mức 10kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=10.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
        },
        ServiceDomain.CHECKED_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không bao gồm hành lý ký gửi (0kg), hành khách mua thêm theo gói.",
                    "Vé hạng Phổ thông Tiết kiệm (Eco) của Vietjet Air không bao gồm hành lý ký gửi miễn cước (0kg). Hành khách cần mua thêm gói 20kg, 30kg hoặc 40kg dưới dạng dịch vụ cộng thêm.",
                    InfoboxAttributes(weight_limit_kg=0.0, pieces=0),
                ),
                "old": (
                    "15kg hành lý ký gửi khuyến mãi (quy định cũ 2022-2024).",
                    "Theo chương trình cũ giai đoạn 2022-2024, một số gói vé Eco khuyến mãi của Vietjet Air từng tặng kèm 15kg hành lý ký gửi.",
                    InfoboxAttributes(weight_limit_kg=15.0, pieces=1),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Bao gồm miễn phí 20kg hành lý ký gửi (hạng Deluxe).",
                    "Vé hạng Phổ thông Linh hoạt (Deluxe) của Vietjet Air bao gồm miễn phí 20kg hành lý ký gửi trên các chuyến bay nội địa (40kg trên đường bay dài quốc tế).",
                    InfoboxAttributes(weight_limit_kg=20.0, pieces=1),
                ),
                "old": (
                    "Bao gồm 15kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Deluxe của Vietjet Air bao gồm 15kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=15.0, pieces=1),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Bao gồm miễn phí 40kg hành lý ký gửi và 1 bộ dụng cụ chơi golf (SkyBoss Business).",
                    "Hạng Thương gia (SkyBoss Business) của Vietjet Air bao gồm miễn phí 40kg hành lý ký gửi kèm 1 bộ dụng cụ chơi golf (nếu có) và ưu tiên nhận hành lý.",
                    InfoboxAttributes(weight_limit_kg=40.0, extra={"free_golf_set": True}),
                ),
                "old": (
                    "Bao gồm 30kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng SkyBoss của Vietjet Air bao gồm 30kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=30.0),
                ),
            },
        },
        ServiceDomain.TICKET_REFUND: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không hoàn vé; chỉ hoàn tiền/bảo lưu nếu chuyến bay chậm trên 5 giờ hoặc hủy do lỗi hãng.",
                    "Vé hạng Phổ thông Tiết kiệm (Eco) của Vietjet Air không được phép hoàn vé tự nguyện. Hành khách chỉ được hoàn tiền hoặc bảo lưu Credit Shell khi chuyến bay chậm từ 5 giờ trở lên hoặc hủy chuyến do lỗi hãng.",
                    InfoboxAttributes(refundable=False),
                ),
                "old": (
                    "Không hoàn vé dưới mọi hình thức tự nguyện (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Eco của Vietjet Air áp dụng quy tắc không hoàn vé nghiêm ngặt và không hỗ trợ bảo lưu tự nguyện.",
                    InfoboxAttributes(refundable=False),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Hoàn bảo lưu định danh (Credit Shell) hiệu lực 365 ngày có thu phí bảo lưu.",
                    "Vé hạng Phổ thông Linh hoạt (Deluxe) của Vietjet Air được phép hoàn vé dưới dạng bảo lưu định danh (Credit Shell) có hiệu lực 365 ngày kể từ ngày khởi hành dự kiến, có thu phí bảo lưu theo biểu phí hãng.",
                    InfoboxAttributes(refundable=True, credit_shell_days=365, fee_vnd=350000),
                ),
                "old": (
                    "Không hỗ trợ hoàn bảo lưu định danh (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Deluxe của Vietjet Air chưa hỗ trợ hoàn bảo lưu định danh Credit Shell.",
                    InfoboxAttributes(refundable=False),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Hoàn bảo lưu định danh (Credit Shell) hiệu lực 2 năm (730 ngày).",
                    "Vé hạng Thương gia (SkyBoss Business) của Vietjet Air được phép hoàn bảo lưu định danh (Credit Shell) có hiệu lực lên tới 2 năm (730 ngày) để đặt chuyến bay mới.",
                    InfoboxAttributes(refundable=True, credit_shell_days=730),
                ),
                "old": (
                    "Hoàn bảo lưu định danh hiệu lực 1 năm (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng SkyBoss của Vietjet Air có thời hạn bảo lưu định danh là 1 năm (365 ngày).",
                    InfoboxAttributes(refundable=True, credit_shell_days=365),
                ),
            },
        },
        ServiceDomain.TICKET_CHANGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Được đổi chuyến trước giờ bay ít nhất 3 tiếng với phí 350.000 VND cộng chênh lệch giá vé.",
                    "Vé hạng Phổ thông Tiết kiệm (Eco) của Vietjet Air được phép đổi ngày bay hoặc giờ bay trước giờ khởi hành tối thiểu 3 tiếng với mức phí đổi 350.000 VND/chặng nội địa cộng chênh lệch giá vé (nếu có).",
                    InfoboxAttributes(changeable=True, fee_vnd=350000, change_deadline_hours=3),
                ),
                "old": (
                    "Phí đổi vé 450.000 VND cộng chênh lệch giá vé (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Eco của Vietjet Air áp dụng mức phí đổi chuyến là 450.000 VND/chặng nội địa cộng chênh lệch giá vé.",
                    InfoboxAttributes(changeable=True, fee_vnd=450000, change_deadline_hours=3),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Miễn phí đổi chuyến bay và ngày bay trước 3 giờ, chỉ thu chênh lệch giá vé.",
                    "Vé hạng Phổ thông Linh hoạt (Deluxe) của Vietjet Air được miễn phí dịch vụ đổi chuyến bay và đổi ngày bay trước giờ khởi hành tối thiểu 3 giờ; hành khách chỉ trả phần chênh lệch giá vé nếu chuyến mới cao hơn.",
                    InfoboxAttributes(changeable=True, fee_vnd=0, change_deadline_hours=3),
                ),
                "old": (
                    "Phí đổi vé 350.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Deluxe của Vietjet Air vẫn áp dụng phí đổi vé 350.000 VND trên một số đường bay.",
                    InfoboxAttributes(changeable=True, fee_vnd=350000, change_deadline_hours=3),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Miễn phí đổi chuyến bay, ngày bay và hành trình, chỉ thu chênh lệch giá vé.",
                    "Vé hạng Thương gia (SkyBoss Business) của Vietjet Air được miễn phí thay đổi chuyến bay, ngày bay và hành trình; chỉ thu chênh lệch giá vé phát sinh nếu có.",
                    InfoboxAttributes(changeable=True, fee_vnd=0),
                ),
                "old": (
                    "Miễn phí đổi tối thiểu 6 giờ trước giờ bay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng SkyBoss của Vietjet Air yêu cầu đổi miễn phí trước giờ bay tối thiểu 6 giờ.",
                    InfoboxAttributes(changeable=True, fee_vnd=0, change_deadline_hours=6),
                ),
            },
        },
        ServiceDomain.CHECKIN_POLICY: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Quầy thủ tục nội địa đóng 40 phút trước giờ khởi hành.",
                    "Hành khách hạng Phổ thông Tiết kiệm (Eco) của Vietjet Air cần hoàn tất làm thủ tục tại quầy trước khi quầy đóng 40 phút trước giờ khởi hành nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=40),
                ),
                "old": (
                    "Quầy thủ tục nội địa đóng 35 phút trước giờ bay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, một số sân bay nội địa của Vietjet Air đóng quầy thủ tục 35 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=35),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Được ưu tiên làm thủ tục (quầy Deluxe), đóng quầy 40 phút trước giờ khởi hành nội địa.",
                    "Hành khách hạng Phổ thông Linh hoạt (Deluxe) của Vietjet Air được ưu tiên làm thủ tục tại quầy riêng, thời điểm đóng quầy nội địa là 40 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=40, extra={"priority_counter": True}),
                ),
                "old": (
                    "Đóng quầy 35 phút trước giờ bay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy làm thủ tục Deluxe nội địa của Vietjet Air đóng 35 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=35, extra={"priority_counter": True}),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Quầy riêng SkyBoss đóng 40 phút trước giờ khởi hành, kèm phòng chờ và xe đưa đón riêng.",
                    "Hành khách hạng Thương gia (SkyBoss Business) của Vietjet Air làm thủ tục tại quầy riêng SkyBoss (đóng 40 phút trước giờ bay nội địa), được ưu tiên lối đi an ninh, phòng chờ sang trọng và xe đưa đón ra tàu bay.",
                    InfoboxAttributes(deadline_before_departure_min=40, extra={"priority_counter": True, "lounge_access": True}),
                ),
                "old": (
                    "Quầy SkyBoss đóng 30 phút trước giờ bay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy riêng SkyBoss của Vietjet Air đóng 30 phút trước giờ khởi hành nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=30, extra={"priority_counter": True}),
                ),
            },
        },
    },
    AirlineCode.BAMBOO_AIRWAYS: {
        ServiceDomain.CARRY_ON_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Tối đa 7kg hành lý xách tay.",
                    "Hành khách hạng Phổ thông Tiết kiệm (Economy Saver / Saver Max) của Bamboo Airways được mang miễn phí 1 kiện hành lý xách tay tối đa 7kg.",
                    InfoboxAttributes(weight_limit_kg=7.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "7kg hành lý xách tay kèm 1 túi laptop riêng (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, Bamboo Airways cho phép mang 7kg xách tay cộng thêm 1 túi đựng laptop nhỏ tách biệt.",
                    InfoboxAttributes(weight_limit_kg=7.0, accessory_weight_kg=2.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Tối đa 7kg hành lý xách tay.",
                    "Hành khách hạng Phổ thông Linh hoạt (Economy Flex) của Bamboo Airways được mang miễn phí 1 kiện hành lý xách tay tối đa 7kg.",
                    InfoboxAttributes(weight_limit_kg=7.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "7kg hành lý xách tay kèm 1 túi laptop riêng (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Bamboo Airways bao gồm 7kg xách tay và 1 túi laptop nhỏ.",
                    InfoboxAttributes(weight_limit_kg=7.0, accessory_weight_kg=2.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Tối đa 14kg hành lý xách tay (2 kiện x 7kg).",
                    "Hành khách hạng Thương gia (Business) của Bamboo Airways được mang miễn phí tối đa 14kg hành lý xách tay, chia thành 2 kiện (mỗi kiện không vượt quá 7kg).",
                    InfoboxAttributes(weight_limit_kg=14.0, pieces=2, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tối đa 14kg hành lý xách tay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Thương gia của Bamboo Airways áp dụng mức 14kg hành lý xách tay (2 kiện x 7kg).",
                    InfoboxAttributes(weight_limit_kg=14.0, pieces=2, dimensions_cm="56x36x23"),
                ),
            },
        },
        ServiceDomain.CHECKED_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không bao gồm hành lý ký gửi miễn cước (0kg).",
                    "Hạng Phổ thông Tiết kiệm (Economy Saver Max) của Bamboo Airways không bao gồm hành lý ký gửi miễn cước (0kg); hành khách phải mua thêm gói hành lý nếu có nhu cầu.",
                    InfoboxAttributes(weight_limit_kg=0.0, pieces=0),
                ),
                "old": (
                    "Bao gồm 20kg hành lý ký gửi miễn cước (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Tiết kiệm của Bamboo Airways từng bao gồm sẵn 20kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=20.0, pieces=1),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Bao gồm miễn phí 20kg hành lý ký gửi.",
                    "Hạng Phổ thông Linh hoạt (Economy Flex) của Bamboo Airways bao gồm miễn phí 20kg hành lý ký gửi cho mỗi hành khách trên chuyến bay nội địa.",
                    InfoboxAttributes(weight_limit_kg=20.0, pieces=1),
                ),
                "old": (
                    "Bao gồm 25kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Economy Flex của Bamboo Airways từng bao gồm 25kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=25.0, pieces=1),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Bao gồm miễn phí 40kg hành lý ký gửi.",
                    "Hạng Thương gia (Business) của Bamboo Airways bao gồm miễn phí 40kg hành lý ký gửi (mỗi kiện không quá 32kg) và ưu tiên trả hành lý.",
                    InfoboxAttributes(weight_limit_kg=40.0),
                ),
                "old": (
                    "Bao gồm 30kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Business Smart của Bamboo Airways áp dụng mức 30kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=30.0),
                ),
            },
        },
        ServiceDomain.TICKET_REFUND: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không được phép hoàn vé.",
                    "Vé hạng Phổ thông Tiết kiệm (Economy Saver Max) của Bamboo Airways không được phép hoàn vé trong mọi trường hợp hủy tự nguyện.",
                    InfoboxAttributes(refundable=False),
                ),
                "old": (
                    "Hoàn vé với phí 500.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Economy Saver tiêu chuẩn của Bamboo Airways cho phép hoàn vé với phí 500.000 VND.",
                    InfoboxAttributes(refundable=True, fee_vnd=500000),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Được hoàn vé trước giờ khởi hành với phí 400.000 VND.",
                    "Vé hạng Phổ thông Linh hoạt (Economy Flex) của Bamboo Airways được phép hoàn vé trước giờ khởi hành với mức phí 400.000 VND/chặng nội địa.",
                    InfoboxAttributes(refundable=True, fee_vnd=400000),
                ),
                "old": (
                    "Hoàn vé với phí 300.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Bamboo Airways thu phí hoàn vé 300.000 VND.",
                    InfoboxAttributes(refundable=True, fee_vnd=300000),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Được hoàn vé với phí 300.000 VND.",
                    "Vé hạng Thương gia (Business) của Bamboo Airways được phép hoàn vé trước giờ khởi hành với mức phí hoàn 300.000 VND/chặng nội địa.",
                    InfoboxAttributes(refundable=True, fee_vnd=300000),
                ),
                "old": (
                    "Hoàn vé miễn phí (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Business Flex của Bamboo Airways được hoàn vé miễn phí.",
                    InfoboxAttributes(refundable=True, fee_vnd=0),
                ),
            },
        },
        ServiceDomain.TICKET_CHANGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không được phép đổi vé (đối với Economy Saver Max).",
                    "Vé hạng Phổ thông Tiết kiệm (Economy Saver Max) của Bamboo Airways không được phép thay đổi ngày bay, giờ bay hoặc hành trình.",
                    InfoboxAttributes(changeable=False),
                ),
                "old": (
                    "Được đổi vé với phí 350.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Economy Saver của Bamboo Airways cho phép đổi chuyến với phí 350.000 VND cộng chênh lệch giá vé.",
                    InfoboxAttributes(changeable=True, fee_vnd=350000),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Miễn phí đổi vé trước giờ khởi hành, cộng chênh lệch giá vé.",
                    "Vé hạng Phổ thông Linh hoạt (Economy Flex) của Bamboo Airways được miễn phí thay đổi ngày bay và giờ bay trước giờ khởi hành ít nhất 3 tiếng, chỉ thu chênh lệch giá vé nếu có.",
                    InfoboxAttributes(changeable=True, fee_vnd=0, change_deadline_hours=3),
                ),
                "old": (
                    "Phí đổi vé 200.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Bamboo Airways thu phí đổi vé 200.000 VND cộng chênh lệch.",
                    InfoboxAttributes(changeable=True, fee_vnd=200000),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Miễn phí đổi vé cộng chênh lệch giá vé.",
                    "Vé hạng Thương gia (Business) của Bamboo Airways được miễn phí đổi ngày bay, giờ bay và hành trình trước giờ khởi hành, chỉ thu phần chênh lệch giá vé nếu chuyến mới cao hơn.",
                    InfoboxAttributes(changeable=True, fee_vnd=0),
                ),
                "old": (
                    "Miễn phí đổi vé (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Thương gia của Bamboo Airways áp dụng chính sách đổi vé miễn phí.",
                    InfoboxAttributes(changeable=True, fee_vnd=0),
                ),
            },
        },
        ServiceDomain.CHECKIN_POLICY: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Quầy thủ tục nội địa đóng 40 phút trước giờ khởi hành.",
                    "Hành khách hạng Phổ thông Tiết kiệm của Bamboo Airways làm thủ tục tại quầy đóng đúng 40 phút trước giờ khởi hành trên các chuyến bay nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=40),
                ),
                "old": (
                    "Quầy thủ tục đóng 30 phút trước giờ khởi hành (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy thủ tục nội địa của Bamboo Airways đóng 30 phút trước giờ bay.",
                    InfoboxAttributes(deadline_before_departure_min=30),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Quầy thủ tục nội địa đóng 40 phút trước giờ khởi hành.",
                    "Hành khách hạng Phổ thông Linh hoạt của Bamboo Airways hoàn tất thủ tục tại quầy trước giờ đóng quầy 40 phút đối với chặng bay nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=40),
                ),
                "old": (
                    "Quầy thủ tục đóng 30 phút trước giờ khởi hành (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy thủ tục nội địa của Bamboo Airways đóng 30 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=30),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Quầy ưu tiên Thương gia đóng 40 phút trước giờ khởi hành nội địa.",
                    "Hành khách hạng Thương gia của Bamboo Airways được làm thủ tục tại quầy ưu tiên riêng (đóng 40 phút trước giờ bay nội địa) kèm quyền sử dụng phòng chờ Thương gia.",
                    InfoboxAttributes(deadline_before_departure_min=40, extra={"priority_counter": True, "lounge_access": True}),
                ),
                "old": (
                    "Quầy Thương gia đóng 30 phút trước giờ khởi hành (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy ưu tiên hạng Thương gia Bamboo Airways đóng 30 phút trước giờ bay nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=30, extra={"priority_counter": True}),
                ),
            },
        },
    },
    AirlineCode.VIETRAVEL_AIRLINES: {
        ServiceDomain.CARRY_ON_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Tối đa 7kg hành lý xách tay.",
                    "Hành khách hạng Phổ thông Tiết kiệm của Vietravel Airlines được mang miễn phí tối đa 7kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=7.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tối đa 7kg hành lý xách tay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Tiết kiệm của Vietravel Airlines áp dụng mức 7kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=7.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Tối đa 12kg hành lý xách tay.",
                    "Hành khách hạng Phổ thông Linh hoạt của Vietravel Airlines được mang miễn phí tối đa 12kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=12.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tối đa 10kg hành lý xách tay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Vietravel Airlines áp dụng mức 10kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=10.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Tối đa 12kg hành lý xách tay (hạng Cao cấp / Premium).",
                    "Hành khách hạng Thương gia / Cao cấp (Premium) của Vietravel Airlines được mang miễn phí tối đa 12kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=12.0, pieces=1, dimensions_cm="56x36x23"),
                ),
                "old": (
                    "Tối đa 10kg hành lý xách tay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Cao cấp của Vietravel Airlines áp dụng mức 10kg hành lý xách tay.",
                    InfoboxAttributes(weight_limit_kg=10.0, pieces=1, dimensions_cm="56x36x23"),
                ),
            },
        },
        ServiceDomain.CHECKED_BAGGAGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không bao gồm hành lý ký gửi miễn cước (0kg).",
                    "Vé hạng Phổ thông Tiết kiệm của Vietravel Airlines không bao gồm hành lý ký gửi miễn cước (0kg); hành khách cần mua thêm gói ký gửi nếu có nhu cầu.",
                    InfoboxAttributes(weight_limit_kg=0.0, pieces=0),
                ),
                "old": (
                    "Bao gồm 15kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, một số hạng vé Tiết kiệm của Vietravel Airlines bao gồm 15kg hành lý ký gửi.",
                    InfoboxAttributes(weight_limit_kg=15.0, pieces=1),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Bao gồm miễn phí 20kg hành lý ký gửi.",
                    "Vé hạng Phổ thông Linh hoạt của Vietravel Airlines bao gồm miễn phí 20kg hành lý ký gửi.",
                    InfoboxAttributes(weight_limit_kg=20.0, pieces=1),
                ),
                "old": (
                    "Bao gồm 20kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Vietravel Airlines bao gồm 20kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=20.0, pieces=1),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Bao gồm miễn phí 30kg hành lý ký gửi.",
                    "Vé hạng Thương gia / Cao cấp (Premium) của Vietravel Airlines bao gồm miễn phí 30kg hành lý ký gửi và ưu tiên hành lý.",
                    InfoboxAttributes(weight_limit_kg=30.0),
                ),
                "old": (
                    "Bao gồm 25kg hành lý ký gửi (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Cao cấp của Vietravel Airlines bao gồm 25kg hành lý ký gửi miễn cước.",
                    InfoboxAttributes(weight_limit_kg=25.0),
                ),
            },
        },
        ServiceDomain.TICKET_REFUND: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Không được phép hoàn vé.",
                    "Vé hạng Phổ thông Tiết kiệm của Vietravel Airlines không được phép hoàn vé trong trường hợp hủy tự nguyện.",
                    InfoboxAttributes(refundable=False),
                ),
                "old": (
                    "Không được phép hoàn vé (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Tiết kiệm của Vietravel Airlines không hỗ trợ hoàn vé.",
                    InfoboxAttributes(refundable=False),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Hoàn vé sang Travel Voucher (hiệu lực 365 ngày) với phí 350.000 VND.",
                    "Vé hạng Phổ thông Linh hoạt của Vietravel Airlines được phép hoàn vé dưới dạng Travel Voucher có thời hạn 365 ngày với mức phí 350.000 VND/chặng.",
                    InfoboxAttributes(refundable=True, fee_vnd=350000, credit_shell_days=365),
                ),
                "old": (
                    "Phí hoàn vé 450.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Vietravel Airlines áp dụng phí hoàn vé 450.000 VND.",
                    InfoboxAttributes(refundable=True, fee_vnd=450000),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Được hoàn vé với phí 300.000 VND.",
                    "Vé hạng Thương gia / Cao cấp (Premium) của Vietravel Airlines được phép hoàn vé trước giờ khởi hành với mức phí 300.000 VND/chặng.",
                    InfoboxAttributes(refundable=True, fee_vnd=300000),
                ),
                "old": (
                    "Phí hoàn vé 350.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Cao cấp của Vietravel Airlines thu phí hoàn vé 350.000 VND.",
                    InfoboxAttributes(refundable=True, fee_vnd=350000),
                ),
            },
        },
        ServiceDomain.TICKET_CHANGE: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Được đổi chuyến trước 3 giờ với phí 350.000 VND cộng chênh lệch giá vé.",
                    "Vé hạng Phổ thông Tiết kiệm của Vietravel Airlines được phép đổi ngày giờ bay trước giờ khởi hành ít nhất 3 tiếng với phí đổi 350.000 VND cộng chênh lệch giá vé.",
                    InfoboxAttributes(changeable=True, fee_vnd=350000, change_deadline_hours=3),
                ),
                "old": (
                    "Phí đổi vé 400.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Tiết kiệm của Vietravel Airlines thu phí đổi vé 400.000 VND cộng chênh lệch.",
                    InfoboxAttributes(changeable=True, fee_vnd=400000, change_deadline_hours=3),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Miễn phí đổi chuyến trước 3 giờ, cộng chênh lệch giá vé.",
                    "Vé hạng Phổ thông Linh hoạt của Vietravel Airlines được miễn phí đổi ngày bay và giờ bay trước giờ khởi hành ít nhất 3 giờ, chỉ thu chênh lệch giá vé nếu chuyến mới cao hơn.",
                    InfoboxAttributes(changeable=True, fee_vnd=0, change_deadline_hours=3),
                ),
                "old": (
                    "Phí đổi vé 250.000 VND (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Phổ thông Linh hoạt của Vietravel Airlines thu phí đổi vé 250.000 VND.",
                    InfoboxAttributes(changeable=True, fee_vnd=250000, change_deadline_hours=3),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Miễn phí đổi chuyến trước 3 giờ, cộng chênh lệch giá vé.",
                    "Vé hạng Thương gia / Cao cấp (Premium) của Vietravel Airlines được miễn phí đổi ngày giờ bay trước giờ khởi hành ít nhất 3 giờ, chỉ thu chênh lệch giá vé nếu có.",
                    InfoboxAttributes(changeable=True, fee_vnd=0, change_deadline_hours=3),
                ),
                "old": (
                    "Miễn phí đổi vé (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, hạng Cao cấp của Vietravel Airlines áp dụng đổi vé miễn phí.",
                    InfoboxAttributes(changeable=True, fee_vnd=0),
                ),
            },
        },
        ServiceDomain.CHECKIN_POLICY: {
            FareClass.ECONOMY_SAVER: {
                "active": (
                    "Quầy thủ tục nội địa đóng 40 phút trước giờ khởi hành.",
                    "Hành khách hạng Phổ thông Tiết kiệm của Vietravel Airlines làm thủ tục tại quầy nội địa đóng 40 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=40),
                ),
                "old": (
                    "Quầy thủ tục đóng 30 phút trước giờ bay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy thủ tục nội địa của Vietravel Airlines đóng 30 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=30),
                ),
            },
            FareClass.ECONOMY_FLEX: {
                "active": (
                    "Quầy thủ tục nội địa đóng 40 phút trước giờ khởi hành.",
                    "Hành khách hạng Phổ thông Linh hoạt của Vietravel Airlines hoàn tất thủ tục tại quầy trước 40 phút so với giờ khởi hành nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=40),
                ),
                "old": (
                    "Quầy thủ tục đóng 30 phút trước giờ bay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy thủ tục nội địa của Vietravel Airlines đóng 30 phút trước giờ khởi hành.",
                    InfoboxAttributes(deadline_before_departure_min=30),
                ),
            },
            FareClass.BUSINESS: {
                "active": (
                    "Quầy ưu tiên đóng 40 phút trước giờ khởi hành nội địa.",
                    "Hành khách hạng Thương gia / Cao cấp (Premium) của Vietravel Airlines được phục vụ tại quầy ưu tiên riêng, đóng quầy 40 phút trước giờ khởi hành nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=40, extra={"priority_counter": True}),
                ),
                "old": (
                    "Quầy ưu tiên đóng 30 phút trước giờ bay (quy định cũ 2022-2024).",
                    "Theo quy định cũ giai đoạn 2022-2024, quầy ưu tiên của Vietravel Airlines đóng 30 phút trước giờ bay nội địa.",
                    InfoboxAttributes(deadline_before_departure_min=30, extra={"priority_counter": True}),
                ),
            },
        },
    },
}


def _build_service_links(airline: AirlineCode, service: ServiceDomain) -> list[SemanticLink]:
    p = AIRLINE_META[airline]["prefix"]
    if service == ServiceDomain.CARRY_ON_BAGGAGE:
        return [
            SemanticLink(relation=RelationType.REQUIRES, target_id=f"{p}_CABIN_DIMENSIONS", description="Kích thước hành lý xách tay tiêu chuẩn"),
            SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_LIQUID_RULE", description="Quy định mang chất lỏng & mỹ phẩm"),
            SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_LITHIUM_BATTERY_RULE", description="Quy định pin lithium & sạc dự phòng"),
            SemanticLink(relation=RelationType.RELATED_FEE, target_id=f"{p}_EXCESS_BAGGAGE_FEE", description="Phí quá cân/quá khổ khi chuyển ký gửi"),
            SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_DANGEROUS_GOODS_PROHIBITED", description="Danh mục vật phẩm cấm xách tay"),
        ]
    if service == ServiceDomain.CHECKED_BAGGAGE:
        return [
            SemanticLink(relation=RelationType.RELATED_FEE, target_id=f"{p}_EXCESS_BAGGAGE_FEE", description="Biểu phí mua thêm hành lý & quá cân"),
            SemanticLink(relation=RelationType.SEE_ALSO, target_id=f"{p}_SPECIAL_SPORTS_FEE", description="Chính sách bộ golf & hành lý thể thao"),
            SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_LITHIUM_BATTERY_RULE", description="Cấm để pin sạc dự phòng trong ký gửi"),
            SemanticLink(relation=RelationType.GOVERNED_BY, target_id="CAAV_SPECIAL_BAGGAGE_RULE", description="Quy định hành lý đặc biệt CAAV"),
        ]
    if service == ServiceDomain.TICKET_REFUND:
        return [
            SemanticLink(relation=RelationType.SEE_ALSO, target_id=f"{p}_REFUND_PROCESSING_TIME", description="Thời gian và phương thức hoàn tiền/Credit Shell"),
            SemanticLink(relation=RelationType.RELATED_FEE, target_id=f"{p}_NOSHOW_PENALTY", description="Ảnh hưởng của phí bỏ chuyến (No-show)"),
            SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_DELAY_COMPENSATION_RULE", description="Ngoại lệ hoàn vé miễn phí khi chậm >5 giờ"),
        ]
    if service == ServiceDomain.TICKET_CHANGE:
        return [
            SemanticLink(relation=RelationType.REQUIRES, target_id=f"{p}_FARE_DIFFERENCE_RULE", description="Quy tắc tính chênh lệch giá vé"),
            SemanticLink(relation=RelationType.RELATED_FEE, target_id=f"{p}_NOSHOW_PENALTY", description="Phí bỏ chuyến nếu đổi muộn hoặc trễ giờ"),
            SemanticLink(relation=RelationType.HAS_EXCEPTION, target_id="CAAV_DELAY_COMPENSATION_RULE", description="Hỗ trợ đổi chuyến miễn phí khi hãng hủy/chậm chuyến"),
        ]
    if service == ServiceDomain.CHECKIN_POLICY:
        return [
            SemanticLink(relation=RelationType.REQUIRES, target_id="CAAV_ID_DOCUMENT_DOMESTIC", description="Giấy tờ tùy thân bắt buộc khi check-in"),
            SemanticLink(relation=RelationType.REQUIRES, target_id="CAAV_BOARDING_GATE_CLOSE", description="Thời điểm đóng cửa khởi hành 15 phút"),
            SemanticLink(relation=RelationType.SEE_ALSO, target_id=f"{p}_ONLINE_CHECKIN_RULE", description="Hướng dẫn và khung giờ check-in trực tuyến"),
            SemanticLink(relation=RelationType.RELATED_FEE, target_id=f"{p}_NOSHOW_PENALTY", description="Hậu quả bỏ chuyến nếu đến muộn sau đóng quầy"),
        ]
    return []


def build_core_policy_pages() -> list[WikiPolicyPage]:
    t_active = TemporalWindow(valid_from=date(2025, 1, 1), valid_to=date(2026, 12, 31))
    t_old = TemporalWindow(valid_from=date(2022, 1, 1), valid_to=date(2024, 12, 31))
    pages: list[WikiPolicyPage] = []

    for airline, svc_map in CORE_DATA.items():
        prefix = AIRLINE_META[airline]["prefix"]
        aname = AIRLINE_META[airline]["name"]
        for service, fare_map in svc_map.items():
            scode = SERVICE_META[service]["code"]
            sname = SERVICE_META[service]["name"]
            for fare, versions in fare_map.items():
                fcode = FARE_META[fare]["code"]
                fname = FARE_META[fare]["name"]

                active_id = f"{prefix}_{scode}_{fcode}_2025"
                old_id = f"{prefix}_{scode}_{fcode}_2022"

                active_summary, active_body, active_infobox = versions["active"]
                old_summary, old_body, old_infobox = versions["old"]

                base_links = _build_service_links(airline, service)
                active_links = [
                    SemanticLink(
                        relation=RelationType.SUPERSEDES,
                        target_id=old_id,
                        description="Thay thế quy định giai đoạn 2022-2024",
                    ),
                    *base_links,
                ]

                syns = list(
                    dict.fromkeys(
                        AIRLINE_META[airline]["synonyms"][:3]
                        + SERVICE_META[service]["synonyms"][:3]
                        + FARE_META[fare]["synonyms"][:3]
                    )
                )

                # Active 2025-2026 policy leaf
                pages.append(
                    WikiPolicyPage(
                        page_id=active_id,
                        title=f"{sname} {aname} — {fname} (2025-2026)",
                        is_auxiliary=False,
                        categories=[aname, sname, fname, "Hiệu lực 2025-2026"],
                        metadata=TreeMetadata(
                            airline=airline,
                            service=service,
                            fare_class=fare,
                            route_scope=RouteScope.DOMESTIC,
                            temporal=t_active,
                            status=PolicyStatus.ACTIVE,
                        ),
                        tree_path=f"Aviation > {airline.value} > {service.value} > {fare.value}",
                        infobox=active_infobox,
                        synonyms=syns,
                        semantic_links=active_links,
                        summary=active_summary,
                        body=active_body,
                        source_ref=f"Điều kiện giá vé & Chính sách {aname} (2025-2026)",
                    )
                )

                # Superseded 2022-2024 policy leaf
                pages.append(
                    WikiPolicyPage(
                        page_id=old_id,
                        title=f"{sname} {aname} — {fname} (Quy định cũ 2022-2024)",
                        is_auxiliary=False,
                        categories=[aname, sname, fname, "Quy định cũ 2022-2024"],
                        metadata=TreeMetadata(
                            airline=airline,
                            service=service,
                            fare_class=fare,
                            route_scope=RouteScope.DOMESTIC,
                            temporal=t_old,
                            status=PolicyStatus.SUPERSEDED,
                        ),
                        tree_path=f"Aviation > {airline.value} > {service.value} > {fare.value}",
                        infobox=old_infobox,
                        synonyms=syns + ["quy định cũ", "2023"],
                        semantic_links=base_links,
                        summary=old_summary,
                        body=old_body,
                        source_ref=f"Lưu trữ Chính sách {aname} (2022-2024)",
                    )
                )

    return pages


def build_full_wiki_kb() -> list[WikiPolicyPage]:
    return build_core_policy_pages() + build_caav_pages() + build_carrier_auxiliary_pages()


def save_wiki_kb(output_path: Path | str = Path("data/wiki_pages/aviation_wiki_kb.json")) -> list[WikiPolicyPage]:
    pages = build_full_wiki_kb()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "1.0",
        "framework": "Aviation Wiki-Based Semantic Knowledge Framework (Paper 1 - C1 & C2)",
        "total_pages": len(pages),
        "core_policy_pages": sum(1 for p in pages if not p.is_auxiliary),
        "auxiliary_concept_pages": sum(1 for p in pages if p.is_auxiliary),
        "pages": [p.model_dump(mode="json") for p in pages],
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return pages


if __name__ == "__main__":
    kb = save_wiki_kb()
    print(f"Built Aviation Wiki KB: {len(kb)} pages saved to data/wiki_pages/aviation_wiki_kb.json")

"""
Authoritative domain taxonomy metadata & bilingual redirects for the
Aviation Wiki-Based Semantic Knowledge Framework (Vietjet Air, Sun PhuQuoc Airways, CAAV).
"""

from __future__ import annotations

from typing import Any

from src.schema import AirlineCode, FareClass, ServiceDomain

AIRLINE_META: dict[AirlineCode, dict[str, Any]] = {
    AirlineCode.VIETJET_AIR: {
        "prefix": "VJ",
        "name": "Vietjet Air",
        "synonyms": [
            "Vietjet Air",
            "Vietjet",
            "VietJet",
            "VJ",
            "VJC",
            "hãng Vietjet",
            "hãng bay Vietjet",
        ],
    },
    AirlineCode.SUN_PHUQUOC_AIRWAYS: {
        "prefix": "SPA",
        "name": "Sun PhuQuoc Airways",
        "synonyms": [
            "Sun PhuQuoc Airways",
            "Sun PhuQuoc",
            "Sun Phú Quốc Airways",
            "Sun Phú Quốc",
            "SPA",
            "9G",
            "hãng Sun PhuQuoc",
            "hãng Sun Phú Quốc",
        ],
    },
    AirlineCode.CAAV_GENERAL: {
        "prefix": "CAAV",
        "name": "Cục Hàng không Việt Nam (CAAV)",
        "synonyms": [
            "CAAV",
            "Cục Hàng không",
            "Cục Hàng không Việt Nam",
            "quy định chung hàng không",
            "an ninh hàng không",
        ],
    },
    # Legacy carriers kept for backward compatibility with earlier prototype scripts
    AirlineCode.VIETNAM_AIRLINES: {
        "prefix": "VNA",
        "name": "Vietnam Airlines",
        "synonyms": ["Vietnam Airlines", "VNA", "VN", "hãng quốc gia"],
    },
    AirlineCode.BAMBOO_AIRWAYS: {
        "prefix": "QH",
        "name": "Bamboo Airways",
        "synonyms": ["Bamboo Airways", "Bamboo", "QH", "Tre Việt"],
    },
    AirlineCode.VIETRAVEL_AIRLINES: {
        "prefix": "VU",
        "name": "Vietravel Airlines",
        "synonyms": ["Vietravel Airlines", "Vietravel", "VU"],
    },
}

SERVICE_META: dict[ServiceDomain, dict[str, Any]] = {
    ServiceDomain.CARRY_ON_BAGGAGE: {
        "code": "CARRYON",
        "name": "Hành lý xách tay",
        "synonyms": [
            "hành lý xách tay",
            "xách tay",
            "carry-on baggage",
            "carry-on",
            "cabin baggage",
            "túi xách lên máy bay",
            "chất lỏng",
            "pin dự phòng",
            "sạc dự phòng",
        ],
    },
    ServiceDomain.CHECKED_BAGGAGE: {
        "code": "CHECKED",
        "name": "Hành lý ký gửi",
        "synonyms": [
            "hành lý ký gửi",
            "ký gửi",
            "checked baggage",
            "mua thêm hành lý",
            "hành lý quá cước",
            "hành lý quá cân",
            "hành lý miễn cước",
            "hành lý đặc biệt",
        ],
    },
    ServiceDomain.TICKET_REFUND: {
        "code": "REFUND",
        "name": "Hoàn vé & Bảo lưu",
        "synonyms": [
            "hoàn vé",
            "hủy vé",
            "trả vé",
            "hoàn tiền",
            "bảo lưu định danh",
            "credit shell",
            "ticket refund",
            "refund",
        ],
    },
    ServiceDomain.TICKET_CHANGE: {
        "code": "CHANGE",
        "name": "Đổi vé, đổi lịch bay & đổi tên",
        "synonyms": [
            "đổi vé",
            "đổi ngày bay",
            "đổi giờ bay",
            "đổi chuyến",
            "đổi hành trình",
            "đổi chặng",
            "đổi tên",
            "sửa tên",
            "no-show",
            "bỏ chuyến",
            "nâng hạng",
            "ticket change",
        ],
    },
    ServiceDomain.CHECKIN_POLICY: {
        "code": "CHECKIN",
        "name": "Làm thủ tục (Check-in) & Giấy tờ tùy thân",
        "synonyms": [
            "làm thủ tục",
            "check-in",
            "checkin",
            "check in",
            "quầy thủ tục",
            "thẻ lên tàu bay",
            "boarding pass",
            "cửa khởi hành",
            "giấy tờ tùy thân",
            "cccd",
            "vneid",
            "hộ chiếu",
            "visa",
            "thị thực",
        ],
    },
    ServiceDomain.SPECIAL_RULES: {
        "code": "SPECIAL",
        "name": "Dịch vụ đặc biệt, phụ phí & quyền lợi hành khách",
        "synonyms": [
            "dịch vụ đặc biệt",
            "trẻ em",
            "trẻ sơ sinh",
            "em bé",
            "phụ nữ mang thai",
            "bà bầu",
            "thú cưng",
            "xe lăn",
            "chậm chuyến",
            "hủy chuyến",
            "delay",
            "bồi thường",
            "chọn chỗ",
            "phòng chờ",
            "bảo hiểm",
            "hóa đơn vat",
            "nối chuyến",
            "thanh toán",
            "phụ phí",
        ],
    },
}

FARE_META: dict[FareClass, dict[str, Any]] = {
    # Vietjet Air
    FareClass.ECO: {
        "code": "ECO",
        "name": "Eco (Vietjet Air)",
        "synonyms": ["hạng Eco", "vé Eco", "Eco", "phổ thông Eco"],
    },
    FareClass.DELUXE: {
        "code": "DELUXE",
        "name": "Deluxe (Vietjet Air)",
        "synonyms": ["hạng Deluxe", "vé Deluxe", "Deluxe"],
    },
    FareClass.SKYBOSS: {
        "code": "SKYBOSS",
        "name": "SkyBoss (Vietjet Air)",
        "synonyms": ["hạng SkyBoss", "vé SkyBoss", "SkyBoss"],
    },
    FareClass.SKYBOSS_BUSINESS: {
        "code": "SBOSS_BIZ",
        "name": "SkyBoss Business / Business (Vietjet Air)",
        "synonyms": ["SkyBoss Business", "hạng Business Vietjet", "Thương gia Vietjet"],
    },
    # Sun PhuQuoc Airways
    FareClass.ECONOMY_LITE: {
        "code": "ECO_LITE",
        "name": "Economy Lite (Sun PhuQuoc Airways)",
        "synonyms": ["Economy Lite", "Phổ thông Tiết kiệm", "hạng Lite", "vé Lite"],
    },
    FareClass.ECONOMY_CLASSIC: {
        "code": "ECO_CLASSIC",
        "name": "Economy Classic (Sun PhuQuoc Airways)",
        "synonyms": ["Economy Classic", "Phổ thông Tiêu chuẩn", "hạng Classic"],
    },
    FareClass.ECONOMY_FLEX: {
        "code": "ECO_FLEX",
        "name": "Economy Flex",
        "synonyms": ["Economy Flex", "Phổ thông Linh hoạt", "hạng Flex"],
    },
    FareClass.ECONOMY_PLUS: {
        "code": "ECO_PLUS",
        "name": "Economy Plus (Sun PhuQuoc Airways)",
        "synonyms": ["Economy Plus", "Phổ thông Plus"],
    },
    FareClass.PREMIUM_ECONOMY_FLEX: {
        "code": "PREM_ECO_FLEX",
        "name": "Premium Economy Flex (Sun PhuQuoc Airways)",
        "synonyms": ["Premium Economy Flex", "Phổ thông Đặc biệt Linh hoạt"],
    },
    FareClass.PREMIUM_ECONOMY_PLUS: {
        "code": "PREM_ECO_PLUS",
        "name": "Premium Economy Plus (Sun PhuQuoc Airways)",
        "synonyms": ["Premium Economy Plus", "Phổ thông Đặc biệt Plus", "Premium Economy"],
    },
    FareClass.BUSINESS_PRIME: {
        "code": "BIZ_PRIME",
        "name": "Business Prime (Sun PhuQuoc Airways)",
        "synonyms": ["Business Prime", "Thương gia Prime"],
    },
    FareClass.BUSINESS_ELITE: {
        "code": "BIZ_ELITE",
        "name": "Business Elite (Sun PhuQuoc Airways)",
        "synonyms": ["Business Elite", "Thương gia Elite"],
    },
    # Generic / Legacy
    FareClass.ECONOMY_SAVER: {
        "code": "ECO_SAVER",
        "name": "Economy Saver",
        "synonyms": ["Economy Saver", "vé siêu tiết kiệm"],
    },
    FareClass.BUSINESS: {
        "code": "BUSINESS",
        "name": "Business",
        "synonyms": ["hạng Thương gia", "Thương gia", "Business Class", "Business"],
    },
    FareClass.GENERAL: {
        "code": "GENERAL",
        "name": "Áp dụng chung mọi hạng vé",
        "synonyms": ["áp dụng chung", "mọi hạng vé", "tất cả hành khách"],
    },
}

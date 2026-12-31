"""Địa chỉ trang ICD-11 cho người đọc."""

import re
from urllib.parse import unquote

OFFICIAL_BROWSER = "https://icd.who.int/browse/latest-release/mms/en#"
_ENTITY = re.compile(r"/icd/entity/(\d+)(?:/mms)?(/unspecified|/other)?$")


def official_url(url):
    """Đổi liên kết tới trang bản nháp của WHO (dev11) sang trang ICD-11 chính thức, bản mới nhất.

    Dữ liệu nhập từ WHO ghi sẵn địa chỉ bản nháp. Dữ liệu gốc được giữ nguyên trong CSDL (kèm mã kiểm
    tra của từng phiên bản), chỉ đổi lúc trả ra cho người đọc. Địa chỉ dạng khác giữ nguyên.
    """
    if not url or not url.startswith("https://icd.who.int/dev11/"):
        return url
    match = _ENTITY.search(unquote(url))
    return OFFICIAL_BROWSER + match[1] + (match[2] or "") if match else url

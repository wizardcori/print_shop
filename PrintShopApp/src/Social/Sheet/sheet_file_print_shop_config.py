from __future__ import annotations

from datetime import datetime
from typing import Any, List, Tuple

from Social.Sheet.sheet_registry import SheetFileSpec, SheetStructureSchema
from Social.Sheet.sheet_file_base import SheetFileBase


class PrintShopConfigSheetFile(SheetFileBase):
    """Print Shop Config 시트 전용 관리 클래스."""

    alias: str = "print_shop_config"
    sheet_id: str = "1igVU8LInwI6qWbkzE1rIT_kAd0Qxk5w09i0CNwdtzt8"
    config_tab_name: str = "settings"
    headers: Tuple[str, ...] = (
        "time",
        "project",
        "order",
        "config_name",
        "value",
        "status",
        "assignee",
    )
    max_daily_records: int = 20
    spec: SheetFileSpec = SheetFileSpec(
        alias=alias,
        spreadsheet_id=sheet_id,
        structure=SheetStructureSchema(
            config_tab_name=config_tab_name,
            headers=headers,
            max_daily_records=max_daily_records,
        ),
    )

    def get_sample_data(self) -> List[List[Any]]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return [
            [now, "샘플 프로젝트", "시트 연동 테스트", "1h", "진행중", "테스터"],
        ]


print_shop_config = PrintShopConfigSheetFile()

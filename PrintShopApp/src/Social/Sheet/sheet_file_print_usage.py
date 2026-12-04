from __future__ import annotations

from datetime import datetime
from typing import Any, List, Tuple

from Social.Sheet.sheet_registry import SheetFileSpec, SheetStructureSchema
from Social.Sheet.sheet_file_base import SheetFileBase


class PrintUsageSheetFile(SheetFileBase):
    """Print Usage 시트 전용 관리 클래스."""

    alias: str = "printusage"
    sheet_id: str = "1LTY51B77hc_yqp0gQVi7-mvYpPut0Un05aVuApU8AVw"
    config_tab_name: str = "config"
    headers: Tuple[str, ...] = ("일시", "항목", "구분", "금액", "비고")
    max_daily_records: int = 10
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
            [now, "샘플 점심식사", "식비", 11000, "테스트 샘플"],
            [now, "샘플 대중교통", "교통비", 1500, "테스트 샘플"],
        ]


print_usage = PrintUsageSheetFile()

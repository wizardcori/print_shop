from __future__ import annotations

from typing import Optional

from Social.Sheet.account_config import GoogleAuthManager, SheetAccountConfig
from Social.Sheet.sheet_service import SheetService
from Social.Sheet.sheet_registry import SheetFileSpec, SheetStructureSchema
from Social.Sheet.sheet_structure import ResolvedSheetStructure, SheetStructureUpdater
from Social.Sheet.sheet_base import create_single_sheet_service, sync_single_sheet_structure

PRINT_USAGE_ALIAS = "printusage"
PRINT_USAGE_SHEET_ID = "1LTY51B77hc_yqp0gQVi7-mvYpPut0Un05aVuApU8AVw"

PRINT_USAGE_SPEC = SheetFileSpec(
    alias=PRINT_USAGE_ALIAS,
    spreadsheet_id=PRINT_USAGE_SHEET_ID,
    structure=SheetStructureSchema(
        config_tab_name="config",
        headers=("일시", "항목", "구분", "금액", "비고"),
        max_daily_records=10,
    ),
)


def sync_print_usage_structure(
    *,
    target_month: Optional[str] = None,
    overwrite_config: bool = True,
    update_worksheet_headers: bool = True,
    updater: Optional[SheetStructureUpdater] = None,
) -> ResolvedSheetStructure:
    return sync_single_sheet_structure(
        PRINT_USAGE_SPEC,
        updater=updater,
        target_month=target_month,
        overwrite_config=overwrite_config,
        update_worksheet_headers=update_worksheet_headers,
    )


def get_print_usage_service(
    *,
    auth_manager: Optional[GoogleAuthManager] = None,
    config_store: Optional[SheetAccountConfig] = None,
    updater: Optional[SheetStructureUpdater] = None,
) -> SheetService:
    return create_single_sheet_service(
        PRINT_USAGE_SPEC,
        auth_manager=auth_manager,
        config_store=config_store,
        updater=updater,
    )

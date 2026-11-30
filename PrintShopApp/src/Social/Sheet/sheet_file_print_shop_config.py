from __future__ import annotations

from typing import Optional

from Social.Sheet.account_config import GoogleAuthManager, SheetAccountConfig
from Social.Sheet.sheet_service import SheetService
from Social.Sheet.sheet_registry import SheetFileSpec, SheetStructureSchema
from Social.Sheet.sheet_structure import ResolvedSheetStructure, SheetStructureUpdater
from Social.Sheet.sheet_base import create_single_sheet_service, sync_single_sheet_structure

PRINT_SHOP_CONFIG_ALIAS = "print_shop_config"
PRINT_SHOP_CONFIG_SHEET_ID = "1igVU8LInwI6qWbkzE1rIT_kAd0Qxk5w09i0CNwdtzt8"


PRINT_SHOP_CONFIG_SPEC = SheetFileSpec(
    alias=PRINT_SHOP_CONFIG_ALIAS,
    spreadsheet_id=PRINT_SHOP_CONFIG_SHEET_ID,
    structure=SheetStructureSchema(
        config_tab_name="settings",
        headers=("날짜", "프로젝트", "작업내용", "소요시간", "상태", "담당자"),
        max_daily_records=20,
    ),
)


def sync_print_shop_config_structure(
    *,
    target_month: Optional[str] = None,
    overwrite_config: bool = True,
    update_worksheet_headers: bool = True,
    updater: Optional[SheetStructureUpdater] = None,
) -> ResolvedSheetStructure:
    return sync_single_sheet_structure(
        PRINT_SHOP_CONFIG_SPEC,
        updater=updater,
        target_month=target_month,
        overwrite_config=overwrite_config,
        update_worksheet_headers=update_worksheet_headers,
    )


def get_print_shop_config_service(
    *,
    auth_manager: Optional[GoogleAuthManager] = None,
    config_store: Optional[SheetAccountConfig] = None,
    updater: Optional[SheetStructureUpdater] = None,
) -> SheetService:
    return create_single_sheet_service(
        PRINT_SHOP_CONFIG_SPEC,
        auth_manager=auth_manager,
        config_store=config_store,
        updater=updater,
    )

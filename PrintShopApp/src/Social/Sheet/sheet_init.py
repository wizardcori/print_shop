from __future__ import annotations

from typing import Dict, Iterable, Optional

from Social.Sheet.account_config import GoogleAuthManager, SheetAccountConfig
from Social.Sheet.sheet_registry import SheetFileSpec, SheetRegistry
from Social.Sheet.sheet_structure import ResolvedSheetStructure, SheetStructureUpdater
from Social.Sheet.sheet_base import sync_single_sheet_structure
from Social.Sheet.sheet_file_print_usage import (
    PRINT_USAGE_ALIAS,
    PRINT_USAGE_SPEC,
    get_print_usage_service,
    sync_print_usage_structure,
)
from Social.Sheet.sheet_file_print_shop_config import (
    PRINT_SHOP_CONFIG_ALIAS,
    PRINT_SHOP_CONFIG_SPEC,
    get_print_shop_config_service,
    sync_print_shop_config_structure,
)

ALL_SHEET_SPECS: Dict[str, SheetFileSpec] = {
    PRINT_USAGE_ALIAS: PRINT_USAGE_SPEC,
    PRINT_SHOP_CONFIG_ALIAS: PRINT_SHOP_CONFIG_SPEC,
}


def build_all_sheets_registry(
    *,
    auth_manager: Optional[GoogleAuthManager] = None,
    config_store: Optional[SheetAccountConfig] = None,
    default_alias: str = PRINT_USAGE_ALIAS,
) -> SheetRegistry:
    auth = auth_manager or GoogleAuthManager.from_store(config_store)
    return SheetRegistry(
        auth_manager=auth,
        specs=list(ALL_SHEET_SPECS.values()),
        default_alias=default_alias,
    )


def sync_all_sheets(
    *,
    aliases: Optional[Iterable[str]] = None,
    target_month: Optional[str] = None,
    overwrite_config: bool = True,
    update_worksheet_headers: bool = True,
    updater: Optional[SheetStructureUpdater] = None,
) -> Dict[str, ResolvedSheetStructure]:
    target_aliases = list(aliases) if aliases is not None else list(ALL_SHEET_SPECS.keys())
    results: Dict[str, ResolvedSheetStructure] = {}
    for alias in target_aliases:
        spec = ALL_SHEET_SPECS[alias]
        results[alias] = sync_single_sheet_structure(
            spec,
            updater=updater,
            target_month=target_month,
            overwrite_config=overwrite_config,
            update_worksheet_headers=update_worksheet_headers,
        )
    return results


# 1. 전체 시트 구조 동기화 (필요 시 특정 시트만 sync_print_usage_structure() 호출 가능)
# sync_all_sheets(overwrite_config=True, update_worksheet_headers=True)

from __future__ import annotations

from typing import Dict, Iterable, Optional

from Social.Sheet.account_config import GoogleAuthManager, SheetAccountConfig
from Social.Sheet.sheet_file_print_shop_config import print_shop_config
from Social.Sheet.sheet_file_print_usage import print_usage
from Social.Sheet.sheet_registry import SheetFileSpec, SheetRegistry
from Social.Sheet.sheet_structure import ResolvedSheetStructure, SheetStructureUpdater

ALL_SHEET_FILES = (
    print_usage,
    print_shop_config,
)

ALL_SHEET_SPECS: Dict[str, SheetFileSpec] = {
    sheet_file.alias: sheet_file.spec for sheet_file in ALL_SHEET_FILES
}


def build_all_sheets_registry(
    *,
    auth_manager: Optional[GoogleAuthManager] = None,
    config_store: Optional[SheetAccountConfig] = None,
    default_alias: str = print_usage.alias,
) -> SheetRegistry:
    auth = auth_manager or GoogleAuthManager.from_store(config_store)
    return SheetRegistry(
        auth_manager=auth,
        specs=[sheet_file.spec for sheet_file in ALL_SHEET_FILES],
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
    sheet_map = {sheet_file.alias: sheet_file for sheet_file in ALL_SHEET_FILES}
    target_aliases = list(aliases) if aliases is not None else list(sheet_map.keys())
    results: Dict[str, ResolvedSheetStructure] = {}
    for alias in target_aliases:
        sheet_file = sheet_map[alias]
        results[alias] = sheet_file.sync_structure(
            updater=updater,
            target_month=target_month,
            overwrite_config=overwrite_config,
            update_worksheet_headers=update_worksheet_headers,
        )
    return results


# 1. 전체 시트 구조 동기화 (필요 시 특정 시트만 print_usage.sync_structure() 호출 가능)
# sync_all_sheets(overwrite_config=True, update_worksheet_headers=True)

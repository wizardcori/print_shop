from __future__ import annotations

from typing import Optional

from Social.Sheet.account_config import GoogleAuthManager, SheetAccountConfig
from Social.Sheet.sheet_service import SheetService
from Social.Sheet.sheet_registry import SheetFileSpec, SheetRegistry
from Social.Sheet.sheet_structure import ResolvedSheetStructure, SheetStructureUpdater


def build_single_sheet_registry(
    spec: SheetFileSpec,
    *,
    auth_manager: Optional[GoogleAuthManager] = None,
    config_store: Optional[SheetAccountConfig] = None,
) -> SheetRegistry:
    auth = auth_manager or GoogleAuthManager.from_store(config_store)
    return SheetRegistry(
        auth_manager=auth,
        specs=[spec],
        default_alias=spec.alias,
    )


def sync_single_sheet_structure(
    spec: SheetFileSpec,
    *,
    registry: Optional[SheetRegistry] = None,
    updater: Optional[SheetStructureUpdater] = None,
    target_month: Optional[str] = None,
    overwrite_config: bool = True,
    update_worksheet_headers: bool = True,
) -> ResolvedSheetStructure:
    target_registry = registry or build_single_sheet_registry(spec)
    target_updater = updater or SheetStructureUpdater()
    ss = target_registry.open_spreadsheet(spec.alias)
    return target_updater.apply_structure_update(
        ss,
        spec,
        target_month=target_month,
        overwrite_config=overwrite_config,
        update_worksheet_headers=update_worksheet_headers,
    )


def create_single_sheet_service(
    spec: SheetFileSpec,
    *,
    auth_manager: Optional[GoogleAuthManager] = None,
    config_store: Optional[SheetAccountConfig] = None,
    updater: Optional[SheetStructureUpdater] = None,
) -> SheetService:
    registry = build_single_sheet_registry(
        spec,
        auth_manager=auth_manager,
        config_store=config_store,
    )
    return SheetService(
        registry=registry,
        structure_updater=updater or SheetStructureUpdater(),
    )

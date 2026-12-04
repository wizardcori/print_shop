from __future__ import annotations

from typing import Any, List, Optional, Tuple

from Social.Sheet.account_config import GoogleAuthManager, SheetAccountConfig
from Social.Sheet.sheet_base import create_single_sheet_service, sync_single_sheet_structure
from Social.Sheet.sheet_registry import SheetFileSpec, SheetStructureSchema
from Social.Sheet.sheet_service import SheetService
from Social.Sheet.sheet_structure import ResolvedSheetStructure, SheetStructureUpdater


class SheetFileBase:
    """단일 스프레드시트 파일 관리를 위한 공통 기반 클래스."""

    alias: str
    sheet_id: str
    config_tab_name: str = "config"
    headers: Tuple[str, ...] = ()
    max_daily_records: int = 10
    spec: SheetFileSpec

    def __init__(self, spec: Optional[SheetFileSpec] = None) -> None:
        if spec is not None:
            self.spec = spec
            self.alias = spec.alias
            self.sheet_id = spec.spreadsheet_id
            self.config_tab_name = spec.structure.config_tab_name
            self.headers = spec.structure.headers
            self.max_daily_records = spec.structure.max_daily_records
        elif not hasattr(self, "spec"):
            if not all(hasattr(self, attr) for attr in ("alias", "sheet_id", "headers")):
                raise AttributeError("SheetFileSpec 또는 필수 클래스 속성이 정의되지 않았습니다.")
            self.spec = SheetFileSpec(
                alias=self.alias,
                spreadsheet_id=self.sheet_id,
                structure=SheetStructureSchema(
                    config_tab_name=self.config_tab_name,
                    headers=self.headers,
                    max_daily_records=self.max_daily_records,
                ),
            )

    def sync_structure(
        self,
        *,
        target_month: Optional[str] = None,
        overwrite_config: bool = True,
        update_worksheet_headers: bool = True,
        updater: Optional[SheetStructureUpdater] = None,
    ) -> ResolvedSheetStructure:
        return sync_single_sheet_structure(
            self.spec,
            updater=updater,
            target_month=target_month,
            overwrite_config=overwrite_config,
            update_worksheet_headers=update_worksheet_headers,
        )

    def get_service(
        self,
        *,
        auth_manager: Optional[GoogleAuthManager] = None,
        config_store: Optional[SheetAccountConfig] = None,
        updater: Optional[SheetStructureUpdater] = None,
    ) -> SheetService:
        return create_single_sheet_service(
            self.spec,
            auth_manager=auth_manager,
            config_store=config_store,
            updater=updater,
        )

    def get_sample_data(self) -> List[List[Any]]:
        raise NotImplementedError("서브클래스에서 get_sample_data()를 구현해야 합니다.")

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any, Dict, Final, List, Mapping, Optional, Sequence

import gspread

from Common.config import ConfigType, FileConfigManager
from Social.Sheet.account_config import GoogleAuthManager, SheetAccountConfig


class SheetConstants:
    """스프레드시트 및 월별 탭 운영 기본 상수"""

    DEFAULT_ALIAS: Final[str] = "default"
    SPREADSHEET_ID: Final[str] = "여기에_시트_ID_입력"
    SPREADSHEET_TITLE: Final[Optional[str]] = None

    CONFIG_TAB_NAME: Final[str] = "config"
    ACCOUNT_CONFIG_TAB_NAME: Final[str] = SheetAccountConfig.section
    DEFAULT_ROWS_PER_SHEET: Final[int] = 1000
    DEFAULT_COLS_PER_SHEET: Final[int] = 20

    KEY_TARGET_MONTH: Final[str] = "target_month"
    KEY_HEADERS: Final[str] = "headers"
    KEY_MAX_DAILY_RECORDS: Final[str] = "max_daily_records"

    DEFAULT_HEADERS: Final[list[str]] = ["일시", "항목", "구분", "금액", "비고"]
    DEFAULT_MAX_DAILY_RECORDS: Final[int] = 5


def extract_spreadsheet_id(id_or_url: str) -> str:
    """스프레드시트 ID 또는 전체 URL에서 순수 시트 ID를 추출합니다."""
    value = (id_or_url or "").strip()
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", value)
    return match.group(1) if match else value


def build_spreadsheet_url(spreadsheet_id: Optional[str]) -> Optional[str]:
    """시트 ID로부터 편집 URL을 생성합니다."""
    if not spreadsheet_id:
        return None
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"


@dataclass(frozen=True)
class SheetFileEntry:
    """개별 스프레드시트 파일(문서) 설정"""

    alias: str
    spreadsheet_id: str = SheetConstants.SPREADSHEET_ID
    title: Optional[str] = SheetConstants.SPREADSHEET_TITLE
    config_tab_name: str = SheetConstants.CONFIG_TAB_NAME
    default_rows: int = SheetConstants.DEFAULT_ROWS_PER_SHEET
    default_cols: int = SheetConstants.DEFAULT_COLS_PER_SHEET
    default_headers: tuple[str, ...] = tuple(SheetConstants.DEFAULT_HEADERS)
    max_daily_records: int = SheetConstants.DEFAULT_MAX_DAILY_RECORDS
    account_file_path: Optional[str] = None  # None이면 공용 auth_manager 설정 사용
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        normalized_id = extract_spreadsheet_id(self.spreadsheet_id)
        object.__setattr__(self, "spreadsheet_id", normalized_id)

    @property
    def url(self) -> Optional[str]:
        return build_spreadsheet_url(self.spreadsheet_id)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alias": self.alias,
            "spreadsheet_id": self.spreadsheet_id,
            "title": self.title,
            "config_tab_name": self.config_tab_name,
            "default_rows": self.default_rows,
            "default_cols": self.default_cols,
            "default_headers": list(self.default_headers),
            "max_daily_records": self.max_daily_records,
            "account_file_path": self.account_file_path,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], fallback_alias: str = "") -> "SheetFileEntry":
        headers_raw = data.get("default_headers", SheetConstants.DEFAULT_HEADERS)
        if isinstance(headers_raw, str):
            headers = [h.strip() for h in headers_raw.split(",") if h.strip()]
        else:
            headers = list(headers_raw or SheetConstants.DEFAULT_HEADERS)

        meta_raw = data.get("metadata")
        metadata = dict(meta_raw) if isinstance(meta_raw, Mapping) else {}

        return cls(
            alias=str(data.get("alias") or fallback_alias or SheetConstants.DEFAULT_ALIAS),
            spreadsheet_id=str(data.get("spreadsheet_id") or SheetConstants.SPREADSHEET_ID),
            title=data.get("title"),
            config_tab_name=str(data.get("config_tab_name") or SheetConstants.CONFIG_TAB_NAME),
            default_rows=int(data.get("default_rows") or SheetConstants.DEFAULT_ROWS_PER_SHEET),
            default_cols=int(data.get("default_cols") or SheetConstants.DEFAULT_COLS_PER_SHEET),
            default_headers=tuple(headers),
            max_daily_records=int(
                data.get("max_daily_records")
                if data.get("max_daily_records") is not None
                else SheetConstants.DEFAULT_MAX_DAILY_RECORDS
            ),
            account_file_path=data.get("account_file_path"),
            metadata=metadata,
        )


class SheetFileConfig(FileConfigManager):
    """다중 시트 파일 목록 및 활성 시트 설정 스키마"""

    section = "SheetFiles"
    section_order = 22
    auto_save = False
    schema = {
        "active_alias": {
            "default": SheetConstants.DEFAULT_ALIAS,
            "type": ConfigType.STRING,
            "encrypted": False,
        },
        "sheets_json": {
            "default": json.dumps(
                [
                    {
                        "alias": SheetConstants.DEFAULT_ALIAS,
                        "spreadsheet_id": SheetConstants.SPREADSHEET_ID,
                        "title": SheetConstants.SPREADSHEET_TITLE,
                        "config_tab_name": SheetConstants.CONFIG_TAB_NAME,
                        "default_rows": SheetConstants.DEFAULT_ROWS_PER_SHEET,
                        "default_cols": SheetConstants.DEFAULT_COLS_PER_SHEET,
                        "default_headers": SheetConstants.DEFAULT_HEADERS,
                        "max_daily_records": SheetConstants.DEFAULT_MAX_DAILY_RECORDS,
                        "account_file_path": None,
                    }
                ],
                ensure_ascii=False,
            ),
            "type": ConfigType.STRING,
            "encrypted": False,
        },
    }

    def get_entries(self) -> Dict[str, SheetFileEntry]:
        """저장된 시트 목록을 alias -> SheetFileEntry 딕셔너리로 반환합니다."""
        raw = self.get("sheets_json")
        if isinstance(raw, str) and raw.strip():
            parsed = json.loads(raw)
        elif isinstance(raw, list):
            parsed = raw
        else:
            parsed = []

        entries: Dict[str, SheetFileEntry] = {}
        if isinstance(parsed, list):
            for idx, item in enumerate(parsed):
                if isinstance(item, Mapping):
                    entry = SheetFileEntry.from_dict(item, fallback_alias=f"sheet_{idx + 1}")
                    entries[entry.alias] = entry
        elif isinstance(parsed, Mapping):
            for alias_key, item in parsed.items():
                if isinstance(item, Mapping):
                    entry = SheetFileEntry.from_dict(item, fallback_alias=str(alias_key))
                    entries[entry.alias] = entry

        if not entries:
            default_entry = SheetFileEntry(alias=SheetConstants.DEFAULT_ALIAS)
            entries[default_entry.alias] = default_entry
        return entries

    def save_entries(
        self,
        entries: Sequence[SheetFileEntry] | Mapping[str, SheetFileEntry],
        active_alias: Optional[str] = None,
    ) -> None:
        """시트 목록과 활성 시트 별칭을 설정에 반영합니다."""
        entry_list = list(entries.values()) if isinstance(entries, Mapping) else list(entries)
        self.set("sheets_json", json.dumps([e.to_dict() for e in entry_list], ensure_ascii=False))
        if active_alias is not None:
            self.set("active_alias", active_alias)
        if self.is_dirty:
            self.save()


class SheetManager:
    """여러 스프레드시트 파일 등록·선택·오픈을 담당하는 매니저"""

    def __init__(
        self,
        auth_manager: Optional[GoogleAuthManager] = None,
        entries: Optional[Sequence[SheetFileEntry] | Mapping[str, SheetFileEntry]] = None,
        active_alias: Optional[str] = None,
        config: Optional[SheetFileConfig] = None,
    ) -> None:
        self.auth_manager: GoogleAuthManager = auth_manager or GoogleAuthManager()
        self.config: SheetFileConfig = config or SheetFileConfig()
        self._sheets: Dict[str, SheetFileEntry] = {}

        if entries is not None:
            self.register_many(entries)
        else:
            self.register_many(self.config.get_entries())

        configured_active = active_alias or str(
            self.config.get("active_alias") or SheetConstants.DEFAULT_ALIAS
        )
        if configured_active in self._sheets:
            self._active_alias = configured_active
        else:
            self._active_alias = next(iter(self._sheets))

    @property
    def active_alias(self) -> str:
        return self._active_alias

    def set_active(self, alias: str) -> SheetFileEntry:
        """기본으로 사용할 활성 시트 별칭을 변경합니다."""
        entry = self.get_entry(alias)
        self._active_alias = entry.alias
        return entry

    def register(self, entry: SheetFileEntry, *, set_active: bool = False) -> SheetFileEntry:
        """시트 파일 설정을 추가하거나 갱신합니다."""
        self._sheets[entry.alias] = entry
        if set_active:
            self._active_alias = entry.alias
        return entry

    def register_many(
        self,
        entries: Sequence[SheetFileEntry] | Mapping[str, SheetFileEntry],
    ) -> None:
        items = entries.values() if isinstance(entries, Mapping) else entries
        for item in items:
            self._sheets[item.alias] = item

    def remove(self, alias: str) -> None:
        """등록된 시트 별칭을 제거합니다."""
        if alias not in self._sheets:
            raise KeyError(f"등록되지 않은 시트 별칭입니다: {alias}")
        if len(self._sheets) == 1:
            raise ValueError("최소 1개 이상의 시트 설정이 필요합니다.")
        del self._sheets[alias]
        if self._active_alias == alias:
            self._active_alias = next(iter(self._sheets))

    def get_entry(self, alias: Optional[str] = None) -> SheetFileEntry:
        """지정된 별칭(미지정 시 활성 시트)의 SheetFileEntry를 반환합니다."""
        target_alias = alias or self._active_alias
        if target_alias not in self._sheets:
            raise KeyError(f"등록되지 않은 시트 별칭입니다: {target_alias}")
        return self._sheets[target_alias]

    def list_aliases(self) -> List[str]:
        return list(self._sheets.keys())

    def sync_to_config(self) -> None:
        """현재 등록된 다중 시트 목록과 활성 시트를 SheetFileConfig에 저장합니다."""
        self.config.save_entries(self._sheets, active_alias=self._active_alias)

    def get_client_for(self, alias: Optional[str] = None) -> gspread.Client:
        """시트별 지정 계정 파일이 있으면 해당 계정으로, 없으면 공용 auth_manager로 클라이언트를 생성합니다."""
        entry = self.get_entry(alias)
        if entry.account_file_path:
            return self.auth_manager.get_client(
                auth_mode="file",
                file_path=entry.account_file_path,
            )
        return self.auth_manager.get_client()

    def open_spreadsheet(self, alias: Optional[str] = None) -> gspread.Spreadsheet:
        """대상 시트 파일(alias 또는 활성 시트)을 엽니다."""
        entry = self.get_entry(alias)
        if not entry.spreadsheet_id or entry.spreadsheet_id == SheetConstants.SPREADSHEET_ID:
            raise ValueError(f"시트 '{entry.alias}'의 spreadsheet_id가 설정되지 않았습니다.")

        client = self.get_client_for(entry.alias)
        return client.open_by_key(entry.spreadsheet_id)

    def open_worksheet(
        self,
        worksheet_name: str,
        alias: Optional[str] = None,
        *,
        create_if_missing: bool = False,
        rows: Optional[int] = None,
        cols: Optional[int] = None,
    ) -> gspread.Worksheet:
        """대상 시트 파일 내 특정 워크시트(탭)를 엽니다."""
        entry = self.get_entry(alias)
        spreadsheet = self.open_spreadsheet(entry.alias)
        try:
            return spreadsheet.worksheet(worksheet_name)
        except gspread.WorksheetNotFound:
            if not create_if_missing:
                raise
            return spreadsheet.add_worksheet(
                title=worksheet_name,
                rows=rows or entry.default_rows,
                cols=cols or entry.default_cols,
            )

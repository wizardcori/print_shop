from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Dict, Mapping, Optional, Sequence
import gspread

from .account_config import GoogleAuthManager


def normalize_spreadsheet_id(id_or_url: str) -> str:
    value = (id_or_url or "").strip()
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", value)
    return match.group(1) if match else value


@dataclass(frozen=True)
class SheetStructureSchema:
    """개별 시트 파일의 구조(탭 이름, 기본 헤더, 행/열 크기, 일일 제한) 정의"""

    config_tab_name: str = "config"
    headers: tuple[str, ...] = ("일시", "항목", "구분", "금액", "비고")
    max_daily_records: int = 5
    default_rows: int = 1000
    default_cols: int = 20
    extra_config: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SheetFileSpec:
    """개별 스프레드시트 파일 메타데이터 및 구조 명세"""

    alias: str
    spreadsheet_id: str = ""
    spreadsheet_url: Optional[str] = None
    spreadsheet_title: Optional[str] = None
    structure: SheetStructureSchema = field(default_factory=SheetStructureSchema)
    account_file_path: Optional[str] = None  # 시트별 별도 서비스 계정 사용 시 지정

    def __post_init__(self) -> None:
        if self.spreadsheet_id:
            object.__setattr__(
                self, "spreadsheet_id", normalize_spreadsheet_id(self.spreadsheet_id)
            )


class SheetRegistry:
    """여러 스프레드시트 파일을 등록·선택·오픈하는 레지스트리"""

    def __init__(
        self,
        auth_manager: Optional[GoogleAuthManager] = None,
        specs: Optional[Sequence[SheetFileSpec]] = None,
        default_alias: Optional[str] = None,
    ) -> None:
        self.auth_manager = auth_manager or GoogleAuthManager()
        self._specs: Dict[str, SheetFileSpec] = {}
        self._default_alias: Optional[str] = None

        if specs:
            for spec in specs:
                self.register(spec)
        if default_alias:
            self.set_default(default_alias)

    def register(self, spec: SheetFileSpec, *, set_default: bool = False) -> SheetFileSpec:
        self._specs[spec.alias] = spec
        if self._default_alias is None or set_default:
            self._default_alias = spec.alias
        return spec

    def set_default(self, alias: str) -> None:
        if alias not in self._specs:
            raise KeyError(f"등록되지 않은 시트 별칭입니다: {alias}")
        self._default_alias = alias

    def get_spec(self, alias: Optional[str] = None) -> SheetFileSpec:
        target = alias or self._default_alias
        if not target or target not in self._specs:
            raise KeyError(f"유효하지 않은 시트 별칭입니다: {target!r}")
        return self._specs[target]

    def open_spreadsheet(self, alias: Optional[str] = None) -> gspread.Spreadsheet:
        spec = self.get_spec(alias)
        client = (
            self.auth_manager.get_client(auth_mode="file", file_path=spec.account_file_path)
            if spec.account_file_path
            else self.auth_manager.get_client()
        )
        if spec.spreadsheet_id:
            return client.open_by_key(spec.spreadsheet_id)
        if spec.spreadsheet_url:
            return client.open_by_url(spec.spreadsheet_url)
        if spec.spreadsheet_title:
            return client.open(spec.spreadsheet_title)
        raise ValueError(f"시트 '{spec.alias}'에 ID, URL 또는 제목이 지정되지 않았습니다.")

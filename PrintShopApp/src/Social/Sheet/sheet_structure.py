from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Sequence
import gspread

from .sheet_registry import SheetFileSpec, SheetStructureSchema


@dataclass(frozen=True)
class ResolvedSheetStructure:
    """시트 config 탭과 기본 스키마가 병합된 최종 실행 구조"""

    target_month: str
    headers: List[str]
    max_daily_records: int
    default_rows: int
    default_cols: int
    raw_config: Dict[str, str]


class SheetStructureUpdater:
    """시트 파일별 config 탭 설정 및 워크시트 헤더 구조를 초기화·업데이트하는 클래스"""

    KEY_TARGET_MONTH = "target_month"
    KEY_HEADERS = "headers"
    KEY_MAX_DAILY_RECORDS = "max_daily_records"

    def read_config_tab(
        self,
        spreadsheet: gspread.Spreadsheet,
        config_tab_name: str,
    ) -> Dict[str, str]:
        raw_map: Dict[str, str] = {}
        try:
            ws = spreadsheet.worksheet(config_tab_name)
        except gspread.WorksheetNotFound:
            return raw_map

        for row in ws.get_all_values():
            if not row:
                continue
            key = str(row[0]).strip()
            val = str(row[1]).strip() if len(row) > 1 else ""
            if key.lower() in {"key", "설정키", "항목"} and val.lower() in {
                "value",
                "설정값",
                "값",
            }:
                continue
            if key:
                raw_map[key] = val
        return raw_map

    def resolve_structure(
        self,
        spreadsheet: gspread.Spreadsheet,
        spec: SheetFileSpec,
        *,
        target_month: Optional[str] = None,
        headers_override: Optional[Sequence[str]] = None,
        max_daily_override: Optional[int] = None,
    ) -> ResolvedSheetStructure:
        """시트별 기본 스키마(spec.structure)와 시트 내 config 탭 값을 병합해 최종 구조를 확정합니다."""
        base: SheetStructureSchema = spec.structure
        raw_map = self.read_config_tab(spreadsheet, base.config_tab_name)

        resolved_month = (
            target_month or raw_map.get(self.KEY_TARGET_MONTH) or datetime.now().strftime("%Y%m")
        ).strip()
        if len(resolved_month) != 6 or not resolved_month.isdigit():
            raise ValueError(f"월별 시트명은 YYYYMM 형식이어야 합니다: {resolved_month!r}")

        if headers_override is not None:
            resolved_headers = [str(h).strip() for h in headers_override if str(h).strip()]
        elif raw_map.get(self.KEY_HEADERS):
            resolved_headers = [
                c.strip() for c in raw_map[self.KEY_HEADERS].split(",") if c.strip()
            ]
        else:
            resolved_headers = list(base.headers)

        if max_daily_override is not None:
            resolved_limit = max_daily_override
        elif raw_map.get(self.KEY_MAX_DAILY_RECORDS, "").isdigit():
            resolved_limit = int(raw_map[self.KEY_MAX_DAILY_RECORDS])
        else:
            resolved_limit = base.max_daily_records

        return ResolvedSheetStructure(
            target_month=resolved_month,
            headers=resolved_headers,
            max_daily_records=resolved_limit,
            default_rows=base.default_rows,
            default_cols=base.default_cols,
            raw_config=raw_map,
        )

    def sync_config_tab(
        self,
        spreadsheet: gspread.Spreadsheet,
        spec: SheetFileSpec,
        *,
        target_month: Optional[str] = None,
        overwrite: bool = False,
    ) -> gspread.Worksheet:
        """시트 파일의 config 탭이 없으면 생성하고, 스키마 기본값을 반영(또는 덮어쓰기)합니다."""
        base = spec.structure
        desired: Dict[str, str] = {
            self.KEY_TARGET_MONTH: target_month or datetime.now().strftime("%Y%m"),
            self.KEY_HEADERS: ",".join(base.headers),
            self.KEY_MAX_DAILY_RECORDS: str(base.max_daily_records),
            **{str(k): str(v) for k, v in base.extra_config.items()},
        }

        try:
            ws = spreadsheet.worksheet(base.config_tab_name)
        except gspread.WorksheetNotFound:
            ws = spreadsheet.add_worksheet(title=base.config_tab_name, rows=100, cols=10)
            rows = [["key", "value"], *[[k, v] for k, v in desired.items()]]
            ws.update(range_name="A1", values=rows, value_input_option="USER_ENTERED")
            return ws

        existing_rows = ws.get_all_values()
        if not existing_rows:
            rows = [["key", "value"], *[[k, v] for k, v in desired.items()]]
            ws.update(range_name="A1", values=rows, value_input_option="USER_ENTERED")
            return ws

        key_to_row_idx: Dict[str, int] = {}
        for idx, row in enumerate(existing_rows, start=1):
            if row and str(row[0]).strip():
                key_to_row_idx[str(row[0]).strip()] = idx

        rows_to_append: List[List[str]] = []
        for k, v in desired.items():
            if k in key_to_row_idx:
                if overwrite:
                    ws.update_cell(key_to_row_idx[k], 2, v)
            else:
                rows_to_append.append([k, v])

        if rows_to_append:
            ws.append_rows(rows_to_append, value_input_option="USER_ENTERED")
        return ws

    def ensure_worksheet_structure(
        self,
        spreadsheet: gspread.Spreadsheet,
        structure: ResolvedSheetStructure,
        *,
        create_if_missing: bool = True,
        update_headers: bool = False,
    ) -> Optional[gspread.Worksheet]:
        """
        월별 워크시트를 확보하고 헤더(1행) 구조를 점검·업데이트합니다.
        - update_headers=True: 기존 1행 헤더가 스키마와 다르면 1행을 새 헤더로 갱신합니다.
        """
        try:
            ws = spreadsheet.worksheet(structure.target_month)
        except gspread.WorksheetNotFound:
            if not create_if_missing:
                return None
            ws = spreadsheet.add_worksheet(
                title=structure.target_month,
                rows=structure.default_rows,
                cols=max(structure.default_cols, len(structure.headers)),
            )
            if structure.headers:
                ws.update(
                    range_name="A1",
                    values=[structure.headers],
                    value_input_option="USER_ENTERED",
                )
            return ws

        existing_values = ws.get_all_values()
        if not existing_values:
            if structure.headers and (create_if_missing or update_headers):
                ws.update(
                    range_name="A1",
                    values=[structure.headers],
                    value_input_option="USER_ENTERED",
                )
            return ws

        current_headers = [str(c).strip() for c in existing_values[0]]
        if update_headers and structure.headers and current_headers != structure.headers:
            if ws.col_count < len(structure.headers):
                ws.resize(cols=len(structure.headers))
            end_col = gspread.utils.rowcol_to_a1(1, len(structure.headers)).rstrip("1")
            ws.update(
                range_name=f"A1:{end_col}1",
                values=[structure.headers],
                value_input_option="USER_ENTERED",
            )
        return ws

    def apply_structure_update(
        self,
        spreadsheet: gspread.Spreadsheet,
        spec: SheetFileSpec,
        *,
        target_month: Optional[str] = None,
        overwrite_config: bool = True,
        update_worksheet_headers: bool = True,
    ) -> ResolvedSheetStructure:
        """시트 파일의 config 탭과 대상 월별 워크시트 헤더 구조를 한 번에 업데이트합니다."""
        self.sync_config_tab(
            spreadsheet,
            spec,
            target_month=target_month,
            overwrite=overwrite_config,
        )
        resolved = self.resolve_structure(spreadsheet, spec, target_month=target_month)
        self.ensure_worksheet_structure(
            spreadsheet,
            resolved,
            create_if_missing=True,
            update_headers=update_worksheet_headers,
        )
        return resolved

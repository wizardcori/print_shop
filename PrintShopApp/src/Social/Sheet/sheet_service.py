from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Optional, Sequence
import gspread

from .sheet_registry import SheetRegistry
from .sheet_structure import ResolvedSheetStructure, SheetStructureUpdater


class SheetService:
    """월별(YYYYMM) 시트의 데이터 레코드 조회·추가·수정·삭제 전담 서비스"""

    def __init__(
        self,
        registry: SheetRegistry,
        structure_updater: Optional[SheetStructureUpdater] = None,
    ) -> None:
        self.registry = registry
        self.structure_updater = structure_updater or SheetStructureUpdater()

    def _get_worksheet_and_structure(
        self,
        *,
        alias: Optional[str] = None,
        target_month: Optional[str] = None,
        create_if_missing: bool = True,
    ) -> tuple[ResolvedSheetStructure, Optional[gspread.Worksheet]]:
        spec = self.registry.get_spec(alias)
        spreadsheet = self.registry.open_spreadsheet(spec.alias)
        structure = self.structure_updater.resolve_structure(
            spreadsheet,
            spec,
            target_month=target_month,
        )
        ws = self.structure_updater.ensure_worksheet_structure(
            spreadsheet,
            structure,
            create_if_missing=create_if_missing,
            update_headers=False,
        )
        return structure, ws

    def list_records(
        self,
        *,
        alias: Optional[str] = None,
        target_month: Optional[str] = None,
        date_filter: Optional[str] = None,
        as_dict: bool = False,
    ) -> list[Any]:
        _, ws = self._get_worksheet_and_structure(
            alias=alias,
            target_month=target_month,
            create_if_missing=False,
        )
        if ws is None:
            return []

        all_rows = ws.get_all_values()
        if not all_rows:
            return []

        header_row = all_rows[0]
        data_rows = all_rows[1:]

        if date_filter:
            prefix = date_filter.strip()[:10]
            data_rows = [r for r in data_rows if r and str(r[0]).strip()[:10] == prefix]

        if not as_dict:
            return data_rows

        return [
            {
                (str(col).strip() or f"col_{idx + 1}"): (row[idx] if idx < len(row) else "")
                for idx, col in enumerate(header_row)
            }
            for row in data_rows
        ]

    def append_daily_records(
        self,
        records: Sequence[Sequence[Any]],
        *,
        alias: Optional[str] = None,
        target_month: Optional[str] = None,
        enforce_daily_limit: bool = True,
    ) -> dict[str, Any]:
        structure, ws = self._get_worksheet_and_structure(
            alias=alias,
            target_month=target_month,
            create_if_missing=True,
        )
        assert ws is not None

        candidate_rows = [list(r) for r in records]
        if not candidate_rows:
            return {"worksheet": structure.target_month, "appended_count": 0, "skipped_count": 0}

        rows_to_append = candidate_rows
        skipped_count = 0

        if enforce_daily_limit and structure.max_daily_records > 0:
            existing_all = ws.get_all_values()
            day_counts: dict[str, int] = {}
            for row in existing_all[1:]:
                if row and str(row[0]).strip():
                    day_key = str(row[0]).strip()[:10]
                    day_counts[day_key] = day_counts.get(day_key, 0) + 1

            filtered: list[list[Any]] = []
            for row in candidate_rows:
                day_key = (
                    str(row[0]).strip()[:10]
                    if row and str(row[0]).strip()
                    else datetime.now().strftime("%Y-%m-%d")
                )
                if day_counts.get(day_key, 0) < structure.max_daily_records:
                    filtered.append(row)
                    day_counts[day_key] = day_counts.get(day_key, 0) + 1
                else:
                    skipped_count += 1
            rows_to_append = filtered
        elif enforce_daily_limit and structure.max_daily_records == 0:
            skipped_count = len(candidate_rows)
            rows_to_append = []

        if rows_to_append:
            ws.append_rows(rows_to_append, value_input_option="USER_ENTERED")

        return {
            "worksheet": structure.target_month,
            "appended_count": len(rows_to_append),
            "skipped_count": skipped_count,
        }

    def update_row_by_index(
        self,
        data_row_index: int,
        updated_values: Sequence[Any],
        *,
        alias: Optional[str] = None,
        target_month: Optional[str] = None,
    ) -> int:
        if data_row_index < 0:
            raise IndexError("data_row_index는 0 이상이어야 합니다.")

        _, ws = self._get_worksheet_and_structure(
            alias=alias,
            target_month=target_month,
            create_if_missing=False,
        )
        if ws is None:
            raise ValueError("대상 월별 워크시트가 존재하지 않습니다.")

        sheet_row_number = data_row_index + 2
        row_list = list(updated_values)
        end_col = gspread.utils.rowcol_to_a1(1, len(row_list)).rstrip("1")
        ws.update(
            range_name=f"A{sheet_row_number}:{end_col}{sheet_row_number}",
            values=[row_list],
            value_input_option="USER_ENTERED",
        )
        return sheet_row_number

    def update_matching_rows(
        self,
        predicate: Callable[[list[str]], bool],
        updater: Callable[[list[str]], Sequence[Any]],
        *,
        alias: Optional[str] = None,
        target_month: Optional[str] = None,
    ) -> int:
        _, ws = self._get_worksheet_and_structure(
            alias=alias,
            target_month=target_month,
            create_if_missing=False,
        )
        if ws is None:
            return 0

        all_rows = ws.get_all_values()
        if len(all_rows) <= 1:
            return 0

        updated_count = 0
        for idx, row in enumerate(all_rows[1:], start=2):
            if predicate(row):
                new_row = list(updater(list(row)))
                end_col = gspread.utils.rowcol_to_a1(1, len(new_row)).rstrip("1")
                ws.update(
                    range_name=f"A{idx}:{end_col}{idx}",
                    values=[new_row],
                    value_input_option="USER_ENTERED",
                )
                updated_count += 1
        return updated_count

    def delete_row_by_index(
        self,
        data_row_index: int,
        *,
        alias: Optional[str] = None,
        target_month: Optional[str] = None,
    ) -> int:
        if data_row_index < 0:
            raise IndexError("data_row_index는 0 이상이어야 합니다.")

        _, ws = self._get_worksheet_and_structure(
            alias=alias,
            target_month=target_month,
            create_if_missing=False,
        )
        if ws is None:
            raise ValueError("대상 월별 워크시트가 존재하지 않습니다.")

        sheet_row_number = data_row_index + 2
        ws.delete_rows(sheet_row_number)
        return sheet_row_number

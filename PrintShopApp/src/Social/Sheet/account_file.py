from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Mapping, Optional, Tuple

from PySide6.QtWidgets import QFileDialog, QWidget

if TYPE_CHECKING:
    from account_config import ServiceAccountConfig

FILE_PICKER_KEYS = {"service_account_file"}


class ServiceAccountFile:
    """서비스 계정 JSON 파일의 읽기, 파싱, 탐색기 선택을 담당하는 클래스"""

    def __init__(self, default_path: str = "service_account.json") -> None:
        self.default_path = default_path

    def read_json(self, file_path: Optional[str] = None) -> Dict[str, Any]:
        """JSON 파일을 읽어 딕셔너리로 반환합니다."""
        target = Path(file_path or self.default_path)
        raw_data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(raw_data, Mapping):
            raise ValueError("서비스 계정 JSON 형식이 올바르지 않습니다.")
        return dict(raw_data)

    def load_config(
        self,
        file_path: Optional[str] = None,
        gmail_user_name: str = "",
    ) -> "ServiceAccountConfig":
        """파일에서 데이터를 읽어 ServiceAccountConfig 인스턴스를 생성합니다."""
        from account_config import ServiceAccountConfig

        target_path = file_path or self.default_path
        return ServiceAccountConfig.from_file(
            file_path=target_path,
            gmail_user_name=gmail_user_name,
        )

    def extract_account_values(
        self,
        file_path: Optional[str] = None,
        field_map: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, str]:
        """설정 키 -> JSON 필드 맵 기준으로 계정 항목 값을 추출합니다."""
        from account_config import ACCOUNT_VALUE_FIELD_MAP

        mapping = field_map or ACCOUNT_VALUE_FIELD_MAP
        raw_data = self.read_json(file_path)
        extracted: Dict[str, str] = {}

        for config_key, json_field in mapping.items():
            val = raw_data.get(json_field, "")
            if val is None:
                val = ""
            if config_key == "private_key" and isinstance(val, str):
                val = val.replace("\\n", "\n")
            extracted[config_key] = str(val)

        return extracted

    def browse_file(
        self,
        parent: Optional[QWidget] = None,
        start_path: str = "",
    ) -> Tuple[Optional[str], str]:
        """파일 탐색기를 열어 선택된 파일 경로를 반환합니다."""
        selected_path, selected_filter = QFileDialog.getOpenFileName(
            parent,
            "Select Service Account JSON",
            start_path or self.default_path,
            "JSON Files (*.json);;All Files (*)",
        )
        return (selected_path or None), selected_filter

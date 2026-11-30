from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from Common.config import ConfigType
from Common.geometry_manager import AutoGeometryWidget
from Common.settings_registry import register_settings_tab
from Social.Sheet.account_config import (
    AUTH_MODE_CHOICES,
    MULTILINE_INPUT_KEYS,
    SECRET_INPUT_KEYS,
    GoogleAuthManager,
    SheetAccountConfig,
)
from Social.Sheet.account_file import FILE_PICKER_KEYS, ServiceAccountFile
from Social.Sheet.sheet_service import SheetService
from Social.Sheet.sheet_registry import SheetRegistry
from Social.Sheet.sheet_structure import SheetStructureUpdater
from Social.Sheet.sheet_file_print_usage import PRINT_USAGE_ALIAS
from Social.Sheet.sheet_file_print_shop_config import PRINT_SHOP_CONFIG_ALIAS


class SheetAccountTab(AutoGeometryWidget):
    """GeneralTab 구조를 참조한 PySide6 계정 설정 편집 탭"""

    def __init__(
        self,
        parent=None,
        file_handler: ServiceAccountFile | None = None,
        sheet_registry: SheetRegistry | None = None,
        sheet_service: SheetService | None = None,
    ):
        super().__init__(parent)
        self.config = SheetAccountConfig()
        self.file_handler = file_handler or ServiceAccountFile(
            str(self.config.get("service_account_file") or "service_account.json")
        )
        self.sheet_registry = sheet_registry
        self.sheet_service = sheet_service
        self.widgets: Dict[str, QWidget] = {}
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        scroll_content = QWidget()
        layout = QVBoxLayout(scroll_content)

        layout.addWidget(QLabel("<h3>Account Settings</h3>"))

        for key, meta in self.config.schema.items():
            default_val = meta.get("default")
            config_type = meta.get("type")
            current_val = self.config.get(key)
            raw_val = current_val if current_val is not None else default_val

            row_layout = QHBoxLayout()
            label = QLabel(key.replace("_", " ").title())
            row_layout.addWidget(label)

            if config_type == ConfigType.BOOLEAN:
                widget = QCheckBox()
                widget.setChecked(bool(raw_val))
                widget.toggled.connect(lambda checked, k=key: self.config.set(k, checked))
                row_layout.addWidget(widget)

            elif config_type == ConfigType.INTEGER:
                widget = QSpinBox()
                widget.setRange(-999999, 999999)
                widget.setValue(int(raw_val or 0))
                widget.valueChanged.connect(lambda val, k=key: self.config.set(k, val))
                row_layout.addWidget(widget)

            elif key == "auth_mode":
                widget = QComboBox()
                widget.addItems(AUTH_MODE_CHOICES)
                mode_str = str(raw_val) if str(raw_val) in AUTH_MODE_CHOICES else "file"
                widget.setCurrentText(mode_str)
                widget.currentTextChanged.connect(lambda text, k=key: self.config.set(k, text))
                row_layout.addWidget(widget)

            elif key in MULTILINE_INPUT_KEYS:
                widget = QTextEdit()
                widget.setMaximumHeight(90)
                widget.setPlainText(str(raw_val or ""))
                widget.textChanged.connect(
                    lambda k=key, w=widget: self.config.set(k, w.toPlainText())
                )
                row_layout.addWidget(widget)

            else:
                widget = QLineEdit()
                if key in SECRET_INPUT_KEYS:
                    widget.setEchoMode(QLineEdit.Password)
                widget.setText(str(raw_val or ""))
                widget.textChanged.connect(lambda text, k=key: self.config.set(k, text))
                row_layout.addWidget(widget)

                if key in FILE_PICKER_KEYS:
                    browse_btn = QPushButton("Browse...")
                    browse_btn.clicked.connect(
                        lambda *_, line_edit=widget, k=key: self._on_browse_file(line_edit, k)
                    )
                    row_layout.addWidget(browse_btn)

            self.widgets[key] = widget
            layout.addLayout(row_layout)

        # 시트별 테스트 버튼 2개 (샘플 데이터 추가)
        test_row = QHBoxLayout()
        test_row.addWidget(QLabel("Sheet Sample Test"))
        self.test_sheet1_btn = QPushButton("Test Sheet 1 (print_usage)")
        self.test_sheet1_btn.clicked.connect(
            lambda: self._on_test_sheet_sample(PRINT_USAGE_ALIAS, "Sheet 1 (Household)")
        )
        test_row.addWidget(self.test_sheet1_btn)

        self.test_sheet2_btn = QPushButton("Test Sheet 2 (Work Log)")
        self.test_sheet2_btn.clicked.connect(
            lambda: self._on_test_sheet_sample(PRINT_SHOP_CONFIG_ALIAS, "Sheet 2 (Work Log)")
        )
        test_row.addWidget(self.test_sheet2_btn)
        layout.addLayout(test_row)

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self.save_to_config)
        action_row.addWidget(self.save_btn)
        layout.addLayout(action_row)

        layout.addStretch()
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area)

    def _collect_widget_values(self) -> Dict[str, Any]:
        values: Dict[str, Any] = {}
        for key, widget in self.widgets.items():
            if isinstance(widget, QCheckBox):
                values[key] = widget.isChecked()
            elif isinstance(widget, QSpinBox):
                values[key] = widget.value()
            elif isinstance(widget, QComboBox):
                values[key] = widget.currentText()
            elif isinstance(widget, QTextEdit):
                values[key] = widget.toPlainText()
            elif isinstance(widget, QLineEdit):
                values[key] = widget.text()
        return values

    def _get_or_create_monthly_service(self) -> SheetService:
        """현재 UI 입력값을 반영한 계정 인증으로 SheetService를 구성합니다."""
        current_values = self._collect_widget_values()
        for key, value in current_values.items():
            self.config.set(key, value)

        base_auth = GoogleAuthManager.from_store(self.config)
        auth_manager = GoogleAuthManager(
            service_account_config=base_auth.resolve_config(
                auth_mode=current_values.get("auth_mode"),
                file_path=current_values.get("service_account_file"),
                account_type=current_values.get("account_type"),
                project_id=current_values.get("project_id"),
                private_key_id=current_values.get("private_key_id"),
                private_key=current_values.get("private_key"),
                client_email=current_values.get("client_email"),
                client_id=current_values.get("client_id"),
                auth_uri=current_values.get("auth_uri"),
                token_uri=current_values.get("token_uri"),
                auth_provider_x509_cert_url=current_values.get("auth_provider_x509_cert_url"),
                client_x509_cert_url=current_values.get("client_x509_cert_url"),
                universe_domain=current_values.get("universe_domain"),
                gmail_user_name=current_values.get("gmail_user_name"),
            ),
            scopes=base_auth.scopes,
        )

        if self.sheet_registry is not None:
            self.sheet_registry.auth_manager = auth_manager
            registry = self.sheet_registry
        else:
            from Social.Sheet.sheet_init import build_all_sheets_registry

            registry = build_all_sheets_registry(auth_manager=auth_manager)

        if self.sheet_service is not None:
            self.sheet_service.registry = registry
            return self.sheet_service

        return SheetService(
            registry=registry,
            structure_updater=SheetStructureUpdater(),
        )

    def _build_sample_records(self, sheet_alias: str) -> List[List[Any]]:
        """시트 별칭에 맞는 샘플 데이터를 생성합니다."""
        now_date = datetime.now().strftime("%Y-%m-%d")
        now_time = datetime.now().strftime("%H:%M:%S")

        if sheet_alias == "household":
            return [
                [f"{now_date} {now_time}", "샘플 점심식사", "식비", 11000, "테스트 샘플"],
                [f"{now_date} {now_time}", "샘플 대중교통", "교통비", 1500, "테스트 샘플"],
            ]

        if sheet_alias == "work_log":
            return [
                [now_date, "샘플 프로젝트", "시트 연동 테스트", "1h", "진행중", "테스터"],
            ]

        return [
            [
                f"{now_date} {now_time}",
                f"{sheet_alias} 샘플 항목",
                "테스트",
                1000,
                "자동 생성 샘플",
            ],
        ]

    def append_sample_data_to_sheet(
        self,
        sheet_alias: str,
        *,
        sample_rows: Optional[List[List[Any]]] = None,
        target_month: Optional[str] = None,
        enforce_daily_limit: bool = True,
    ) -> Dict[str, Any]:
        """지정한 시트 별칭에 샘플 데이터를 추가하고 결과 요약을 반환합니다."""
        service = self._get_or_create_monthly_service()
        rows = sample_rows if sample_rows is not None else self._build_sample_records(sheet_alias)
        return service.append_daily_records(
            rows,
            alias=sheet_alias,
            target_month=target_month,
            enforce_daily_limit=enforce_daily_limit,
        )

    def _on_test_sheet_sample(self, sheet_alias: str, sheet_label: str) -> None:
        try:
            result = self.append_sample_data_to_sheet(sheet_alias)
            QMessageBox.information(
                self,
                "Sheet Sample Test",
                (
                    f"[{sheet_label}] 샘플 데이터 처리 완료\n"
                    f"- 대상 시트(alias): {sheet_alias}\n"
                    f"- 월별 탭: {result.get('worksheet')}\n"
                    f"- 추가 건수: {result.get('appended_count')}\n"
                    f"- 제한 스킵 건수: {result.get('skipped_count')}"
                ),
            )
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Sheet Sample Test Error",
                f"[{sheet_label}] 샘플 데이터 추가 중 오류가 발생했습니다:\n{exc}",
            )

    def _set_widget_value(self, widget: QWidget, value: Any) -> None:
        """시그널 중복 발생을 피하면서 위젯 값을 갱신합니다."""
        widget.blockSignals(True)
        try:
            if isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(value or 0))
            elif isinstance(widget, QComboBox):
                text = str(value)
                if widget.findText(text) >= 0:
                    widget.setCurrentText(text)
            elif isinstance(widget, QTextEdit):
                widget.setPlainText(str(value or ""))
            elif isinstance(widget, QLineEdit):
                widget.setText(str(value or ""))
        finally:
            widget.blockSignals(False)

    def populate_from_service_account_file(self, file_path: str) -> None:
        """ServiceAccountFile로 추출한 계정 값을 UI 위젯과 설정에 반영합니다."""
        extracted = self.file_handler.extract_account_values(file_path)
        for config_key, str_val in extracted.items():
            if config_key not in self.widgets:
                continue
            self._set_widget_value(self.widgets[config_key], str_val)
            self.config.set(config_key, str_val)

    def _on_browse_file(self, line_edit: QLineEdit, key: str):
        selected_path, _ = self.file_handler.browse_file(
            parent=self,
            start_path=line_edit.text() or "",
        )
        if not selected_path:
            return

        self._set_widget_value(line_edit, selected_path)
        self.config.set(key, selected_path)

        try:
            self.populate_from_service_account_file(selected_path)
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Service Account Load Warning",
                f"파일 경로는 선택되었으나 계정 항목을 자동으로 채우는 중 오류가 발생했습니다:\n{exc}",
            )

    def save_to_config(self):
        for key, value in self._collect_widget_values().items():
            self.config.set(key, value)

        if self.config.is_dirty:
            self.config.save()

    def closeEvent(self, event: QCloseEvent):
        try:
            self.save_to_config()
        finally:
            super().closeEvent(event)


sheet_account_config = SheetAccountConfig()
register_settings_tab("SheetAccount", "SheetAccount", SheetAccountTab, order=22)

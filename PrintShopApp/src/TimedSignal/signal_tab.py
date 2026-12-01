### 2. `signal_tab_2.py` 전체 코드
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from Common.geometry_manager import AutoGeometryWidget
from Common.log import logd, loge, set_file_tag
from Common.settings_registry import register_settings_tab
from TimedSignal.signal_config import (
    QtSignalGenerator,
    SignalConfig,
    SignalMode,
    signal_config,
    signal_generator,
)

set_file_tag("SIG_GEN")


MODE_LABELS: dict[SignalMode, str] = {
    SignalMode.PERIODIC: "Periodic (주기 반복)",
    SignalMode.ON_START: "On Start (시작 시 1회)",
    SignalMode.ON_EXIT: "On Exit (종료 시 1회)",
}


class SignalTab(AutoGeometryWidget):
    """SheetAccountTab 구조를 참조한 PySide6 시그널 관리 탭"""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        generator: Optional[QtSignalGenerator] = None,
    ) -> None:
        super().__init__(parent)
        self.config: SignalConfig = signal_config
        self.generator: QtSignalGenerator = generator if generator is not None else signal_generator
        self.generator.signal_emitted.connect(self._on_signal_emitted)

        self.init_ui()
        self._load_from_config()

    def init_ui(self) -> None:
        main_layout = QVBoxLayout(self)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        scroll_content = QWidget()
        layout = QVBoxLayout(scroll_content)

        layout.addWidget(QLabel("<h3>Signal Settings</h3>"))

        # 기본 설정 영역 (auto_start, default_interval)
        option_row = QHBoxLayout()
        self.auto_start_chk = QCheckBox("Auto Start on Load")
        self.auto_start_chk.setChecked(bool(self.config.get("auto_start")))
        self.auto_start_chk.toggled.connect(lambda checked: self.config.set("auto_start", checked))
        option_row.addWidget(self.auto_start_chk)

        option_row.addWidget(QLabel("Default Interval (sec):"))
        self.default_interval_spin = QDoubleSpinBox()
        self.default_interval_spin.setRange(0.05, 3600.0)
        self.default_interval_spin.setDecimals(2)
        self.default_interval_spin.setSingleStep(0.5)
        self.default_interval_spin.setValue(self.config.get_default_interval())
        self.default_interval_spin.valueChanged.connect(
            lambda val: self.config.set_default_interval(val)
        )
        option_row.addWidget(self.default_interval_spin)
        option_row.addStretch()
        layout.addLayout(option_row)

        # 시그널 추가 / 편집 입력 폼
        form_row = QHBoxLayout()
        form_row.addWidget(QLabel("Signal Name:"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("예: app_started, tick_1s, app_closing")
        form_row.addWidget(self.name_input)

        form_row.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        for mode in SignalMode:
            self.mode_combo.addItem(MODE_LABELS[mode], mode)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        form_row.addWidget(self.mode_combo)

        form_row.addWidget(QLabel("Interval (sec):"))
        self.interval_spin = QDoubleSpinBox()
        self.interval_spin.setRange(0.05, 3600.0)
        self.interval_spin.setDecimals(2)
        self.interval_spin.setSingleStep(0.5)
        self.interval_spin.setValue(self.config.get_default_interval())
        form_row.addWidget(self.interval_spin)

        self.enabled_chk = QCheckBox("Enabled")
        self.enabled_chk.setChecked(True)
        form_row.addWidget(self.enabled_chk)

        self.add_btn = QPushButton("Add")
        self.add_btn.clicked.connect(self._on_add_clicked)
        form_row.addWidget(self.add_btn)

        self.edit_btn = QPushButton("Edit")
        self.edit_btn.clicked.connect(self._on_edit_clicked)
        form_row.addWidget(self.edit_btn)
        layout.addLayout(form_row)

        # 등록된 시그널 리스트 표시
        layout.addWidget(QLabel("Registered Signals"))
        self.signal_list = QListWidget()
        self.signal_list.currentItemChanged.connect(self._on_selection_changed)
        layout.addWidget(self.signal_list)

        # 리스트 항목 제어 및 시작/중지 버튼
        ctrl_row = QHBoxLayout()
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.clicked.connect(self._on_delete_clicked)
        ctrl_row.addWidget(self.delete_btn)

        self.start_btn = QPushButton("Start All")
        self.start_btn.clicked.connect(self._on_start_clicked)
        ctrl_row.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop All")
        self.stop_btn.clicked.connect(self._on_stop_clicked)
        ctrl_row.addWidget(self.stop_btn)

        self.clear_log_btn = QPushButton("Clear Log")
        self.clear_log_btn.clicked.connect(lambda: self.log_view.clear())
        ctrl_row.addWidget(self.clear_log_btn)
        ctrl_row.addStretch()
        layout.addLayout(ctrl_row)

        # 실시간 발생 로그
        layout.addWidget(QLabel("Emitted Signal Log"))
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(160)
        layout.addWidget(self.log_view)

        # 저장 버튼 (SheetAccountTab 패턴 동일)
        action_row = QHBoxLayout()
        action_row.addStretch()
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self.save_to_config)
        action_row.addWidget(self.save_btn)
        layout.addLayout(action_row)

        layout.addStretch()
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area)

        self._update_interval_spin_state()

    def _current_mode(self) -> SignalMode:
        data = self.mode_combo.currentData()
        if isinstance(data, SignalMode):
            return data
        return SignalMode(str(data))

    def _set_mode_combo(self, mode: SignalMode) -> None:
        for idx in range(self.mode_combo.count()):
            if self.mode_combo.itemData(idx) == mode:
                self.mode_combo.setCurrentIndex(idx)
                break
        self._update_interval_spin_state()

    def _update_interval_spin_state(self) -> None:
        is_periodic = self._current_mode() == SignalMode.PERIODIC
        self.interval_spin.setEnabled(is_periodic)

    def _on_mode_changed(self, _index: int) -> None:
        self._update_interval_spin_state()

    def _load_from_config(self) -> None:
        self.config.load()
        self.auto_start_chk.setChecked(bool(self.config.get("auto_start")))
        self.default_interval_spin.setValue(self.config.get_default_interval())

        items = self.config.get_schedules()
        self.generator.load_from_items(items)
        if bool(self.config.get("auto_start")):
            self.generator.start()
        self.refresh_signal_list()

    def refresh_signal_list(self, select_name: Optional[str] = None) -> None:
        self.signal_list.clear()
        for rule in self.generator.list_rules():
            name = str(rule["name"])
            mode = SignalMode(str(rule.get("mode", SignalMode.PERIODIC.value)))
            interval = float(rule["interval"])
            enabled_txt = "ON" if rule["enabled"] else "OFF"

            if mode == SignalMode.PERIODIC:
                timing_txt = f"{interval:.2f}s"
                status_txt = "Running" if rule["active"] else "Stopped"
            elif mode == SignalMode.ON_START:
                timing_txt = "on_start (1회)"
                status_txt = "Ready" if rule["enabled"] else "Disabled"
            else:
                timing_txt = "on_exit (1회)"
                status_txt = "Armed" if rule["enabled"] else "Disabled"

            item = QListWidgetItem(f"{name}  |  {timing_txt}  |  {enabled_txt} ({status_txt})")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.signal_list.addItem(item)

            if select_name and name == select_name:
                self.signal_list.setCurrentItem(item)

    def _selected_signal_name(self) -> Optional[str]:
        item = self.signal_list.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _on_selection_changed(
        self,
        current: Optional[QListWidgetItem],
        previous: Optional[QListWidgetItem],
    ) -> None:
        _ = previous
        if current is None:
            return
        selected = current.data(Qt.ItemDataRole.UserRole)
        for rule in self.generator.list_rules():
            if rule["name"] == selected:
                mode = SignalMode(str(rule.get("mode", SignalMode.PERIODIC.value)))
                self.name_input.setText(str(rule["name"]))
                self._set_mode_combo(mode)
                self.interval_spin.setValue(float(rule["interval"]))
                self.enabled_chk.setChecked(bool(rule["enabled"]))
                break

    def _sync_schedules_to_config(self) -> None:
        self.config.set_schedules(self.generator.export_items())

    def _on_add_clicked(self) -> None:
        name = self.name_input.text().strip()
        mode = self._current_mode()
        interval = self.interval_spin.value()
        enabled = self.enabled_chk.isChecked()
        if not name:
            QMessageBox.warning(self, "Input Error", "시그널 이름을 입력하세요.")
            return

        try:
            self.generator.add(name, interval=interval, enabled=enabled, mode=mode)
            self._sync_schedules_to_config()
            self.refresh_signal_list(select_name=name)
            self.name_input.clear()
            self.interval_spin.setValue(self.config.get_default_interval())
        except Exception as exc:
            QMessageBox.warning(self, "Add Error", str(exc))

    def _on_edit_clicked(self) -> None:
        selected = self._selected_signal_name()
        input_name = self.name_input.text().strip()
        target_name = selected or input_name
        if not target_name:
            QMessageBox.warning(self, "Selection Error", "편집할 시그널을 선택하세요.")
            return

        new_name = input_name if input_name else target_name
        try:
            self.generator.edit(
                target_name,
                new_name=new_name,
                interval=self.interval_spin.value(),
                enabled=self.enabled_chk.isChecked(),
                mode=self._current_mode(),
            )
            self._sync_schedules_to_config()
            self.refresh_signal_list(select_name=new_name)
        except Exception as exc:
            QMessageBox.warning(self, "Edit Error", str(exc))

    def _on_delete_clicked(self) -> None:
        target = self._selected_signal_name() or self.name_input.text().strip()
        if not target:
            QMessageBox.warning(self, "Selection Error", "삭제할 시그널을 선택하세요.")
            return

        if self.generator.remove(target):
            self._sync_schedules_to_config()
            self.refresh_signal_list()
            self.name_input.clear()

    def _on_start_clicked(self) -> None:
        self.generator.start()
        self.refresh_signal_list(select_name=self._selected_signal_name())

    def _on_stop_clicked(self) -> None:
        self.generator.stop()
        self.refresh_signal_list(select_name=self._selected_signal_name())

    def _on_signal_emitted(self, name: str) -> None:
        ts = QDateTime.currentDateTime().toString("hh:mm:ss.zzz")
        line = f"[{ts}] EMIT: {name}"
        self.log_view.append(line)
        logd(f"SignalTab received emitted signal: {name}")

    def save_to_config(self) -> None:
        self.config.set("auto_start", self.auto_start_chk.isChecked())
        self.config.set_default_interval(self.default_interval_spin.value())
        self._sync_schedules_to_config()

        if not self.config.save():
            loge("SignalTab save_to_config: SignalConfig.save() returned False.")

    def closeEvent(self, event: QCloseEvent) -> None:
        try:
            self.save_to_config()
        finally:
            super().closeEvent(event)


register_settings_tab("Signal", "Signal", SignalTab, order=23)

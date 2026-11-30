"""General App Settings and Configuration."""

import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(current_dir)
if src_dir not in sys.path:
    sys.path.append(src_dir)

grandparent_dir = Path(__file__).resolve().parents[2]
grandparent_path_str = str(grandparent_dir)
if grandparent_path_str not in sys.path:
    sys.path.append(grandparent_path_str)

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from Common import globals as app_globals
from Common.config import ConfigType, FileConfigManager
from Common.geometry_manager import AutoGeometryWidget
from Common.prio_worker_queue import CancelToken, TaskListenerBase, TaskManager, TaskPriority
from Common.settings_registry import register_settings_tab
from Social.gmail_sender import GmailSender, validate_gmail_app_password

try:
    from Common.log import logd, loge
except Exception:
    import logging

    _fallback_logger = logging.getLogger("GENERAL_SETTINGS")
    if not _fallback_logger.handlers:
        _handler = logging.StreamHandler()
        _handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(levelname)s] [GENERAL_SETTINGS] %(message)s", "%H:%M:%S"
            )
        )
        _fallback_logger.addHandler(_handler)
        _fallback_logger.setLevel(logging.DEBUG)

    def logd(msg: str, *args: Any, **kwargs: Any) -> None:  # type: ignore[misc]
        _fallback_logger.debug(msg, *args, **kwargs)

    def loge(msg: str, *args: Any, **kwargs: Any) -> None:  # type: ignore[misc]
        _fallback_logger.error(msg, *args, **kwargs)


PASSWORD_INPUT_KEYS = {"gmail_user_password", "login_user_password"}
COMMA_LIST_KEYS = {"gmail_receiver_users"}
_WHITESPACE_RE = re.compile(r"\s+")


def _clean_secret(secret: str | None) -> str:
    """복사/붙여넣기 시 포함될 수 있는 모든 공백·개행·특수공백 문자를 제거합니다."""
    if secret is None:
        return ""
    return _WHITESPACE_RE.sub("", str(secret).replace("\u00a0", "").replace("\u3000", ""))


def _mask_secret(secret: str | None) -> str:
    cleaned = _clean_secret(secret)
    if not cleaned:
        return "<EMPTY>"
    if len(cleaned) <= 4:
        return "*" * len(cleaned)
    return f"{cleaned[:2]}{'*' * (len(cleaned) - 4)}{cleaned[-2:]}(len={len(cleaned)})"


def _normalize_email_address(email: str | None) -> str:
    cleaned = _clean_secret(email)
    if cleaned and "@" not in cleaned:
        cleaned = f"{cleaned}@gmail.com"
    return cleaned


def _parse_comma_list(raw: Any) -> list[str]:
    if isinstance(raw, (list, tuple, set)):
        return [_clean_secret(item) for item in raw if _clean_secret(item)]
    if raw is None:
        return []
    return [_clean_secret(part) for part in str(raw).split(",") if _clean_secret(part)]


def _format_comma_list(val: Any) -> str:
    return ", ".join(_parse_comma_list(val))


def _send_test_email_job(
    sender_email: str,
    app_password: str,
    recipients: list[str],
    progress_cb: Any = None,
    cancel_event: threading.Event | None = None,
    cancel_token: CancelToken | None = None,
) -> str:
    subject = "테스트 메일 발송"
    body = "설정 화면에서 전송한 Gmail 테스트 메일입니다."
    start_mono = time.monotonic()

    logd(
        f"[_send_test_email_job] 작업 시작 | sender_email={sender_email!r}, "
        f"app_password={_mask_secret(app_password)}, recipients={recipients!r}, subject={subject!r}"
    )

    if cancel_event and cancel_event.is_set():
        loge(
            f"[_send_test_email_job] 시작 전 취소 감지 | sender_email={sender_email!r}, "
            f"recipients={recipients!r}"
        )
        raise InterruptedError("메일 전송이 취소되었습니다.")

    if progress_cb:
        progress_cb(30, "Gmail SMTP 연결 및 전송 중...")

    try:
        GmailSender().send_email(
            to=recipients,
            subject=subject,
            body=body,
            sender_email=sender_email,
            app_password=app_password,
        )
    except Exception as exc:
        elapsed = time.monotonic() - start_mono
        loge(
            f"[_send_test_email_job] 전송 실패 | elapsed={elapsed:.2f}s, "
            f"error_type={type(exc).__name__}, error={exc}, "
            f"sender_email={sender_email!r}, app_password={_mask_secret(app_password)}, "
            f"recipients={recipients!r}"
        )
        raise

    if cancel_event and cancel_event.is_set():
        loge(
            f"[_send_test_email_job] 전송 직후 취소 감지 | sender_email={sender_email!r}, "
            f"recipients={recipients!r}"
        )
        raise InterruptedError("메일 전송이 취소되었습니다.")

    if progress_cb:
        progress_cb(100, "메일 전송 완료")

    elapsed = time.monotonic() - start_mono
    logd(
        f"[_send_test_email_job] 전송 성공 | elapsed={elapsed:.2f}s, "
        f"sender_email={sender_email!r}, recipients={recipients!r}"
    )
    return f"테스트 메일을 전송했습니다.\n계정: {sender_email}\n수신자: {', '.join(recipients)}"


class _GeneralEmailTaskListener(TaskListenerBase):
    def __init__(self, tab: "GeneralTab") -> None:
        super().__init__(owner_widget=tab)
        self._tab = tab

    def on_task_finished(self, task_key: str, task_name: str, status: str, data: Any) -> None:
        self._tab.on_email_task_finished(task_key, status, data)


class GeneralConfig(FileConfigManager):
    section = "GeneralSettings"
    section_order = 10
    auto_save = False
    schema = {
        "login_user_name": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "login_user_password": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "auto_login": {"default": False, "type": ConfigType.BOOLEAN},
        "startup_enabled": {"default": False, "type": ConfigType.BOOLEAN},
        "log_print_enabled": {"default": True, "type": ConfigType.BOOLEAN},
        "print_detect_enabled": {"default": True, "type": ConfigType.BOOLEAN},
        "transfer_show_completed": {"default": False, "type": ConfigType.BOOLEAN},
        "transfer_period": {"default": "today", "type": ConfigType.STRING},
        "transfer_start_date": {"default": "", "type": ConfigType.STRING},
        "transfer_end_date": {"default": "", "type": ConfigType.STRING},
        "status_poll_interval": {"default": 3, "type": ConfigType.INTEGER},
        "expiration_check_interval": {"default": 10, "type": ConfigType.INTEGER},
        "active_main_tab": {"default": 0, "type": ConfigType.INTEGER},
        "settings_active_tab": {"default": 0, "type": ConfigType.INTEGER},
        "gmail_user_name": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "gmail_user_password": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "gmail_receiver_users": {
            "default": "",
            "type": ConfigType.LIST,
            "encrypted": True,
        },
    }

    def __init__(self):
        super().__init__()
        self._sync_to_globals()

    def set(self, key: str, value: Any) -> bool:
        if key in COMMA_LIST_KEYS:
            value = _parse_comma_list(value)
        elif key in PASSWORD_INPUT_KEYS or key == "gmail_user_name":
            value = _clean_secret(value)
        changed = super().set(key, value)
        if changed and key == "login_user_name":
            self._sync_to_globals()
        return changed

    def _sync_to_globals(self):
        try:
            app_globals.GLOBAL_LOGIN_USER_NAME = self.get("login_user_name")
        except Exception:
            pass


class GeneralTab(AutoGeometryWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = GeneralConfig()
        self.widgets = {}
        self._email_listener = _GeneralEmailTaskListener(self)
        self._active_email_task_key: str | None = None
        self.destroyed.connect(lambda *_: TaskManager().on_window_closing(self._email_listener))
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)

        scroll_content = QWidget()
        layout = QVBoxLayout(scroll_content)

        layout.addWidget(QLabel("<h3>General Application Settings</h3>"))

        for key, meta in self.config.schema.items():
            default_val = meta.get("default")
            config_type = meta.get("type")
            current_val = self.config.get(key)

            row_layout = QHBoxLayout()

            if key == "startup_enabled":
                label_text = "Register automatically at Windows startup"
            else:
                label_text = key.replace("_", " ").title()

            label = QLabel(label_text)
            row_layout.addWidget(label)

            if config_type == ConfigType.BOOLEAN:
                widget = QCheckBox()
                widget.setChecked(bool(current_val if current_val is not None else default_val))
                widget.toggled.connect(lambda checked, k=key: self.config.set(k, checked))
                row_layout.addWidget(widget)

            elif config_type == ConfigType.INTEGER:
                widget = QSpinBox()
                widget.setRange(-999999, 999999)
                widget.setValue(int(current_val if current_val is not None else default_val))
                widget.valueChanged.connect(lambda val, k=key: self.config.set(k, val))
                row_layout.addWidget(widget)

            else:
                widget = QLineEdit()
                if key in PASSWORD_INPUT_KEYS:
                    widget.setEchoMode(QLineEdit.Password)
                elif key in COMMA_LIST_KEYS:
                    widget.setPlaceholderText("user1@gmail.com, user2@gmail.com")

                raw_val = current_val if current_val is not None else default_val
                text_val = _format_comma_list(raw_val) if key in COMMA_LIST_KEYS else str(raw_val)
                widget.setText(text_val)
                widget.textChanged.connect(lambda text, k=key: self.config.set(k, text))
                row_layout.addWidget(widget)

            self.widgets[key] = widget
            layout.addLayout(row_layout)

            if key == "gmail_receiver_users":
                send_row = QHBoxLayout()
                send_row.addWidget(QLabel("Receiver"))

                self.email_receiver_input = QLineEdit()
                self.email_receiver_input.setPlaceholderText(
                    "비워두면 Gmail Receiver Users 또는 발신 계정으로 전송"
                )
                saved_receivers = _parse_comma_list(current_val)
                if saved_receivers:
                    self.email_receiver_input.setText(", ".join(saved_receivers))
                send_row.addWidget(self.email_receiver_input)

                self.send_email_btn = QPushButton("Send Email")
                self.send_email_btn.clicked.connect(self.on_send_email_clicked)
                send_row.addWidget(self.send_email_btn)

                layout.addLayout(send_row)

        layout.addStretch()
        main_layout.addWidget(scroll_content)

    def on_send_email_clicked(self):
        logd("[GeneralTab.on_send_email_clicked] Send Email 버튼 클릭됨")
        if self._active_email_task_key is not None:
            logd(
                f"[GeneralTab.on_send_email_clicked] 이미 진행 중인 메일 작업 있음 -> 무시 "
                f"(active_key={self._active_email_task_key})"
            )
            return

        self.save_to_config()

        sender_email = _normalize_email_address(self.config.get("gmail_user_name"))
        raw_password = _clean_secret(self.config.get("gmail_user_password"))
        logd(
            f"[GeneralTab.on_send_email_clicked] 설정값 로드 | sender_email={sender_email!r}, "
            f"app_password={_mask_secret(raw_password)}"
        )

        if not sender_email or not raw_password:
            loge(
                f"[GeneralTab.on_send_email_clicked] 필수 설정 누락 | "
                f"sender_email={sender_email!r}, password_present={bool(raw_password)}"
            )
            QMessageBox.warning(
                self,
                "설정 누락",
                "Gmail User Name과 Gmail User Password를 먼저 입력하세요.",
            )
            return

        try:
            app_password = validate_gmail_app_password(sender_email, raw_password)
        except ValueError as exc:
            loge(
                f"[GeneralTab.on_send_email_clicked] Gmail 앱 비밀번호 검증 실패 | "
                f"sender_email={sender_email!r}, password={_mask_secret(raw_password)}, error={exc}"
            )
            QMessageBox.warning(self, "비밀번호 형식 오류", str(exc))
            return

        recipients = _parse_comma_list(self.email_receiver_input.text())
        if not recipients:
            recipients = _parse_comma_list(self.config.get("gmail_receiver_users"))
        if not recipients:
            recipients = [sender_email]

        task_key = f"GENERAL_TEST_EMAIL_{id(self)}_{int(time.time() * 1000)}"
        self._active_email_task_key = task_key
        self.send_email_btn.setEnabled(False)
        self.send_email_btn.setText("Sending...")

        logd(
            f"[GeneralTab.on_send_email_clicked] TaskManager 제출 | task_key={task_key}, "
            f"priority=HIGH, sender_email={sender_email!r}, "
            f"app_password={_mask_secret(app_password)}, recipients={recipients!r}"
        )

        try:
            TaskManager().submit(
                self._email_listener,
                TaskPriority.HIGH,
                task_key,
                "Gmail 테스트 메일 전송",
                _send_test_email_job,
                sender_email,
                app_password,
                recipients,
                cancel_on_close=False,
            )
        except Exception as exc:
            self._active_email_task_key = None
            self.send_email_btn.setEnabled(True)
            self.send_email_btn.setText("Send Email")
            loge(
                f"[GeneralTab.on_send_email_clicked] TaskManager 제출 실패 | task_key={task_key}, "
                f"error_type={type(exc).__name__}, error={exc}"
            )
            QMessageBox.critical(self, "작업 등록 오류", str(exc))

    def on_email_task_finished(self, task_key: str, status: str, data: Any):
        logd(
            f"[GeneralTab.on_email_task_finished] 완료 수신 | task_key={task_key}, "
            f"status={status}, data={data!r}"
        )
        if task_key == self._active_email_task_key:
            self._active_email_task_key = None
        self.send_email_btn.setEnabled(True)
        self.send_email_btn.setText("Send Email")

        if status == "SUCCESS":
            logd(f"[GeneralTab.on_email_task_finished] 메일 전송 성공 처리 | task_key={task_key}")
            QMessageBox.information(self, "메일 전송 완료", str(data))
        elif status == "CANCELLED":
            logd(
                f"[GeneralTab.on_email_task_finished] 메일 전송 취소 처리 | "
                f"task_key={task_key}, reason={data!r}"
            )
            QMessageBox.information(self, "메일 전송 취소", str(data))
        else:
            loge(
                f"[GeneralTab.on_email_task_finished] 메일 전송 실패 처리 | "
                f"task_key={task_key}, error={data!r}"
            )
            QMessageBox.critical(self, "메일 전송 오류", f"메일 전송 실패:\n{data}")

    def save_to_config(self):
        for key, widget in self.widgets.items():
            if isinstance(widget, QCheckBox):
                value = widget.isChecked()
            elif isinstance(widget, QSpinBox):
                value = widget.value()
            elif isinstance(widget, QLineEdit):
                value = widget.text()
            else:
                continue

            self.config.set(key, value)

    def closeEvent(self, event: QCloseEvent):
        try:
            self.save_to_config()
            TaskManager().on_window_closing(self._email_listener)
        finally:
            super().closeEvent(event)


general_config = GeneralConfig()
register_settings_tab("general", "General", GeneralTab, order=10)

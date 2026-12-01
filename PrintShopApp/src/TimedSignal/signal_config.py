from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Final, List, Mapping, Optional

from PySide6.QtCore import QCoreApplication, QObject, QTimer, Signal

from Common.config import ConfigType, FileConfigManager
from Common.log import logd, loge, set_file_tag, flush_signal_logs

set_file_tag("SIG_GEN")


class SignalMode(str, Enum):
    """시그널 실행 방식"""

    PERIODIC = "periodic"  # 일정 주기마다 반복
    ON_START = "on_start"  # 프로그램 시작 시 1회 수행
    ON_EXIT = "on_exit"  # 프로그램 종료 감지 후 1회 수행


@dataclass(frozen=True)
class SignalScheduleItem:
    """개별 시그널 정의"""

    name: str
    interval: float = 1.0
    enabled: bool = True
    mode: SignalMode = SignalMode.PERIODIC

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "interval": float(self.interval),
            "enabled": bool(self.enabled),
            "mode": self.mode.value,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SignalScheduleItem":
        name = str(data.get("name", "")).strip()
        if not name:
            raise ValueError("시그널 이름(name)은 비어 있을 수 없습니다.")

        mode_raw = str(data.get("mode", SignalMode.PERIODIC.value)).strip()
        mode = SignalMode(mode_raw)

        interval = float(data.get("interval", 1.0))
        if mode == SignalMode.PERIODIC and interval <= 0:
            raise ValueError("시그널 주기(interval)는 0보다 커야 합니다.")

        enabled = bool(data.get("enabled", True))
        return cls(name=name, interval=interval, enabled=enabled, mode=mode)


DEFAULT_SIGNAL_SCHEDULES: Final[List[Dict[str, Any]]] = [
    {
        "name": "heartbeat",
        "interval": 1.0,
        "enabled": True,
        "mode": SignalMode.PERIODIC.value,
    },
]


class SignalConfig(FileConfigManager):
    """SignalTab 설정 스키마 및 저장/로드 관리 클래스"""

    section = "SignalConfig"
    section_order = 23
    auto_save = False
    schema = {
        "auto_start": {
            "default": True,
            "type": ConfigType.BOOLEAN,
            "encrypted": False,
        },
        "default_interval": {
            "default": 1.0,
            "type": ConfigType.STRING,
            "encrypted": False,
        },
        "schedules_json": {
            "default": json.dumps(DEFAULT_SIGNAL_SCHEDULES, ensure_ascii=False),
            "type": ConfigType.STRING,
            "encrypted": False,
        },
    }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.load()

    def load(self) -> None:
        """설정을 로드하고 스키마/스케줄 데이터의 유효성을 정규화합니다."""
        parent_load = getattr(super(), "load", None)
        if callable(parent_load):
            try:
                parent_load()
            except Exception as exc:
                loge(f"SignalConfig 상위 load 실패, 기본값으로 진행합니다: {exc}")

        raw_auto_start = self.get("auto_start")
        if isinstance(raw_auto_start, str):
            normalized_auto_start = raw_auto_start.strip().lower() in ("1", "true", "yes", "on")
        else:
            normalized_auto_start = bool(raw_auto_start)
        self.set("auto_start", normalized_auto_start)

        normalized_interval = self.get_default_interval()
        self.set("default_interval", str(normalized_interval))

        normalized_schedules = self.get_schedules()
        self.set_schedules(normalized_schedules)

        logd(
            f"SignalConfig loaded: auto_start={normalized_auto_start}, "
            f"default_interval={normalized_interval}, schedules={len(normalized_schedules)}"
        )

    def save(self) -> bool:
        """현재 설정값을 검증·정규화한 뒤 변경 사항이 있을 때 저장합니다."""
        try:
            normalized_interval = self.get_default_interval()
            self.set("default_interval", str(normalized_interval))
            self.set_schedules(self.get_schedules())

            if not getattr(self, "is_dirty", True):
                logd("SignalConfig save skipped: no dirty changes.")
                return True

            parent_save = getattr(super(), "save", None)
            if callable(parent_save):
                parent_save()
            logd("SignalConfig saved successfully.")
            return True
        except Exception as exc:
            loge(f"SignalConfig save 실패: {exc}")
            return False

    def get_schedules(self) -> List[SignalScheduleItem]:
        """설정에 저장된 시그널 목록을 파싱하여 반환합니다."""
        raw = self.get("schedules_json")
        if not raw:
            return [SignalScheduleItem.from_dict(item) for item in DEFAULT_SIGNAL_SCHEDULES]

        try:
            parsed = json.loads(str(raw))
        except Exception:
            return [SignalScheduleItem.from_dict(item) for item in DEFAULT_SIGNAL_SCHEDULES]

        if not isinstance(parsed, list):
            return []

        items: List[SignalScheduleItem] = []
        seen: set[str] = set()
        for entry in parsed:
            if not isinstance(entry, Mapping):
                continue
            try:
                item = SignalScheduleItem.from_dict(entry)
            except ValueError:
                continue
            if item.name in seen:
                continue
            seen.add(item.name)
            items.append(item)
        return items

    def set_schedules(self, items: List[SignalScheduleItem]) -> None:
        """시그널 목록을 JSON 문자열로 설정에 반영합니다."""
        serialized = json.dumps([item.to_dict() for item in items], ensure_ascii=False)
        self.set("schedules_json", serialized)

    def get_default_interval(self) -> float:
        try:
            val = float(self.get("default_interval") or 1.0)
            return val if val > 0 else 1.0
        except (TypeError, ValueError):
            return 1.0

    def set_default_interval(self, interval: float) -> None:
        if interval <= 0:
            raise ValueError("기본 주기는 0보다 커야 합니다.")
        self.set("default_interval", str(float(interval)))


@dataclass
class _TimerEntry:
    name: str
    interval_sec: float
    enabled: bool
    mode: SignalMode
    timer: Optional[QTimer] = None
    timeout_connected: bool = False


class QtSignalGenerator(QObject):
    """주기 반복, 시작 시 1회, 종료 시 1회 시그널을 발생시키고 관리하는 클래스"""

    signal_emitted = Signal(str)

    def __init__(
        self,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._entries: Dict[str, _TimerEntry] = {}
        self._running: bool = False
        self._exit_emitted: bool = False
        self._quit_hook_connected: bool = False

    def _ensure_app_quit_hook(self) -> None:
        if self._quit_hook_connected:
            return
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._on_app_exit)
            self._quit_hook_connected = True

    @property
    def is_running(self) -> bool:
        return self._running

    def _emit_signal(self, name: str, source: str = "") -> None:
        """시그널을 방출하면서 로그를 출력합니다."""
        if source:
            logd(f"[SIGNAL EMIT] name={name} ({source})")
        else:
            logd(f"[SIGNAL EMIT] name={name}")
        self.signal_emitted.emit(name)

    def _connect_periodic_timer(self, entry: _TimerEntry) -> None:
        if entry.timer is None:
            return
        if entry.timeout_connected:
            try:
                entry.timer.timeout.disconnect()
            except Exception:
                pass
            entry.timeout_connected = False

        entry.timer.timeout.connect(
            lambda sig_name=entry.name: self._emit_signal(sig_name, SignalMode.PERIODIC.value)
        )
        entry.timeout_connected = True

    def _emit_on_start(self, name: str) -> None:
        QTimer.singleShot(
            0,
            lambda sig_name=name: self._emit_signal(sig_name, SignalMode.ON_START.value),
        )

    def add(
        self,
        name: str,
        interval: float = 1.0,
        enabled: bool = True,
        mode: SignalMode = SignalMode.PERIODIC,
        immediate: bool = False,
    ) -> None:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("시그널 이름을 입력하세요.")

        mode_enum = SignalMode(mode)
        if mode_enum == SignalMode.PERIODIC and interval <= 0:
            raise ValueError("interval은 0보다 커야 합니다.")
        if clean_name in self._entries:
            raise ValueError(f"이미 존재하는 시그널입니다: '{clean_name}'")

        timer: Optional[QTimer] = None
        if mode_enum == SignalMode.PERIODIC:
            timer = QTimer(self)
            timer.setInterval(self._to_ms(interval))

        entry = _TimerEntry(
            name=clean_name,
            interval_sec=float(interval),
            enabled=bool(enabled),
            mode=mode_enum,
            timer=timer,
            timeout_connected=False,
        )
        if mode_enum == SignalMode.PERIODIC:
            self._connect_periodic_timer(entry)

        self._entries[clean_name] = entry

        if self._running and enabled:
            if mode_enum == SignalMode.PERIODIC and timer is not None:
                timer.start()
                if immediate:
                    self._emit_signal(clean_name, "immediate")
            elif mode_enum == SignalMode.ON_START:
                self._emit_on_start(clean_name)

    def edit(
        self,
        name: str,
        *,
        new_name: Optional[str] = None,
        interval: Optional[float] = None,
        enabled: Optional[bool] = None,
        mode: Optional[SignalMode] = None,
        reset_timer: bool = True,
    ) -> None:
        entry = self._entries.get(name)
        if entry is None:
            raise KeyError(f"존재하지 않는 시그널입니다: '{name}'")

        target_mode = SignalMode(mode) if mode is not None else entry.mode
        target_interval = float(interval) if interval is not None else entry.interval_sec

        if target_mode == SignalMode.PERIODIC and target_interval <= 0:
            raise ValueError("interval은 0보다 커야 합니다.")

        target_name = name
        if new_name is not None:
            cleaned = new_name.strip()
            if not cleaned:
                raise ValueError("시그널 이름은 비어 있을 수 없습니다.")
            if cleaned != name:
                if cleaned in self._entries:
                    raise ValueError(f"이미 존재하는 시그널입니다: '{cleaned}'")
                del self._entries[name]
                entry.name = cleaned
                self._entries[cleaned] = entry
                target_name = cleaned

        if mode is not None and target_mode != entry.mode:
            if entry.timer is not None:
                entry.timer.stop()
                entry.timer.deleteLater()
                entry.timer = None
            entry.timeout_connected = False
            entry.mode = target_mode
            if target_mode == SignalMode.PERIODIC:
                entry.timer = QTimer(self)
                entry.timer.setInterval(self._to_ms(target_interval))

        if interval is not None:
            entry.interval_sec = float(interval)
            if entry.timer is not None:
                entry.timer.setInterval(self._to_ms(interval))
                if reset_timer and entry.timer.isActive():
                    entry.timer.start()

        if entry.mode == SignalMode.PERIODIC:
            self._connect_periodic_timer(entry)

        if enabled is not None:
            entry.enabled = bool(enabled)

        if entry.mode == SignalMode.PERIODIC and entry.timer is not None:
            if entry.enabled and self._running:
                if not entry.timer.isActive() or reset_timer:
                    entry.timer.start()
            else:
                entry.timer.stop()
        elif entry.mode == SignalMode.ON_START and enabled and self._running:
            self._emit_on_start(target_name)

        _ = target_name

    def remove(self, name: str) -> bool:
        entry = self._entries.pop(name, None)
        if entry is None:
            return False
        if entry.timer is not None:
            entry.timer.stop()
            entry.timer.deleteLater()
        return True

    def clear(self) -> None:
        for name in list(self._entries.keys()):
            self.remove(name)

    def load_from_items(self, items: List[SignalScheduleItem]) -> None:
        was_running = self._running
        self.stop()
        self.clear()
        for item in items:
            self.add(
                item.name,
                interval=item.interval,
                enabled=item.enabled,
                mode=item.mode,
            )
        if was_running:
            self.start()

    def export_items(self) -> List[SignalScheduleItem]:
        return [
            SignalScheduleItem(
                name=e.name,
                interval=e.interval_sec,
                enabled=e.enabled,
                mode=e.mode,
            )
            for e in self._entries.values()
        ]

    def list_rules(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": e.name,
                "interval": e.interval_sec,
                "enabled": e.enabled,
                "mode": e.mode.value,
                "active": bool(e.timer and e.timer.isActive()),
            }
            for e in self._entries.values()
        ]

    def start(self) -> None:
        self._running = True
        self._exit_emitted = False

        for entry in self._entries.values():
            if not entry.enabled:
                continue

            if entry.mode == SignalMode.PERIODIC and entry.timer is not None:
                if not entry.timer.isActive():
                    entry.timer.start()
            elif entry.mode == SignalMode.ON_START:
                self._emit_on_start(entry.name)

    def stop(self) -> None:
        self._running = False
        for entry in self._entries.values():
            if entry.timer is not None:
                entry.timer.stop()

    def _on_app_exit(self) -> None:
        """프로그램 종료 감지(aboutToQuit) 시 ON_EXIT 시그널을 1회 발생"""
        if self._exit_emitted:
            return
        self._exit_emitted = True

        for entry in self._entries.values():
            if entry.enabled and entry.mode == SignalMode.ON_EXIT:
                self._emit_signal(entry.name, SignalMode.ON_EXIT.value)
        self.stop()

        flush_signal_logs()

    @staticmethod
    def _to_ms(seconds: float) -> int:
        return max(1, int(round(seconds * 1000)))


signal_config = SignalConfig()
signal_generator = QtSignalGenerator()


def signal_generater_init() -> QtSignalGenerator:
    """전역 SignalConfig 및 QtSignalGenerator를 초기화하고 시작합니다."""
    signal_config.load()
    items = signal_config.get_schedules()
    signal_generator.load_from_items(items)
    signal_generator._ensure_app_quit_hook()
    if bool(signal_config.get("auto_start")):
        signal_generator.start()
    return signal_generator

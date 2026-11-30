from email.message import EmailMessage
import logging
import mimetypes
import os
from pathlib import Path
import re
import smtplib
import time
from typing import Iterable

try:
    from Common.log import logd, loge, set_file_tag  # type: ignore

    set_file_tag("GMAIL_SENDER")
except Exception:
    _fallback_logger = logging.getLogger("GMAIL_SENDER")
    if not _fallback_logger.handlers:
        _handler = logging.StreamHandler()
        _handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] [GMAIL_SENDER] %(message)s", "%H:%M:%S")
        )
        _fallback_logger.addHandler(_handler)
        _fallback_logger.setLevel(logging.DEBUG)

    def logd(msg: str, *args, **kwargs) -> None:  # type: ignore[misc]
        _fallback_logger.debug(msg, *args, **kwargs)

    def loge(msg: str, *args, **kwargs) -> None:  # type: ignore[misc]
        _fallback_logger.error(msg, *args, **kwargs)


try:
    from setting.general_settings import general_config
except Exception:
    general_config = None

GMAIL_APP_PASSWORD_LENGTH = 16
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


def _is_gmail_account(email: str | None) -> bool:
    normalized = _normalize_email_address(email).lower()
    return normalized.endswith("@gmail.com")


def validate_gmail_app_password(sender_email: str | None, app_password: str | None) -> str:
    """계정이 Gmail인 경우 공백 제거 후 16자리 앱 비밀번호인지 검증합니다."""
    cleaned_password = _clean_secret(app_password)
    if not cleaned_password:
        raise ValueError("Gmail 앱 비밀번호(app_password)가 비어 있습니다.")

    if _is_gmail_account(sender_email) and len(cleaned_password) != GMAIL_APP_PASSWORD_LENGTH:
        raise ValueError(
            f"Gmail 계정({_normalize_email_address(sender_email)})은 16자리 앱 비밀번호가 필요합니다. "
            f"(현재 {len(cleaned_password)}자리)"
        )
    return cleaned_password


def _normalize_recipients(addrs: str | Iterable[str] | None) -> list[str]:
    if addrs is None:
        return []
    if isinstance(addrs, str):
        return [_clean_secret(addr) for addr in addrs.split(",") if _clean_secret(addr)]
    return [_clean_secret(addr) for addr in addrs if _clean_secret(addr)]


class GmailSender:
    def __init__(
        self,
        sender_email: str | None = None,
        app_password: str | None = None,
        smtp_host: str = "smtp.gmail.com",
        smtp_port: int = 465,
        timeout: float = 30.0,
    ):
        cfg_email = ""
        cfg_password = ""
        if general_config is not None:
            try:
                cfg_email = _normalize_email_address(general_config.get("gmail_user_name"))
                cfg_password = _clean_secret(general_config.get("gmail_user_password"))
            except Exception as exc:
                loge(
                    f"[GmailSender.__init__] general_config 조회 실패: {type(exc).__name__}: {exc}"
                )

        self.default_sender_email = (
            _normalize_email_address(sender_email)
            or cfg_email
            or _normalize_email_address(os.environ.get("GMAIL_USER_NAME"))
        )
        self.default_app_password = (
            _clean_secret(app_password)
            or cfg_password
            or _clean_secret(os.environ.get("GMAIL_APP_PASSWORD"))
        )
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.timeout = timeout

        logd(
            f"[GmailSender.__init__] 초기화 완료 | host={self.smtp_host}:{self.smtp_port}, "
            f"timeout={self.timeout}s, default_sender={self.default_sender_email or '<NONE>'}, "
            f"default_password={_mask_secret(self.default_app_password)}"
        )

    def _resolve_credentials(
        self,
        sender_email: str | None = None,
        app_password: str | None = None,
    ) -> tuple[str, str]:
        resolved_email = _normalize_email_address(sender_email) or self.default_sender_email
        raw_password = _clean_secret(app_password) or self.default_app_password
        logd(
            f"[GmailSender._resolve_credentials] 인자 sender={sender_email!r}, "
            f"인자 app_password={_mask_secret(app_password)} -> "
            f"최종 sender={resolved_email or '<NONE>'}, password={_mask_secret(raw_password)}"
        )
        if not resolved_email or not raw_password:
            loge(
                f"[GmailSender._resolve_credentials] 인증 정보 누락 | "
                f"sender={resolved_email or '<NONE>'}, password_present={bool(raw_password)}"
            )
            raise ValueError(
                "Gmail 계정(sender_email) 또는 앱 비밀번호(app_password)가 지정되지 않았습니다."
            )

        validated_password = validate_gmail_app_password(resolved_email, raw_password)
        return resolved_email, validated_password

    def is_configured(
        self,
        sender_email: str | None = None,
        app_password: str | None = None,
    ) -> bool:
        email = _normalize_email_address(sender_email) or self.default_sender_email
        password = _clean_secret(app_password) or self.default_app_password
        if not email or not password:
            logd(
                f"[GmailSender.is_configured] configured=False, "
                f"sender={email or '<NONE>'}, password={_mask_secret(password)}"
            )
            return False
        try:
            validate_gmail_app_password(email, password)
        except ValueError as exc:
            logd(f"[GmailSender.is_configured] configured=False (사유: {exc})")
            return False

        logd(
            f"[GmailSender.is_configured] configured=True, "
            f"sender={email}, password={_mask_secret(password)}"
        )
        return True

    def send_email(
        self,
        to: str | Iterable[str],
        subject: str,
        body: str,
        sender_email: str | None = None,
        app_password: str | None = None,
        html_body: str | None = None,
        attachments: Iterable[str | Path] | None = None,
        cc: str | Iterable[str] | None = None,
        bcc: str | Iterable[str] | None = None,
    ) -> None:
        start_mono = time.monotonic()
        attachment_paths = [Path(p) for p in attachments] if attachments else []
        attachment_names = [p.name for p in attachment_paths]

        logd(
            f"[GmailSender.send_email] 전송 요청 시작 | "
            f"arg_sender={sender_email!r}, arg_password={_mask_secret(app_password)}, "
            f"to={to!r}, cc={cc!r}, bcc={bcc!r}, subject={subject!r}, "
            f"body_len={len(body or '')}, has_html={bool(html_body)}, "
            f"attachments={attachment_names}, host={self.smtp_host}:{self.smtp_port}, timeout={self.timeout}s"
        )

        try:
            resolved_email, resolved_password = self._resolve_credentials(
                sender_email=sender_email,
                app_password=app_password,
            )

            to_list = _normalize_recipients(to)
            cc_list = _normalize_recipients(cc)
            bcc_list = _normalize_recipients(bcc)

            if not to_list:
                loge(f"[GmailSender.send_email] 수신자 누락 | to={to!r}, subject={subject!r}")
                raise ValueError("수신자(to) 이메일 주소가 필요합니다.")

            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = resolved_email
            msg["To"] = ", ".join(to_list)
            if cc_list:
                msg["Cc"] = ", ".join(cc_list)

            msg.set_content(body)

            if html_body:
                msg.add_alternative(html_body, subtype="html")
                logd(f"[GmailSender.send_email] HTML 본문 추가 완료 (len={len(html_body)})")

            for path in attachment_paths:
                if not path.exists():
                    loge(f"[GmailSender.send_email] 첨부파일 없음 | path={path}")
                    raise FileNotFoundError(f"첨부파일을 찾을 수 없습니다: {path}")
                mime_type, _ = mimetypes.guess_type(path.name)
                if mime_type:
                    maintype, subtype = mime_type.split("/", 1)
                else:
                    maintype, subtype = "application", "octet-stream"

                file_bytes = path.read_bytes()
                msg.add_attachment(
                    file_bytes,
                    maintype=maintype,
                    subtype=subtype,
                    filename=path.name,
                )
                logd(
                    f"[GmailSender.send_email] 첨부파일 추가 | file={path.name}, "
                    f"mime={maintype}/{subtype}, size={len(file_bytes)}B"
                )

            recipients = to_list + cc_list + bcc_list
            logd(
                f"[GmailSender.send_email] SMTP_SSL 연결 시도 | host={self.smtp_host}, "
                f"port={self.smtp_port}, from={resolved_email}, to={to_list}, "
                f"cc={cc_list}, bcc_count={len(bcc_list)}, total_recipients={recipients}"
            )

            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=self.timeout) as smtp:
                logd(
                    f"[GmailSender.send_email] SMTP_SSL 소켓/TLS 연결 성공 | "
                    f"host={self.smtp_host}:{self.smtp_port}"
                )
                logd(
                    f"[GmailSender.send_email] SMTP 로그인 시도 | user={resolved_email}, "
                    f"password={_mask_secret(resolved_password)}"
                )
                smtp.login(resolved_email, resolved_password)
                logd(f"[GmailSender.send_email] SMTP 로그인 성공 | user={resolved_email}")

                send_errs = smtp.send_message(msg, to_addrs=recipients)
                elapsed = time.monotonic() - start_mono
                logd(
                    f"[GmailSender.send_email] 메일 전송 성공 | elapsed={elapsed:.2f}s, "
                    f"from={resolved_email}, recipients={recipients}, subject={subject!r}, "
                    f"refused_recipients={send_errs}"
                )

        except Exception as exc:
            elapsed = time.monotonic() - start_mono
            loge(
                f"[GmailSender.send_email] 메일 전송 실패 | elapsed={elapsed:.2f}s, "
                f"error_type={type(exc).__name__}, error={exc}, "
                f"arg_sender={sender_email!r}, arg_password={_mask_secret(app_password)}, "
                f"to={to!r}, subject={subject!r}, host={self.smtp_host}:{self.smtp_port}"
            )
            raise


def send_gmail(
    sender_email: str,
    app_password: str,
    to: str | Iterable[str],
    subject: str,
    body: str,
    html_body: str | None = None,
    attachments: Iterable[str | Path] | None = None,
    cc: str | Iterable[str] | None = None,
    bcc: str | Iterable[str] | None = None,
) -> None:
    """계정(sender_email), 비밀번호(app_password), 수신자(to)를 인자로 받는 간편 전송 함수."""
    logd(
        f"[send_gmail] 래퍼 호출 | sender_email={sender_email!r}, "
        f"app_password={_mask_secret(app_password)}, to={to!r}, subject={subject!r}"
    )
    GmailSender().send_email(
        to=to,
        subject=subject,
        body=body,
        sender_email=sender_email,
        app_password=app_password,
        html_body=html_body,
        attachments=attachments,
        cc=cc,
        bcc=bcc,
    )


if __name__ == "__main__":
    send_gmail(
        sender_email="wizardcori@gmail.com",
        app_password=os.environ.get("GMAIL_APP_PASSWORD", "xxxx xxxx xxxx xxxx"),
        to="recipient@example.com",
        subject="파이썬 자동 메일 전송 테스트",
        body="안녕하세요.\n계정, 비밀번호, 수신자를 인자로 전달해 보낸 메일입니다.",
    )
    print("메일 전송이 완료되었습니다.")

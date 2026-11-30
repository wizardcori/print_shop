from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Final, Literal, Mapping, Optional, Sequence

import gspread
from google.oauth2.service_account import Credentials

from Common.config import ConfigType, FileConfigManager
from Social.Sheet.account_file import ServiceAccountFile

AuthMode = Literal["file", "values"]

SECRET_INPUT_KEYS = {
    "private_key",
    "private_key_id",
    "client_id",
    "client_x509_cert_url",
}
MULTILINE_INPUT_KEYS = {"private_key"}
AUTH_MODE_CHOICES = ["file", "values"]

ACCOUNT_VALUE_FIELD_MAP: Final[Dict[str, str]] = {
    "account_type": "type",
    "project_id": "project_id",
    "private_key_id": "private_key_id",
    "private_key": "private_key",
    "client_email": "client_email",
    "client_id": "client_id",
    "auth_uri": "auth_uri",
    "token_uri": "token_uri",
    "auth_provider_x509_cert_url": "auth_provider_x509_cert_url",
    "client_x509_cert_url": "client_x509_cert_url",
    "universe_domain": "universe_domain",
}


class SheetAccountConfig(FileConfigManager):
    """AccountConfig 탭 스키마 정의 (모든 항목 encrypted=True)"""

    section = "AccountConfig"
    section_order = 21
    auto_save = False
    schema = {
        "auth_mode": {
            "default": "file",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "service_account_file": {
            "default": "service_account.json",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "account_type": {
            "default": "service_account",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "project_id": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "private_key_id": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "private_key": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "client_email": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "client_id": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "auth_uri": {
            "default": "https://accounts.google.com/o/oauth2/auth",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "token_uri": {
            "default": "https://oauth2.googleapis.com/token",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "auth_provider_x509_cert_url": {
            "default": "https://www.googleapis.com/oauth2/v1/certs",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "client_x509_cert_url": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "universe_domain": {
            "default": "googleapis.com",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
        "gmail_user_name": {
            "default": "",
            "type": ConfigType.STRING,
            "encrypted": True,
        },
    }


AccountConfig = SheetAccountConfig


class ServiceAccountFields:
    """서비스 계정 JSON 내부 필드명 상수"""

    TYPE: Final[str] = "type"
    PROJECT_ID: Final[str] = "project_id"
    PRIVATE_KEY_ID: Final[str] = "private_key_id"
    PRIVATE_KEY: Final[str] = "private_key"
    CLIENT_EMAIL: Final[str] = "client_email"
    CLIENT_ID: Final[str] = "client_id"
    AUTH_URI: Final[str] = "auth_uri"
    TOKEN_URI: Final[str] = "token_uri"
    AUTH_PROVIDER_X509_CERT_URL: Final[str] = "auth_provider_x509_cert_url"
    CLIENT_X509_CERT_URL: Final[str] = "client_x509_cert_url"
    UNIVERSE_DOMAIN: Final[str] = "universe_domain"


class ServiceAccountConstants:
    """서비스 계정 기본 상수 값"""

    AUTH_MODE: Final[AuthMode] = "file"
    FILE_PATH: Final[str] = "service_account.json"

    TYPE: Final[str] = "service_account"
    PROJECT_ID: Final[str] = ""
    PRIVATE_KEY_ID: Final[str] = ""
    PRIVATE_KEY: Final[str] = ""
    CLIENT_EMAIL: Final[str] = ""
    CLIENT_ID: Final[str] = ""
    AUTH_URI: Final[str] = "https://accounts.google.com/o/oauth2/auth"
    TOKEN_URI: Final[str] = "https://oauth2.googleapis.com/token"
    AUTH_PROVIDER_X509_CERT_URL: Final[str] = "https://www.googleapis.com/oauth2/v1/certs"
    CLIENT_X509_CERT_URL: Final[str] = ""
    UNIVERSE_DOMAIN: Final[str] = "googleapis.com"
    GMAIL_USER_NAME: Final[str] = ""

    SCOPES: Final[tuple[str, ...]] = (
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    )


@dataclass(frozen=True)
class ServiceAccountConfig:
    """서비스 계정 및 계정 부가 설정 클래스 (파일 기반 또는 개별 값 기반)"""

    auth_mode: AuthMode = ServiceAccountConstants.AUTH_MODE
    file_path: str = ServiceAccountConstants.FILE_PATH

    account_type: str = ServiceAccountConstants.TYPE
    project_id: str = ServiceAccountConstants.PROJECT_ID
    private_key_id: str = ServiceAccountConstants.PRIVATE_KEY_ID
    private_key: str = ServiceAccountConstants.PRIVATE_KEY
    client_email: str = ServiceAccountConstants.CLIENT_EMAIL
    client_id: str = ServiceAccountConstants.CLIENT_ID
    auth_uri: str = ServiceAccountConstants.AUTH_URI
    token_uri: str = ServiceAccountConstants.TOKEN_URI
    auth_provider_x509_cert_url: str = ServiceAccountConstants.AUTH_PROVIDER_X509_CERT_URL
    client_x509_cert_url: str = ServiceAccountConstants.CLIENT_X509_CERT_URL
    universe_domain: str = ServiceAccountConstants.UNIVERSE_DOMAIN
    gmail_user_name: str = ServiceAccountConstants.GMAIL_USER_NAME

    @classmethod
    def from_file(
        cls,
        file_path: str = ServiceAccountConstants.FILE_PATH,
        gmail_user_name: str = ServiceAccountConstants.GMAIL_USER_NAME,
    ) -> "ServiceAccountConfig":
        raw_data = ServiceAccountFile(file_path).read_json(file_path)
        return cls(
            auth_mode="file",
            file_path=file_path,
            account_type=raw_data.get(ServiceAccountFields.TYPE, ServiceAccountConstants.TYPE),
            project_id=raw_data.get(
                ServiceAccountFields.PROJECT_ID, ServiceAccountConstants.PROJECT_ID
            ),
            private_key_id=raw_data.get(
                ServiceAccountFields.PRIVATE_KEY_ID,
                ServiceAccountConstants.PRIVATE_KEY_ID,
            ),
            private_key=raw_data.get(
                ServiceAccountFields.PRIVATE_KEY,
                ServiceAccountConstants.PRIVATE_KEY,
            ),
            client_email=raw_data.get(
                ServiceAccountFields.CLIENT_EMAIL,
                ServiceAccountConstants.CLIENT_EMAIL,
            ),
            client_id=raw_data.get(
                ServiceAccountFields.CLIENT_ID, ServiceAccountConstants.CLIENT_ID
            ),
            auth_uri=raw_data.get(ServiceAccountFields.AUTH_URI, ServiceAccountConstants.AUTH_URI),
            token_uri=raw_data.get(
                ServiceAccountFields.TOKEN_URI, ServiceAccountConstants.TOKEN_URI
            ),
            auth_provider_x509_cert_url=raw_data.get(
                ServiceAccountFields.AUTH_PROVIDER_X509_CERT_URL,
                ServiceAccountConstants.AUTH_PROVIDER_X509_CERT_URL,
            ),
            client_x509_cert_url=raw_data.get(
                ServiceAccountFields.CLIENT_X509_CERT_URL,
                ServiceAccountConstants.CLIENT_X509_CERT_URL,
            ),
            universe_domain=raw_data.get(
                ServiceAccountFields.UNIVERSE_DOMAIN,
                ServiceAccountConstants.UNIVERSE_DOMAIN,
            ),
            gmail_user_name=gmail_user_name,
        )

    @classmethod
    def from_values(
        cls,
        *,
        account_type: str = ServiceAccountConstants.TYPE,
        project_id: str = ServiceAccountConstants.PROJECT_ID,
        private_key_id: str = ServiceAccountConstants.PRIVATE_KEY_ID,
        private_key: str = ServiceAccountConstants.PRIVATE_KEY,
        client_email: str = ServiceAccountConstants.CLIENT_EMAIL,
        client_id: str = ServiceAccountConstants.CLIENT_ID,
        auth_uri: str = ServiceAccountConstants.AUTH_URI,
        token_uri: str = ServiceAccountConstants.TOKEN_URI,
        auth_provider_x509_cert_url: str = ServiceAccountConstants.AUTH_PROVIDER_X509_CERT_URL,
        client_x509_cert_url: str = ServiceAccountConstants.CLIENT_X509_CERT_URL,
        universe_domain: str = ServiceAccountConstants.UNIVERSE_DOMAIN,
        gmail_user_name: str = ServiceAccountConstants.GMAIL_USER_NAME,
        file_path: str = ServiceAccountConstants.FILE_PATH,
    ) -> "ServiceAccountConfig":
        return cls(
            auth_mode="values",
            file_path=file_path,
            account_type=account_type,
            project_id=project_id,
            private_key_id=private_key_id,
            private_key=private_key,
            client_email=client_email,
            client_id=client_id,
            auth_uri=auth_uri,
            token_uri=token_uri,
            auth_provider_x509_cert_url=auth_provider_x509_cert_url,
            client_x509_cert_url=client_x509_cert_url,
            universe_domain=universe_domain,
            gmail_user_name=gmail_user_name,
        )

    def to_service_account_info(self) -> Dict[str, Any]:
        normalized_key = self.private_key.replace("\\n", "\n") if self.private_key else ""
        return {
            ServiceAccountFields.TYPE: self.account_type,
            ServiceAccountFields.PROJECT_ID: self.project_id,
            ServiceAccountFields.PRIVATE_KEY_ID: self.private_key_id,
            ServiceAccountFields.PRIVATE_KEY: normalized_key,
            ServiceAccountFields.CLIENT_EMAIL: self.client_email,
            ServiceAccountFields.CLIENT_ID: self.client_id,
            ServiceAccountFields.AUTH_URI: self.auth_uri,
            ServiceAccountFields.TOKEN_URI: self.token_uri,
            ServiceAccountFields.AUTH_PROVIDER_X509_CERT_URL: self.auth_provider_x509_cert_url,
            ServiceAccountFields.CLIENT_X509_CERT_URL: self.client_x509_cert_url,
            ServiceAccountFields.UNIVERSE_DOMAIN: self.universe_domain,
        }


DEFAULT_SERVICE_ACCOUNT_CONFIG: Final[ServiceAccountConfig] = ServiceAccountConfig()


class GoogleAuthManager:
    """서비스 계정 인증 및 gspread 클라이언트 생성을 담당하는 클래스"""

    def __init__(
        self,
        service_account_config: Optional[ServiceAccountConfig] = None,
        scopes: Sequence[str] = ServiceAccountConstants.SCOPES,
    ) -> None:
        self.base_config: ServiceAccountConfig = (
            service_account_config or DEFAULT_SERVICE_ACCOUNT_CONFIG
        )
        self.scopes: tuple[str, ...] = tuple(scopes)

    def resolve_config(
        self,
        service_account_config: Optional[ServiceAccountConfig] = None,
        *,
        auth_mode: Optional[AuthMode] = None,
        file_path: Optional[str] = None,
        account_type: Optional[str] = None,
        project_id: Optional[str] = None,
        private_key_id: Optional[str] = None,
        private_key: Optional[str] = None,
        client_email: Optional[str] = None,
        client_id: Optional[str] = None,
        auth_uri: Optional[str] = None,
        token_uri: Optional[str] = None,
        auth_provider_x509_cert_url: Optional[str] = None,
        client_x509_cert_url: Optional[str] = None,
        universe_domain: Optional[str] = None,
        gmail_user_name: Optional[str] = None,
        overrides: Optional[Mapping[str, Any]] = None,
    ) -> ServiceAccountConfig:
        base = service_account_config or self.base_config

        has_explicit_values = any(
            val is not None
            for val in (
                account_type,
                project_id,
                private_key_id,
                private_key,
                client_email,
                client_id,
                auth_uri,
                token_uri,
                auth_provider_x509_cert_url,
                client_x509_cert_url,
                universe_domain,
            )
        )
        mode: AuthMode = auth_mode or ("values" if has_explicit_values else base.auth_mode)
        target_file = file_path or base.file_path
        target_gmail_user = gmail_user_name if gmail_user_name is not None else base.gmail_user_name

        if mode == "file" and (file_path is not None or base.auth_mode == "file"):
            cfg = ServiceAccountConfig.from_file(
                target_file,
                gmail_user_name=target_gmail_user,
            )
        else:
            cfg = ServiceAccountConfig.from_values(
                file_path=target_file,
                account_type=(account_type if account_type is not None else base.account_type),
                project_id=project_id if project_id is not None else base.project_id,
                private_key_id=(
                    private_key_id if private_key_id is not None else base.private_key_id
                ),
                private_key=(private_key if private_key is not None else base.private_key),
                client_email=(client_email if client_email is not None else base.client_email),
                client_id=client_id if client_id is not None else base.client_id,
                auth_uri=auth_uri if auth_uri is not None else base.auth_uri,
                token_uri=token_uri if token_uri is not None else base.token_uri,
                auth_provider_x509_cert_url=(
                    auth_provider_x509_cert_url
                    if auth_provider_x509_cert_url is not None
                    else base.auth_provider_x509_cert_url
                ),
                client_x509_cert_url=(
                    client_x509_cert_url
                    if client_x509_cert_url is not None
                    else base.client_x509_cert_url
                ),
                universe_domain=(
                    universe_domain if universe_domain is not None else base.universe_domain
                ),
                gmail_user_name=target_gmail_user,
            )

        if overrides:
            merged = cfg.to_service_account_info()
            merged.update(overrides)
            cfg = ServiceAccountConfig.from_values(
                file_path=cfg.file_path,
                account_type=merged[ServiceAccountFields.TYPE],
                project_id=merged[ServiceAccountFields.PROJECT_ID],
                private_key_id=merged[ServiceAccountFields.PRIVATE_KEY_ID],
                private_key=merged[ServiceAccountFields.PRIVATE_KEY],
                client_email=merged[ServiceAccountFields.CLIENT_EMAIL],
                client_id=merged[ServiceAccountFields.CLIENT_ID],
                auth_uri=merged[ServiceAccountFields.AUTH_URI],
                token_uri=merged[ServiceAccountFields.TOKEN_URI],
                auth_provider_x509_cert_url=merged[
                    ServiceAccountFields.AUTH_PROVIDER_X509_CERT_URL
                ],
                client_x509_cert_url=merged[ServiceAccountFields.CLIENT_X509_CERT_URL],
                universe_domain=merged[ServiceAccountFields.UNIVERSE_DOMAIN],
                gmail_user_name=cfg.gmail_user_name,
            )

        return cfg

    def get_client(
        self,
        service_account_config: Optional[ServiceAccountConfig] = None,
        *,
        auth_mode: Optional[AuthMode] = None,
        file_path: Optional[str] = None,
        account_type: Optional[str] = None,
        project_id: Optional[str] = None,
        private_key_id: Optional[str] = None,
        private_key: Optional[str] = None,
        client_email: Optional[str] = None,
        client_id: Optional[str] = None,
        auth_uri: Optional[str] = None,
        token_uri: Optional[str] = None,
        auth_provider_x509_cert_url: Optional[str] = None,
        client_x509_cert_url: Optional[str] = None,
        universe_domain: Optional[str] = None,
        gmail_user_name: Optional[str] = None,
        overrides: Optional[Mapping[str, Any]] = None,
    ) -> gspread.Client:
        """최종 설정을 기준으로 인증된 gspread 클라이언트를 반환합니다."""
        cfg = self.resolve_config(
            service_account_config=service_account_config,
            auth_mode=auth_mode,
            file_path=file_path,
            account_type=account_type,
            project_id=project_id,
            private_key_id=private_key_id,
            private_key=private_key,
            client_email=client_email,
            client_id=client_id,
            auth_uri=auth_uri,
            token_uri=token_uri,
            auth_provider_x509_cert_url=auth_provider_x509_cert_url,
            client_x509_cert_url=client_x509_cert_url,
            universe_domain=universe_domain,
            gmail_user_name=gmail_user_name,
            overrides=overrides,
        )

        if cfg.auth_mode == "file":
            creds = Credentials.from_service_account_file(
                cfg.file_path,
                scopes=list(self.scopes),
            )
        else:
            creds = Credentials.from_service_account_info(
                cfg.to_service_account_info(),
                scopes=list(self.scopes),
            )

        return gspread.authorize(creds)

    @classmethod
    def load_config_from_store(
        cls,
        config_store: Optional[SheetAccountConfig] = None,
    ) -> ServiceAccountConfig:
        """SheetAccountConfig에 저장된 값을 읽어 ServiceAccountConfig로 변환합니다."""
        store = config_store or SheetAccountConfig()
        auth_mode = str(store.get("auth_mode") or ServiceAccountConstants.AUTH_MODE).strip()
        file_path = str(
            store.get("service_account_file") or ServiceAccountConstants.FILE_PATH
        ).strip()
        gmail_user_name = str(
            store.get("gmail_user_name") or ServiceAccountConstants.GMAIL_USER_NAME
        ).strip()

        if auth_mode == "file":
            return ServiceAccountConfig.from_file(
                file_path=file_path,
                gmail_user_name=gmail_user_name,
            )

        return ServiceAccountConfig.from_values(
            account_type=str(store.get("account_type") or ServiceAccountConstants.TYPE),
            project_id=str(store.get("project_id") or ServiceAccountConstants.PROJECT_ID),
            private_key_id=str(
                store.get("private_key_id") or ServiceAccountConstants.PRIVATE_KEY_ID
            ),
            private_key=str(store.get("private_key") or ServiceAccountConstants.PRIVATE_KEY),
            client_email=str(store.get("client_email") or ServiceAccountConstants.CLIENT_EMAIL),
            client_id=str(store.get("client_id") or ServiceAccountConstants.CLIENT_ID),
            auth_uri=str(store.get("auth_uri") or ServiceAccountConstants.AUTH_URI),
            token_uri=str(store.get("token_uri") or ServiceAccountConstants.TOKEN_URI),
            auth_provider_x509_cert_url=str(
                store.get("auth_provider_x509_cert_url")
                or ServiceAccountConstants.AUTH_PROVIDER_X509_CERT_URL
            ),
            client_x509_cert_url=str(
                store.get("client_x509_cert_url") or ServiceAccountConstants.CLIENT_X509_CERT_URL
            ),
            universe_domain=str(
                store.get("universe_domain") or ServiceAccountConstants.UNIVERSE_DOMAIN
            ),
            gmail_user_name=gmail_user_name,
            file_path=file_path,
        )

    @classmethod
    def from_store(
        cls,
        config_store: Optional[SheetAccountConfig] = None,
        scopes: Sequence[str] = ServiceAccountConstants.SCOPES,
    ) -> "GoogleAuthManager":
        """SheetAccountConfig 저장값으로 GoogleAuthManager 인스턴스를 생성합니다."""
        account_cfg = cls.load_config_from_store(config_store)
        return cls(service_account_config=account_cfg, scopes=scopes)

    @classmethod
    def get_client_from_store(
        cls,
        config_store: Optional[SheetAccountConfig] = None,
        scopes: Sequence[str] = ServiceAccountConstants.SCOPES,
    ) -> gspread.Client:
        """SheetAccountConfig 저장값으로 인증된 gspread 클라이언트를 바로 반환합니다."""
        return cls.from_store(config_store=config_store, scopes=scopes).get_client()

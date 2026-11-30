import base64
import hashlib
from typing import Dict, Any, List, Optional
from cryptography.fernet import Fernet, InvalidToken

DEFAULT_ENC_PREFIX = "enc:"
DEFAULT_SALT_SEED = b"PrintShop.GeneralSettings.INI.v1"
_DEFAULT_FERNET_CACHE: Dict[bytes, Fernet] = {}


def create_fernet(
    secret: str | bytes | None = None,
    salt_seed: bytes = DEFAULT_SALT_SEED,
) -> Fernet:
    """salt_seed 기반으로 Fernet 인스턴스를 생성합니다."""
    effective_salt = salt_seed if salt_seed else DEFAULT_SALT_SEED
    base_material = (
        secret.encode("utf-8")
        if isinstance(secret, str)
        else (secret or b"PrintShopApp.DefaultKey")
    )
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        base_material,
        effective_salt,
        iterations=100_000,
        dklen=32,
    )
    fernet_key = base64.urlsafe_b64encode(derived_key)
    return Fernet(fernet_key)


def get_default_fernet(salt_seed: bytes = DEFAULT_SALT_SEED) -> Fernet:
    """기본 솔트 시드(DEFAULT_SALT_SEED) 기반 Fernet 인스턴스를 반환합니다."""
    effective_salt = salt_seed if salt_seed else DEFAULT_SALT_SEED
    fernet = _DEFAULT_FERNET_CACHE.get(effective_salt)
    if fernet is None:
        fernet = create_fernet(salt_seed=effective_salt)
        _DEFAULT_FERNET_CACHE[effective_salt] = fernet
    return fernet


def is_encrypted_token(value: Optional[str], prefix: str = DEFAULT_ENC_PREFIX) -> bool:
    return isinstance(value, str) and bool(prefix) and value.startswith(prefix)


def encrypt_text(
    plain_text: Optional[str],
    fernet: Optional[Fernet] = None,
    prefix: str = DEFAULT_ENC_PREFIX,
) -> str:
    """문자열을 암호화합니다. 빈 문자열은 암호화하지 않고 그대로 반환합니다."""
    if plain_text is None or str(plain_text) == "":
        return ""
    text = str(plain_text)
    if prefix and text.startswith(prefix):
        return text

    f = fernet or get_default_fernet()
    token = f.encrypt(text.encode("utf-8")).decode("ascii")
    return f"{prefix}{token}"


def try_decrypt_text(
    stored_value: Optional[str],
    fernet: Optional[Fernet] = None,
    prefix: str = DEFAULT_ENC_PREFIX,
) -> tuple[bool, str]:
    """
    반환값: (성공여부, 결과문자열)
    - 빈 문자열: (True, "")
    - prefix 없음: 평문으로 간주하되 호출부에서 마이그레이션 여부 판단 가능하도록 (False, text) 반환
    - prefix 있음 + 복호화 성공: (True, 평문)
    - prefix 있음 + InvalidToken: 암호문 손상 또는 키/솔트 불일치 -> (False, "")
    """
    if stored_value is None or str(stored_value) == "":
        return True, ""

    text = str(stored_value)
    if prefix and not text.startswith(prefix):
        return False, text

    token = text[len(prefix) :] if prefix else text
    f = fernet or get_default_fernet()
    try:
        return True, f.decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return False, ""


def decrypt_text(
    stored_value: Optional[str],
    fernet: Optional[Fernet] = None,
    prefix: str = DEFAULT_ENC_PREFIX,
    allow_plain_fallback: bool = True,
) -> str:
    """기존 호환용 복호화 함수."""
    if stored_value is None or str(stored_value) == "":
        return ""

    text = str(stored_value)
    if prefix and not text.startswith(prefix):
        return text if allow_plain_fallback else ""

    ok, plain = try_decrypt_text(text, fernet=fernet, prefix=prefix)
    return plain if ok else ""

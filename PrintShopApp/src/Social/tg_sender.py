import configparser
import os
import subprocess
import sys
import time
import tkinter as tk
from tkinter import simpledialog


# ==========================================
# 필수 라이브러리 자동 설치 검사 로직
# ==========================================
def ensure_dependencies():
    required_packages = ["requests", "cryptography"]
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            print(f"[자동 설치] 필수 라이브러리 '{package}'가 없습니다. 설치를 진행합니다...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package])
                print(f"[성공] '{package}' 설치가 완료되었습니다.")
            except Exception as e:
                print(f"[오류] '{package}' 자동 설치 실패: {e}")
                print("수동으로 터미널에 `pip install requests cryptography`를 입력해 주세요.")
                sys.exit(1)


# 실행 전 라이브러리 체크 및 자동 설치 수행
ensure_dependencies()

from cryptography.fernet import Fernet
import requests


class TelegramSender:
    def __init__(self, config_path: str = "telegram_config.ini", key_path: str = "secret.key"):
        """
        텔레그램 봇 전송 및 자동 설정 관리 클래스 (라이브러리 자동 설치 포함)
        """
        self.config_path = config_path
        self.key_path = key_path
        self.cipher = None
        self.token = None
        self.chat_id = None
        self.base_url = None

        self._init_cipher_key()
        self.load_or_setup_config()

    def _init_cipher_key(self):
        """비밀키 생성 및 Fernet 사이퍼 초기화"""
        if not os.path.exists(self.key_path):
            key = Fernet.generate_key()
            with open(self.key_path, "wb") as key_file:
                key_file.write(key)
            print(f"[보안] 새로운 암호화 키 파일이 생성되었습니다: {self.key_path}")

        with open(self.key_path, "rb") as key_file:
            key = key_file.read()
        self.cipher = Fernet(key)

    def _encrypt(self, text: str) -> str:
        if not text:
            return ""
        return self.cipher.encrypt(text.encode("utf-8")).decode("utf-8")

    def _decrypt(self, encrypted_text: str) -> str:
        if not encrypted_text:
            return ""
        try:
            return self.cipher.decrypt(encrypted_text.encode("utf-8")).decode("utf-8")
        except Exception as e:
            print(f"[오류] 복호화 실패: {e}")
            return ""

    def save_config(self, token: str, chat_id: str):
        config = configparser.ConfigParser()
        config["TELEGRAM"] = {"bot_token": self._encrypt(token), "chat_id": self._encrypt(chat_id)}
        with open(self.config_path, "w", encoding="utf-8") as f:
            config.write(f)

        self.token = token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        print(f"[성공] 암호화된 토큰 정보가 INI 파일에 저장되었습니다: {self.config_path}")

    def _prompt_token_dialog(self) -> str:
        """GUI 팝업 다이얼로그로 봇 토큰 입력 요청"""
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)

        instruction = (
            "텔레그램 @BotFather에게 발급받은 Bot Token을 입력하세요.\n"
            "(예: 123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ)"
        )
        token = simpledialog.askstring("텔레그램 봇 토큰 설정", instruction)
        root.destroy()
        return token.strip() if token else ""

    def auto_detect_chat_id(self, token: str) -> str:
        """사용자 메시지 전송 유도를 통한 Chat ID 자동 감지"""
        base_url = f"https://api.telegram.org/bot{token}"

        print("\n" + "=" * 60)
        print(" 📢 [텔레그램 봇 연동 안내]")
        print(" 1. 텔레그램 앱에서 생성하신 봇 대화방을 열어주세요.")
        print(" 2. 봇에게 아무 메시지나(예: '시작') 전송해 주세요.")
        print(" 3. 메시지가 감지되면 자동으로 Chat ID를 수집합니다...")
        print("=" * 60 + "\n")

        while True:
            try:
                url = f"{base_url}/getUpdates"
                res = requests.get(url, timeout=5)
                data = res.json()

                if data.get("ok") and data.get("result"):
                    latest = data["result"][-1]
                    if "message" in latest:
                        chat_id = str(latest["message"]["chat"]["id"])
                        print(f"[감지 성공] Chat ID 수집 완료: {chat_id}")
                        return chat_id
                    elif "my_chat_member" in latest:
                        chat_id = str(latest["my_chat_member"]["chat"]["id"])
                        print(f"[감지 성공] 채널/그룹 Chat ID 수집 완료: {chat_id}")
                        return chat_id
            except Exception:
                pass

            time.sleep(1.5)

    def load_or_setup_config(self):
        config = configparser.ConfigParser()

        if os.path.exists(self.config_path):
            try:
                config.read(self.config_path, encoding="utf-8")
                enc_token = config.get("TELEGRAM", "bot_token", fallback="")
                enc_chat_id = config.get("TELEGRAM", "chat_id", fallback="")

                self.token = self._decrypt(enc_token)
                self.chat_id = self._decrypt(enc_chat_id)

                if self.token and self.chat_id:
                    self.base_url = f"https://api.telegram.org/bot{self.token}"
                    print("[로드] INI 파일에서 복호화된 텔레그램 설정을 불러왔습니다.")
                    return
            except Exception as e:
                print(f"[경고] 설정 파일 로드 오류, 재설정을 진행합니다: {e}")

        # 설정이 없을 경우 자동 설정 마법사 구동
        print("[알림] 텔레그램 설정 마법사를 시작합니다.")
        token = self._prompt_token_dialog()

        if not token:
            print("[오류] 봇 토큰이 입력되지 않았습니다.")
            return

        chat_id = self.auto_detect_chat_id(token)

        if chat_id:
            self.save_config(token, chat_id)
            self.send_message(
                "🎉 *[연동 성공]* 텔레그램 봇 자동 설정 및 암호화 저장이 완료되었습니다!"
            )

    def is_configured(self) -> bool:
        return bool(self.token and self.chat_id)

    def send_message(self, text: str) -> bool:
        if not self.is_configured():
            return False
        url = f"{self.base_url}/sendMessage"
        payload = {"chat_id": self.chat_id, "text": text, "parse_mode": "Markdown"}
        try:
            res = requests.post(url, data=payload, timeout=5).json()
            return res.get("ok", False)
        except Exception as e:
            print(f"[오류] 메시지 전송 실패: {e}")
            return False

    def send_photo(self, photo_path: str, caption: str = "") -> bool:
        if not self.is_configured() or not os.path.exists(photo_path):
            return False
        url = f"{self.base_url}/sendPhoto"
        try:
            with open(photo_path, "rb") as f:
                res = requests.post(
                    url,
                    data={"chat_id": self.chat_id, "caption": caption, "parse_mode": "Markdown"},
                    files={"photo": f},
                    timeout=10,
                ).json()
                return res.get("ok", False)
        except Exception as e:
            print(f"[오류] 사진 전송 실패: {e}")
            return False

    def send_document(self, doc_path: str, caption: str = "") -> bool:
        if not self.is_configured() or not os.path.exists(doc_path):
            return False
        url = f"{self.base_url}/sendDocument"
        try:
            with open(doc_path, "rb") as f:
                res = requests.post(
                    url,
                    data={"chat_id": self.chat_id, "caption": caption, "parse_mode": "Markdown"},
                    files={"document": f},
                    timeout=15,
                ).json()
                return res.get("ok", False)
        except Exception as e:
            print(f"[오류] 파일 전송 실패: {e}")
            return False

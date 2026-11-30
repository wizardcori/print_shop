Qt side - FacebookMessengerSender.py
import os
import subprocess
import sys
import requests


def ensure_dependencies():
    try:
        __import__("requests")
    except ImportError:
        print("[자동 설치] 'requests' 라이브러리를 설치합니다...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "requests"])


ensure_dependencies()


class FacebookMessengerSender:
    """
    페이스북 메신저 (Meta Graph API) 전송 클래스
    """
    def __init__(self, page_access_token: str, recipient_psid: str):
        self.token = page_access_token
        self.recipient_psid = recipient_psid
        self.api_url = "https://graph.facebook.com/v18.0/me/messages"

    def _send_request(self, payload: dict, files: dict = None) -> bool:
        params = {"access_token": self.token}
        try:
            if files:
                response = requests.post(self.api_url, params=params, data=payload, files=files, timeout=15)
            else:
                response = requests.post(
                    self.api_url,
                    params=params,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=10
                )

            result = response.json()
            if "error" in result:
                print(f"[오류] 페이스북 메신저 전송 실패: {result['error'].get('message')}")
                return False
            return True
        except Exception as e:
            print(f"[예외 발생] 메신저 통신 중 오류: {e}")
            return False

    def send_message(self, text: str) -> bool:
        payload = {
            "recipient": {"id": self.recipient_psid},
            "message": {"text": text}
        }
        success = self._send_request(payload)
        if success:
            print("[성공] 페이스북 메신저 텍스트 전송 완료")
        return success

    def send_image(self, image_path: str) -> bool:
        if not os.path.exists(image_path):
            print(f"[오류] 이미지 파일을 찾을 수 없습니다: {image_path}")
            return False

        payload = {
            "recipient": f'{{"id": "{self.recipient_psid}"}}',
            "message": f'{{"attachment": {{"type": "image", "payload": {{"is_reusable": true}}}}}}'
        }

        try:
            with open(image_path, "rb") as f:
                files = {"filedata": (os.path.basename(image_path), f)}
                success = self._send_request(payload, files=files)
                if success:
                    print(f"[성공] 이미지 전송 완료: {os.path.basename(image_path)}")
                return success
        except Exception as e:
            print(f"[예외 발생] 이미지 전송 중 오류: {e}")
            return False

    def send_file(self, file_path: str) -> bool:
        if not os.path.exists(file_path):
            print(f"[오류] 파일을 찾을 수 없습니다: {file_path}")
            return False

        payload = {
            "recipient": f'{{"id": "{self.recipient_psid}"}}',
            "message": f'{{"attachment": {{"type": "file", "payload": {{"is_reusable": true}}}}}}'
        }

        try:
            with open(file_path, "rb") as f:
                files = {"filedata": (os.path.basename(file_path), f)}
                success = self._send_request(payload, files=files)
                if success:
                    print(f"[성공] 파일 전송 완료: {os.path.basename(file_path)}")
                return success
        except Exception as e:
            print(f"[예외 발생] 파일 전송 중 오류: {e}")
            return False


Qt side - FacebookSetupWizard (PySide6 / PyQt)
import os
import sys
import subprocess
import requests

from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QInputDialog, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class FacebookSetupWizardQt(QWidget):
    def __init__(self):
        super().__init__()
        self.steps = [
            {"name": "1. 필수 라이브러리 및 환경 검사", "status": "PENDING"},
            {"name": "2. Meta(Facebook) 개발자 계정 확인", "status": "PENDING"},
            {"name": "3. 페이스북 페이지(Page) 생성 확인", "status": "PENDING"},
            {"name": "4. 페이지 액세스 토큰(Page Access Token) 입력", "status": "PENDING"},
            {"name": "5. 수신자 PSID 입력 및 통신 테스트", "status": "PENDING"}
        ]
        self.token = ""
        self.psid = ""

        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("페이스북 메신저 연동 및 진단 마법사 (Qt)")
        self.resize(580, 480)

        layout = QVBoxLayout()

        # Title
        title_label = QLabel("🛠️ Facebook Messenger 연동 진단 마법사")
        title_font = QFont("맑은 고딕", 14)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Line Separator
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line)

        # Steps Layout
        self.step_labels = []
        for step in self.steps:
            lbl = QLabel(f"[ 대기중 ]  {step['name']}")
            lbl.setFont(QFont("맑은 고딕", 10))
            lbl.setStyleSheet("color: gray;")
            layout.addWidget(lbl)
            self.step_labels.append(lbl)

        layout.addStretch()

        # Start Button
        self.btn_start = QPushButton("진단 및 설정 시작")
        self.btn_start.setFont(QFont("맑은 고딕", 11, QFont.Bold))
        self.btn_start.setStyleSheet("""
            QPushButton {
                background-color: #4267B2;
                color: white;
                border-radius: 5px;
                padding: 10px;
            }
            QPushButton:hover {
                background-color: #365899;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        self.btn_start.clicked.connect(self.run_wizard_flow)
        layout.addWidget(self.btn_start)

        self.setLayout(layout)

    def update_step_ui(self, index: int, status: str, detail_msg: str = ""):
        self.steps[index]["status"] = status
        lbl = self.step_labels[index]
        name = self.steps[index]['name']

        if status == "PASS":
            lbl.setText(f"[ PASS ✔ ]  {name} {detail_msg}")
            lbl.setStyleSheet("color: green; font-weight: bold;")
        elif status == "FAIL":
            lbl.setText(f"[ FAIL ❌ ]  {name} {detail_msg}")
            lbl.setStyleSheet("color: red; font-weight: bold;")
        elif status == "RUNNING":
            lbl.setText(f"[ 진행중... ]  {name}")
            lbl.setStyleSheet("color: blue; font-weight: bold;")

        QApplication.processEvents()

    def run_wizard_flow(self):
        self.btn_start.setEnabled(False)

        # 1단계: 환경 검사
        self.update_step_ui(0, "RUNNING")
        try:
            import requests
            self.update_step_ui(0, "PASS")
        except Exception:
            self.update_step_ui(0, "FAIL", "(requests 모듈 오류)")
            self.btn_start.setEnabled(True)
            return

        # 2단계: 개발자 계정 확인
        self.update_step_ui(1, "RUNNING")
        reply = QMessageBox.question(
            self,
            "2단계: Meta 개발자 계정",
            "Meta For Developers (developers.facebook.com)에 로그인하여\n앱(App)이 생성되어 있습니까?\n\n(아니오를 누르면 가이드 웹페이지를 안내합니다)",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )
        if reply == QMessageBox.Yes:
            self.update_step_ui(1, "PASS")
        else:
            self.update_step_ui(1, "FAIL", "(개발자 앱 생성 필요)")
            QMessageBox.information(
                self, "안내",
                "브라우저에서 https://developers.facebook.com 에 접속해 앱을 먼저 생성해 주세요."
            )
            self.btn_start.setEnabled(True)
            return

        # 3단계: 페이스북 페이지 확인
        self.update_step_ui(2, "RUNNING")
        reply_page = QMessageBox.question(
            self,
            "3단계: 페이스북 페이지",
            "메신저 봇과 연동할 '페이스북 비즈니스/팬 페이지'가 준비되어 있나요?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )
        if reply_page == QMessageBox.Yes:
            self.update_step_ui(2, "PASS")
        else:
            self.update_step_ui(2, "FAIL", "(페이스북 페이지 생성 필요)")
            QMessageBox.information(
                self, "안내",
                "페이스북 개인 프로필에서 새 페이지를 먼저 생성해 주세요."
            )
            self.btn_start.setEnabled(True)
            return

        # 4단계: 페이지 액세스 토큰 입력 및 검증
        self.update_step_ui(3, "RUNNING")
        token_input, ok = QInputDialog.getText(
            self,
            "4단계: 액세스 토큰 입력",
            "Meta Graph API 탐색기 등에서 발급받은\n'페이지 액세스 토큰(Page Access Token)'을 입력하세요:"
        )

        if not ok or not token_input.strip():
            self.update_step_ui(3, "FAIL", "(토큰 미입력)")
            self.btn_start.setEnabled(True)
            return

        token_input = token_input.strip()
        test_url = f"https://graph.facebook.com/v18.0/me?access_token={token_input}"
        try:
            res = requests.get(test_url, timeout=5).json()
            if "error" in res:
                err_msg = res['error'].get('message', '')
                self.update_step_ui(3, "FAIL", f"({err_msg})")
                QMessageBox.critical(self, "검증 실패", f"토큰이 유효하지 않습니다.\n에러: {err_msg}")
                self.btn_start.setEnabled(True)
                return
            else:
                self.token = token_input
                page_name = res.get("name", "알 수 없는 페이지")
                self.update_step_ui(3, "PASS", f"(페이지명: {page_name})")
        except Exception as e:
            self.update_step_ui(3, "FAIL", f"(통신 에러: {e})")
            self.btn_start.setEnabled(True)
            return

        # 5단계: 수신자 PSID 입력 및 통신 테스트
        self.update_step_ui(4, "RUNNING")
        psid_input, ok = QInputDialog.getText(
            self,
            "5단계: 수신자 PSID 입력",
            "메시지를 받을 사용자의 '페이지 범위 ID (PSID)'를 입력하세요:\n(사용자가 먼저 페이지에 메시지를 보낸 이력이 있어야 합니다)"
        )

        if not ok or not psid_input.strip():
            self.update_step_ui(4, "FAIL", "(PSID 미입력)")
            self.btn_start.setEnabled(True)
            return

        self.psid = psid_input.strip()
        msg_url = f"https://graph.facebook.com/v18.0/me/messages?access_token={self.token}"
        payload = {
            "recipient": {"id": self.psid},
            "message": {"text": "🤖 [진단 마법사 - Qt] 페이스북 메신저 연동 테스트 메시지입니다!"}
        }

        try:
            res = requests.post(msg_url, json=payload, timeout=5).json()
            if "error" in res:
                err_msg = res['error'].get('message', '')
                self.update_step_ui(4, "FAIL", f"({err_msg})")
                QMessageBox.critical(
                    self, "전송 실패",
                    f"메시지 전송에 실패했습니다.\n에러: {err_msg}\n(사용자가 페이지에 먼저 대화를 걸었는지 확인하세요)"
                )
                self.btn_start.setEnabled(True)
                return
            else:
                self.update_step_ui(4, "PASS", "(테스트 메시지 전송 성공!)")
                QMessageBox.information(self, "성공", "모든 연동 단계가 성공적으로 완료되었습니다!")
                self.btn_start.setText("연동 완료됨")
                self.btn_start.setStyleSheet("background-color: green; color: white; padding: 10px; font-weight: bold;")
        except Exception as e:
            self.update_step_ui(4, "FAIL", f"(통신 에러: {e})")
            self.btn_start.setEnabled(True)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    wizard = FacebookSetupWizardQt()
    wizard.show()
    sys.exit(app.exec())


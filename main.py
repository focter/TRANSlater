import sys
import pytesseract
from PIL import Image
import requests
import hashlib
import time
from PyQt5.QtWidgets import QApplication, QWidget, QLabel, QPushButton, QVBoxLayout
from PyQt5.QtCore import Qt, QRect, QPoint, QSize, QTimer
from PyQt5.QtGui import QPainter, QColor, QGuiApplication, QPixmap
import keyboard

pytesseract.pytesseract.tesseract_cmd = r"C:\Users\TJFOSH\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"

# 支持的 OCR 语言
ocr_langs = ["eng", "chi_sim", "jpn", "fra", "deu"]

# OCR 语言组合
ocr_lang_str = "+".join(ocr_langs)

# Google语言代码 → OCR语言代码映射（只允许这几种）
google2ocr = {
    "en": "eng",
    "zh-cn": "chi_sim",
    "ja": "jpn",
    "fr": "fra",
    "de": "deu"
}

# 百度翻译API配置 - 请替换为您自己的APP ID和密钥
BAIDU_APP_ID = "20250203002264712"
BAIDU_SECRET_KEY = "exRglAbOHJhZBWaoPTSK"

# 百度语言代码 → 中文显示名
lang_name_map = {
    "zh": "简体中文",
    "en": "英文",
    "ja": "日文",
    "fr": "法文",
    "de": "德文"
}

# OCR语言代码 → 百度翻译语言代码映射
ocr2baidu = {
    "eng": "en",
    "chi_sim": "zh",
    "jpn": "ja",
    "fra": "fr",
    "deu": "de"
}

# 百度翻译函数
def baidu_translate(text, from_lang='auto', to_lang='zh'):
    """
    使用百度翻译API进行翻译
    :param text: 要翻译的文本
    :param from_lang: 源语言，默认为自动检测
    :param to_lang: 目标语言，默认为中文
    :return: (翻译结果, 检测到的语言)
    """
    if not BAIDU_APP_ID or not BAIDU_SECRET_KEY:
        return "⚠️ 请配置百度翻译API的APP ID和密钥", "无"

    url = 'https://fanyi-api.baidu.com/api/trans/vip/translate'
    salt = str(time.time())[:10]
    sign = hashlib.md5((BAIDU_APP_ID + text + salt + BAIDU_SECRET_KEY).encode()).hexdigest()

    params = {
        'q': text,
        'from': from_lang,
        'to': to_lang,
        'appid': BAIDU_APP_ID,
        'salt': salt,
        'sign': sign
    }

    try:
        response = requests.get(url, params=params)
        result = response.json()

        if 'error_code' in result:
            return f"⚠️ 翻译出错: {result.get('error_msg', '未知错误')}", "无"

        detected_lang = result.get('from', 'auto')
        translated = ''.join([item['dst'] for item in result.get('trans_result', [])])
        return translated, detected_lang
    except Exception as e:
        return f"⚠️ 翻译请求失败: {str(e)}", "无"

class SnippingWidget(QWidget):
    def __init__(self, background):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setWindowOpacity(1)
        self.setGeometry(QGuiApplication.primaryScreen().geometry())
        self.setMouseTracking(True)

        self.background = background
        self.origin = QPoint()
        self.selection_rect = QRect()
        self.snipping = False
        self.activated = False
        self.popup = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.origin = event.pos()
            self.selection_rect = QRect(self.origin, QSize())
            self.snipping = True
            self.activated = True
            self.update()

    def mouseMoveEvent(self, event):
        if self.snipping:
            self.selection_rect = QRect(self.origin, event.pos()).normalized()
            self.update()

    def mouseReleaseEvent(self, event):
        if self.snipping:
            self.snipping = False
            self.hide()
            self.capture_and_translate(self.selection_rect)

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.background:
            painter.drawPixmap(0, 0, self.background)
        if self.snipping and not self.selection_rect.isNull():
            painter.setBrush(QColor(0, 0, 0, 100))
            painter.setPen(Qt.NoPen)
            painter.drawRect(self.selection_rect)
            painter.setPen(QColor(255, 255, 255, 180))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(self.selection_rect)

    def capture_and_translate(self, rect):
        screenshot = self.background.copy(rect)
        screenshot.save("screenshot.png", "png")

        img = Image.open("screenshot.png")
        text = pytesseract.image_to_string(img, lang=ocr_lang_str).strip()

        if not text:
            translated = "⚠️ 未识别到文本"
            detected_lang = "无"
        else:
            translated, detected_lang = baidu_translate(text, to_lang='zh')

        self.popup = TranslationPopup(text, translated, detected_lang)
        self.popup.show()


class TranslationPopup(QWidget):
    def __init__(self, original_text, translated_text, detected_lang):
        super().__init__()
        self.setWindowTitle("翻译结果")
        self.resize(400, 200)
        screen_geometry = QGuiApplication.primaryScreen().geometry()
        self.move(screen_geometry.width() - 420, screen_geometry.height() - 240)

        layout = QVBoxLayout()
        layout.setContentsMargins(20, 10, 20, 10)
        layout.setSpacing(10)

        lang_display = lang_name_map.get(detected_lang, detected_lang)

        original_label = QLabel(f"<b>原文（{lang_display}）：</b>\n{original_text}")
        translated_label = QLabel(f"<b>翻译（中文）：</b>\n{translated_text}")
        original_label.setWordWrap(True)
        translated_label.setWordWrap(True)

        layout.addWidget(original_label)
        layout.addWidget(translated_label)

        copy_btn = QPushButton("复制翻译")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(translated_text))
        layout.addWidget(copy_btn)

        self.setLayout(layout)


class HintWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("截图翻译助手")
        self.setFixedSize(320, 90)
        self.setWindowFlags(Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        screen_geometry = QGuiApplication.primaryScreen().geometry()
        self.move(screen_geometry.width() - 340, screen_geometry.height() - 140)

        label = QLabel("✅ 已启动\n👉 按 Ctrl + Alt 截图翻译\n🌐 自动识别语言 → 中文")
        label.setStyleSheet("color: white; background-color: rgba(0, 0, 0, 180); padding: 10px;")
        layout = QVBoxLayout()
        layout.addWidget(label)
        self.setLayout(layout)


if __name__ == "__main__":
    import ctypes
    ctypes.windll.user32.SetProcessDPIAware()
    app = QApplication(sys.argv)

    active_snipper = None
    hint = HintWindow()
    hint.show()

    def check_keys():
        global active_snipper
        if keyboard.is_pressed('ctrl') and keyboard.is_pressed('alt'):
            if active_snipper is None or not active_snipper.isVisible():
                hint.hide()

                if active_snipper and active_snipper.popup:
                    active_snipper.popup.close()
                    active_snipper.popup = None

                background = QGuiApplication.primaryScreen().grabWindow(0)
                active_snipper = SnippingWidget(background)
                active_snipper.showFullScreen()

    timer = QTimer()
    timer.timeout.connect(check_keys)
    timer.start(200)

    sys.exit(app.exec_())

import os
import sys
import ctypes
import json
import subprocess
import webbrowser
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QLabel, QPushButton, QGraphicsEffect, QStackedWidget, QLineEdit, 
    QTextEdit, QFileDialog, QMessageBox, QScrollArea, QSystemTrayIcon, QMenu
)
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt6.QtGui import QFont, QColor, QIcon, QAction
import winreg

def get_resource_path(relative_path):
    """ Возвращает абсолютный путь к ресурсу, учитывая сборку PyInstaller """
    if getattr(sys, 'frozen', False):
        # Путь внутри временной папки запущенного .exe
        base_path = sys._MEIPASS
    else:
        # Путь при обычном запуске .py скрипта
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

# --- НАСТРОЙКИ ПУТЕЙ, ВКЛАДОК И ИКОНКИ ---
APP_ICON = get_resource_path("logo.ico")
MUSIC_PLAYER_PATH = r"D:\Music\main.py"
GITHUB_LNK = r"C:\Users\Николай\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Веб-приложения Firefox\GitHub.lnk"
HAPP_EXE = r"A:\Happ\Happ.exe"
CONFIG_FILE = "vibes_config.json"

VS_CODE_PATH = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Programs\Microsoft VS Code\Code.exe")

STUDY_URLS = [
    "https://bio-oge.sdamgia.ru/",
    "https://fipi.ru/oge/otkrytyy-bank-zadaniy-oge",
    "https://vkvideo.ru/"  # Обновлённый прямой домен ВК Видео
]

def set_autostart(vibe_on=True):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    app_name = "QuorVibeSystem"
    if getattr(sys, 'frozen', False):
        v_path = sys.executable
    else:
        v_path = f'"{sys.executable}" "{os.path.abspath(__file__)}"'
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        if vibe_on:
            winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, v_path)
        else:
            try:
                winreg.DeleteValue(key, app_name)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception as e:
        print(f"Ошибка настройки автозагрузки: {e}")

def enable_blur(window_id):
    try:
        hwnd = int(window_id)
        accent = ctypes.c_int(3)  # Acrylic эффект матового стекла
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(accent), ctypes.sizeof(accent))
        dark_mode = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_mode), ctypes.sizeof(dark_mode))
    except Exception:
        pass

def close_window_by_title(title_text):
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, title_text)
        if hwnd:
            ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
    except Exception:
        pass


class SmoothScaleEffect(QGraphicsEffect):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._scale = 1.0

    @pyqtProperty(float)
    def scale_factor(self): return self._scale

    @scale_factor.setter
    def scale_factor(self, value):
        self._scale = value
        self.update()

    def draw(self, painter):
        pixmap, offset = self.sourcePixmap(Qt.CoordinateSystem.LogicalCoordinates)
        if pixmap.isNull(): return
        painter.save()
        cx = offset.x() + pixmap.width() / 2
        cy = offset.y() + pixmap.height() / 2
        painter.translate(cx, cy)
        painter.scale(self._scale, self._scale)
        painter.translate(-cx, -cy)
        painter.drawPixmap(offset, pixmap)
        painter.restore()


class QuorVibeSystem(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("QuorVibe — Workspace Controller")
        self.setGeometry(150, 150, 1050, 650)
        self.setMinimumSize(980, 600)
        
        # Установка логотипа главного окна
        if os.path.exists(APP_ICON):
            self.setWindowIcon(QIcon(APP_ICON))
        
        self.custom_vibes = {}
        self.load_custom_vibes()
        set_autostart(True)  # Включаем автоматический контроль автозапуска
        
        self.setup_styles()
        self.init_ui()
        self.setup_tray()
        self.setup_animations()
        self.refresh_vibes_list()

    def showEvent(self, event):
        enable_blur(self.winId())
        super().showEvent(event)

    def closeEvent(self, event):
        """ Сворачиваем в трей вместо закрытия процесса """
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            icon = QIcon(APP_ICON) if os.path.exists(APP_ICON) else QApplication.style().standardIcon(QApplication.style().StandardPixmap.SP_ComputerIcon)
            self.tray_icon.showMessage(
                "QuorVibe",
                "Приложение свернуто в трей и контролирует систему.",
                icon,
                2000
            )
            event.ignore()
        else:
            event.accept()

    def setup_styles(self):
        self.style_dark = """
            QMainWindow { background-color: rgba(10, 10, 14, 0.82); }
            QLabel { color: #ffffff; font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif; }
            QWidget#sidebar { background-color: rgba(5, 5, 8, 0.45); border-right: 1px solid rgba(255, 255, 255, 0.04); }
            QScrollArea { background: transparent; border: none; }
            QWidget#scroll_content { background: transparent; }
            
            QPushButton#vibe_btn {
                background-color: rgba(255, 255, 255, 0.02); color: #e2e2e9;
                border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 16px;
                padding: 20px; font-size: 14px; font-weight: 500; text-align: left;
            }
            QPushButton#vibe_btn:hover {
                background-color: rgba(0, 122, 255, 0.06); border: 1px solid rgba(0, 122, 255, 0.25); color: #ffffff;
            }
            QPushButton#vibe_btn:pressed { background-color: rgba(0, 122, 255, 0.12); }
            
            QPushButton#nav_btn {
                background-color: transparent; color: #a1a1aa; border: none;
                text-align: left; padding-left: 18px; font-size: 14px; min-height: 44px; border-radius: 12px;
            }
            QPushButton#nav_btn:hover { background-color: rgba(255, 255, 255, 0.04); color: #ffffff; }
            
            QPushButton#nav_btn_active {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(0, 122, 255, 0.2), stop:1 rgba(0, 122, 255, 0.03));
                color: #0084ff; border-left: 3px solid #007aff;
                text-align: left; padding-left: 15px; font-size: 14px; min-height: 44px; 
                border-top-right-radius: 12px; border-bottom-right-radius: 12px; font-weight: 600;
            }
            
            QLineEdit, QTextEdit {
                background-color: rgba(0, 0, 0, 0.3); border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 12px; color: #f3f3f3; padding: 12px; font-size: 14px;
            }
            QLineEdit:focus, QTextEdit:focus { border: 1px solid #007aff; background-color: rgba(0, 0, 0, 0.5); }
            QPushButton#action_success {
                background: #1db954; color: white; border: none; border-radius: 12px; font-weight: bold; font-size: 14px; min-height: 44px;
            }
            QPushButton#action_success:hover { background: #1ed760; }
            QPushButton#browse_btn {
                background-color: rgba(255,255,255,0.05); color: white; border: 1px solid rgba(255,255,255,0.1); border-radius: 12px; padding: 0 15px; min-height: 44px;
            }
            QScrollBar:vertical { border: none; background: transparent; width: 6px; margin: 0; }
            QScrollBar::handle:vertical { background: rgba(255, 255, 255, 0.15); border-radius: 3px; min-height: 30px; }
            QScrollBar::handle:vertical:hover { background: rgba(255, 255, 255, 0.3); }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { border: none; background: transparent; }
        """
        self.setStyleSheet(self.style_dark)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(250)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(20, 45, 20, 45)
        side_layout.setSpacing(12)
        
        self.logo = QLabel("QuorVibe")
        self.logo.setFont(QFont("Segoe UI Variable", 26, QFont.Weight.Bold))
        self.logo_effect = SmoothScaleEffect(self.logo)
        self.logo.setGraphicsEffect(self.logo_effect)
        side_layout.addWidget(self.logo, alignment=Qt.AlignmentFlag.AlignTop)
        side_layout.addSpacing(30)
        
        self.btn_nav_presets = QPushButton("✨  Мои Вайбы")
        self.btn_nav_presets.setObjectName("nav_btn_active")
        self.btn_nav_presets.clicked.connect(lambda: self.switch_page(0))
        side_layout.addWidget(self.btn_nav_presets)

        self.btn_nav_constructor = QPushButton("➕  Создать Вайб")
        self.btn_nav_constructor.setObjectName("nav_btn")
        self.btn_nav_constructor.clicked.connect(lambda: self.switch_page(1))
        side_layout.addWidget(self.btn_nav_constructor)
        
        side_layout.addStretch()
        
        self.status_lbl = QLabel("🟢 Системы активны")
        self.status_lbl.setStyleSheet("color: #1db954; font-weight: 600; font-size: 13px; padding-left: 5px;")
        side_layout.addWidget(self.status_lbl)
        main_layout.addWidget(sidebar)

        self.pages = QStackedWidget()
        
        page_list = QWidget()
        list_layout = QVBoxLayout(page_list)
        list_layout.setContentsMargins(45, 45, 45, 45)
        
        page_title = QLabel("Контроль окружения:")
        page_title.setFont(QFont("Segoe UI Variable", 16, QFont.Weight.DemiBold))
        page_title.setStyleSheet("color: #8a8a93; margin-bottom: 10px;")
        list_layout.addWidget(page_title)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        
        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("scroll_content")
        self.vibes_container = QVBoxLayout(self.scroll_content)
        self.vibes_container.setSpacing(16)
        self.vibes_container.setContentsMargins(0, 0, 12, 0)
        
        scroll.setWidget(self.scroll_content)
        list_layout.addWidget(scroll)
        self.pages.addWidget(page_list)

        page_create = QWidget()
        create_layout = QVBoxLayout(page_create)
        create_layout.setContentsMargins(45, 45, 45, 45)
        create_layout.setSpacing(16)
        
        create_title = QLabel("🆕 Новый кастомный пресет")
        create_title.setFont(QFont("Segoe UI Variable", 22, QFont.Weight.Bold))
        create_layout.addWidget(create_title)
        
        create_layout.addWidget(QLabel("Укажи имя вайба:"))
        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText("Например: Кинотеатр, Проектирование...")
        create_layout.addWidget(self.input_name)
        
        create_layout.addWidget(QLabel("Ссылки для открытия в браузере (каждая с новой строки):"))
        self.input_urls = QTextEdit()
        self.input_urls.setPlaceholderText("https://github.comnhttps://vk.com")
        create_layout.addWidget(self.input_urls)
        
        create_layout.addWidget(QLabel("Запуск локального приложения (.exe или ярлык .lnk):"))
        path_field_layout = QHBoxLayout()
        self.input_apps = QLineEdit()
        self.input_apps.setPlaceholderText("Выбери исполняемый файл...")
        btn_browse = QPushButton("📁 Обзор")
        btn_browse.setObjectName("browse_btn")
        btn_browse.clicked.connect(self.browse_app_path)
        path_field_layout.addWidget(self.input_apps, 1)
        path_field_layout.addWidget(btn_browse)
        create_layout.addLayout(path_field_layout)
        
        self.btn_toggle_player_opt = QPushButton("🎵 Запускать плеер QuorMusic вместе с этим режимом: ДА")
        self.btn_toggle_player_opt.setProperty("active", True)
        self.btn_toggle_player_opt.clicked.connect(self.toggle_player_option)
        self.btn_toggle_player_opt.setStyleSheet("text-align: left; background: rgba(255,255,255,0.03); padding: 12px; border: 1px solid rgba(255,255,255,0.05); border-radius: 10px; color: #d1d1d6;")
        create_layout.addWidget(self.btn_toggle_player_opt)
        
        create_layout.addSpacing(10)
        btn_save_vibe = QPushButton("💾 Собрать пресет окружения")
        btn_save_vibe.setObjectName("action_success")
        btn_save_vibe.clicked.connect(self.save_new_custom_vibe)
        create_layout.addWidget(btn_save_vibe)
        
        create_layout.addStretch()
        self.pages.addWidget(page_create)

        main_layout.addWidget(self.pages, 1)

    def setup_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        
        # Подгружаем нашу иконку в системный трей
        if os.path.exists(APP_ICON):
            self.tray_icon.setIcon(QIcon(APP_ICON))
        else:
            self.tray_icon.setIcon(QApplication.style().standardIcon(QApplication.style().StandardPixmap.SP_ComputerIcon))
            
        self.tray_icon.setToolTip("QuorVibe — Контроллер вайбов")
        
        tray_menu = QMenu()
        tray_menu.setStyleSheet("""
            QMenu { background-color: #121216; color: white; border: 1px solid rgba(255,255,255,0.1); border-radius: 8px; padding: 5px; }
            QMenu::item { padding: 8px 25px; border-radius: 4px; }
            QMenu::item:selected { background-color: rgba(0, 122, 255, 0.2); color: #0084ff; }
        """)
        
        show_action = QAction("🎒 Открыть QuorVibe", self)
        show_action.triggered.connect(self.show_normal_window)
        
        quit_action = QAction("❌ Полный выход", self)
        quit_action.triggered.connect(self.force_exit_app)
        
        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_icon_activated)
        self.tray_icon.show()

    def on_tray_icon_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_normal_window()

    def show_normal_window(self):
        self.show()
        self.activateWindow()
        self.raise_()

    def force_exit_app(self):
        self.tray_icon.hide()
        QApplication.quit()
        sys.exit(0)

    def setup_animations(self):
        self.color_timer = QTimer(self)
        self.color_timer.timeout.connect(self.animate_logo_color)
        self.color_timer.start(50)
        self.color_step = 0

        self.anim = QPropertyAnimation(self.logo_effect, b"scale_factor")
        self.anim.setDuration(2600)
        self.anim.setStartValue(1.0)
        self.anim.setKeyValueAt(0.5, 1.04)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.anim.setLoopCount(-1)
        self.anim.start()

    def animate_logo_color(self):
        self.color_step = (self.color_step + 2) % 360
        g = int(140 + 115 * (self.color_step / 360))
        b = int(210 + 45 * (abs(180 - self.color_step) / 180))
        self.logo.setStyleSheet(f"color: rgb(0, {g}, {b}); font-weight: bold; letter-spacing: 1px;")

    def switch_page(self, index):
        self.pages.setCurrentIndex(index)
        self.btn_nav_presets.setObjectName("nav_btn_active" if index == 0 else "nav_btn")
        self.btn_nav_constructor.setObjectName("nav_btn_active" if index == 1 else "nav_btn")
        self.btn_nav_presets.setStyle(self.btn_nav_presets.style())
        self.btn_nav_constructor.setStyle(self.btn_nav_constructor.style())

    def toggle_player_option(self):
        is_active = self.btn_toggle_player_opt.property("active")
        new_state = not is_active
        self.btn_toggle_player_opt.setProperty("active", new_state)
        self.btn_toggle_player_opt.setText(f"🎵 Запускать плеер QuorMusic вместе с этим режимом: {'ДА' if new_state else 'НЕТ'}")

    def browse_app_path(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Выбрать программу / ярлык", "", "Executables & Shortcuts (*.exe *.lnk);;All Files (*)")
        if file_path: self.input_apps.setText(file_path)

    def load_custom_vibes(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f: self.custom_vibes = json.load(f)
            except Exception: self.custom_vibes = {}

    def save_custom_vibes_to_disk(self):
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f: json.dump(self.custom_vibes, f, ensure_ascii=False, indent=4)
        except Exception as e: QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить конфигурацию: {e}")

    def save_new_custom_vibe(self):
        name = self.input_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Внимание", "Имя вайба не должно быть пустым!")
            return
        raw_urls = self.input_urls.toPlainText().replace(",", "\n").split("\n")
        urls = [url.strip() for url in raw_urls if url.strip()]
        app_path = self.input_apps.text().strip()
        apps = [app_path] if app_path else []
        include_player = self.btn_toggle_player_opt.property("active")
        self.custom_vibes[name] = {"urls": urls, "apps": apps, "include_player": include_player}
        self.save_custom_vibes_to_disk()
        self.refresh_vibes_list()
        self.input_name.clear()
        self.input_urls.clear()
        self.input_apps.clear()
        self.switch_page(0)

    def refresh_vibes_list(self):
        while self.vibes_container.count():
            item = self.vibes_container.takeAt(0)
            if item.widget(): item.widget().deleteLater()
                
        btn_study = QPushButton("🎒  Режим «Учёба» (Подготовка к ОГЭ)\n↳ Вкладки: Решу ОГЭ, ФИПИ, ВК Видео + Наш Плеер. Глушит Discord/Steam.")
        btn_study.setObjectName("vibe_btn")
        btn_study.clicked.connect(self.activate_study_vibe)
        self.vibes_container.addWidget(btn_study)

        btn_code = QPushButton("💻  Режим «Кодинг & Разработка»\n↳ Вкладка Google, Firefox GitHub App, Telegram, VS Code + Наш Плеер.")
        btn_code.setObjectName("vibe_btn")
        btn_code.clicked.connect(self.activate_code_vibe)
        self.vibes_container.addWidget(btn_code)

        btn_gaming = QPushButton("🎮  Режим «Отдых & YouTube»\n↳ Открывает Telegram, лаунчер Happ, вкладку YouTube. Закрывает плеер и VS Code.")
        btn_gaming.setObjectName("vibe_btn")
        btn_gaming.clicked.connect(self.activate_gaming_vibe)
        self.vibes_container.addWidget(btn_gaming)

        if self.custom_vibes:
            lbl_divider = QLabel("⚙️ Твои кастомные пресеты:")
            lbl_divider.setStyleSheet("color: #636366; font-size: 13px; font-weight: 600; margin-top: 20px; margin-bottom: 5px; padding-left: 5px;")
            self.vibes_container.addWidget(lbl_divider)
            
            for v_name, v_data in self.custom_vibes.items():
                widget_vibe = QWidget()
                h_box = QHBoxLayout(widget_vibe)
                h_box.setContentsMargins(0,0,0,0)
                h_box.setSpacing(10)
                
                btn_custom = QPushButton(f"✨  {v_name}\n↳ Запуск вкладок: {len(v_data['urls'])}, программ: {len(v_data['apps'])}")
                btn_custom.setObjectName("vibe_btn")
                btn_custom.clicked.connect(lambda checked, name=v_name, data=v_data: self.activate_custom_vibe(name, data))
                
                btn_delete = QPushButton("🗑")
                btn_delete.setFixedSize(58, 58)
                btn_delete.setStyleSheet("QPushButton { background: rgba(255, 69, 58, 0.08); color: #ff453a; border: 1px solid rgba(255, 69, 58, 0.15); border-radius: 16px; font-size: 16px; } QPushButton:hover { background: rgba(255, 69, 58, 0.18); border: 1px solid rgba(255, 69, 58, 0.4); color: white; }")
                btn_delete.clicked.connect(lambda checked, name=v_name: self.delete_custom_vibe(name))
                
                h_box.addWidget(btn_custom, 1)
                h_box.addWidget(btn_delete)
                self.vibes_container.addWidget(widget_vibe)
                
        self.vibes_container.addStretch()

    def close_process(self, process_name):
        try: subprocess.run(["taskkill", "/f", "/im", process_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception: pass

    def run_program(self, path):
        try: subprocess.Popen(path, shell=True)
        except Exception as e: print(f"Не удалось открыть {path}: {e}")

    def start_quor_music(self):
        if os.path.exists(MUSIC_PLAYER_PATH): subprocess.Popen([sys.executable, MUSIC_PLAYER_PATH], shell=True)

    def activate_study_vibe(self):
        self.status_lbl.setText("🎒 Вайб: Учёба")
        self.status_lbl.setStyleSheet("color: #ff9f0a; font-weight: bold;")
        self.close_process("Discord.exe")
        self.close_process("steam.exe")
        for url in STUDY_URLS: webbrowser.open(url)
        self.start_quor_music()

    def activate_code_vibe(self):
        self.status_lbl.setText("💻 Вайб: Кодинг")
        self.status_lbl.setStyleSheet("color: #007aff; font-weight: bold;")
        webbrowser.open("https://google.com")
        self.run_program(f'"{GITHUB_LNK}"')
        self.run_program("telegram.exe")
        if os.path.exists(VS_CODE_PATH): self.run_program(f'"{VS_CODE_PATH}"')
        else: self.run_program("code")
        self.start_quor_music()

    def activate_gaming_vibe(self):
        self.status_lbl.setText("🎮 Вайб: Отдых")
        self.status_lbl.setStyleSheet("color: #ff453a; font-weight: bold;")
        self.close_process("code.exe")
        close_window_by_title("QuorMusic — Evolution")
        self.run_program("telegram.exe")
        self.run_program(f'"{HAPP_EXE}"')
        webbrowser.open("https://youtube.com")

    def activate_custom_vibe(self, name, data):
        self.status_lbl.setText(f"✨ Вайб: {name}")
        self.status_lbl.setStyleSheet("color: #007aff; font-weight: bold;")
        for url in data.get("urls", []): webbrowser.open(url)
        for app in data.get("apps", []): self.run_program(f'"{app}"')
        if data.get("include_player", False): self.start_quor_music()
        else: close_window_by_title("QuorMusic — Evolution")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    vibe_system = QuorVibeSystem()
    vibe_system.show()
    sys.exit(app.exec())
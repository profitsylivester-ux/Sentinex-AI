"""Dark, restrained blue/cyan theme."""

BG = "#0A0F17"
PANEL = "#101826"
PANEL_2 = "#142033"
BORDER = "#1E2E47"
TEXT = "#D6E2F0"
MUTED = "#7F93AD"
CYAN = "#22D3EE"
BLUE = "#3B82F6"
OK = "#34D399"
WARN = "#FBBF24"
DANGER = "#EF4444"

QSS = f"""
* {{ font-family: 'Segoe UI'; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QFrame#panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#title {{ font-size: 18pt; font-weight: 600; letter-spacing: 6px; color: {CYAN}; }}
QLabel#subtitle {{ color: {MUTED}; font-size: 9pt; letter-spacing: 1px; }}
QLabel#panelTitle {{ color: {CYAN}; font-size: 9pt; font-weight: 600; letter-spacing: 2px; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#pill {{ border-radius: 10px; padding: 3px 10px; background: {PANEL_2}; border: 1px solid {BORDER}; }}
QPushButton {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {CYAN}; }}
QPushButton:disabled {{ color: {MUTED}; }}
QPushButton#primary {{ background: #0E3A4A; border-color: {CYAN}; }}
QPushButton#estop {{ background: #3A0E12; border: 1px solid {DANGER}; color: #FFD7D7; font-weight: 700; letter-spacing: 1px; }}
QPushButton#estop:hover {{ background: #5A1218; }}
QPushButton#approve {{ border-color: {OK}; }}
QPushButton#deny {{ border-color: {DANGER}; }}
QLineEdit, QComboBox, QTimeEdit {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px; }}
QLineEdit:focus {{ border-color: {CYAN}; }}
QListWidget, QTextEdit, QPlainTextEdit {{ background: transparent; border: none; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 6px 12px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {CYAN}; border-bottom: 2px solid {CYAN}; }}
QProgressBar {{ background: {PANEL_2}; border: none; border-radius: 4px; height: 8px; text-align: center; font-size: 1pt; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {BLUE}, stop:1 {CYAN}); border-radius: 4px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; }}
"""

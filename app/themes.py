def get_stylesheet(mode: str = "dark") -> str:
    if mode == "light":
        bg_root = "#F3F4F6"       # Area konten utama
        bg_surface = "#FFFFFF"    # Sidebar / panel utama
        bg_card = "#F9FAFB"       # Card / GroupBox / Modal
        bg_hover = "#E5E7EB"      # Hover state
        border = "#D1D5DB"
        text_primary = "#111827"
        text_secondary = "#4B5563"
        sec_btn_bg = "#E5E7EB"
        sec_btn_hover = "#D1D5DB"
        sec_btn_text = "#111827"
        scroll_bg = "#E5E7EB"
    else:
        bg_root = "#0B0D10"       # Area konten utama
        bg_surface = "#12151B"    # Sidebar / panel utama
        bg_card = "#181C24"       # Card / GroupBox / Modal
        bg_hover = "#222833"      # Hover state
        border = "#2A303C"
        text_primary = "#F3F4F6"
        text_secondary = "#9CA3AF"
        sec_btn_bg = "#252B36"
        sec_btn_hover = "#313947"
        sec_btn_text = "#F3F4F6"
        scroll_bg = "#181C24"

    return f"""
    QMainWindow, QDialog {{
        background-color: {bg_root};
        color: {text_primary};
        font-family: "Segoe UI", sans-serif;
        font-size: 13px;
    }}
    QWidget {{
        color: {text_primary};
        font-family: "Segoe UI", sans-serif;
        font-size: 13px;
    }}
    QWidget#topBar, QWidget#sidebarPanel {{
        background-color: {bg_surface};
        border-radius: 10px;
    }}
    QGroupBox {{
        background-color: {bg_card};
        border: 1px solid {border};
        border-radius: 10px;
        margin-top: 10px;
        padding: 14px 10px 10px 10px;
        font-weight: 600;
        color: {text_secondary};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        color: {text_secondary};
    }}
    QLabel#titleLabel {{
        font-size: 16px;
        font-weight: 700;
        color: {text_primary};
    }}
    QLabel#mutedLabel {{
        color: {text_secondary};
        font-size: 12px;
    }}
    QPushButton, QToolButton {{
        background-color: #2563EB;
        color: #FFFFFF;
        border: none;
        border-radius: 7px;
        padding: 8px 14px;
        font-weight: 600;
    }}
    QPushButton:hover, QToolButton:hover {{
        background-color: #1D4ED8;
    }}
    QPushButton:disabled, QToolButton:disabled {{
        background-color: {bg_hover};
        color: {text_secondary};
    }}
    QPushButton#secondaryBtn, QToolButton#secondaryBtn {{
        background-color: {sec_btn_bg};
        color: {sec_btn_text};
    }}
    QPushButton#secondaryBtn:hover, QToolButton#secondaryBtn:hover {{
        background-color: {sec_btn_hover};
    }}
    QPushButton#successBtn {{
        background-color: #16A34A;
        color: #FFFFFF;
    }}
    QPushButton#successBtn:hover {{
        background-color: #15803D;
    }}
    QPushButton#warningBtn {{
        background-color: #D97706;
        color: #FFFFFF;
    }}
    QPushButton#warningBtn:hover {{
        background-color: #B45309;
    }}
    QPushButton#dangerBtn {{
        background-color: #DC2626;
        color: #FFFFFF;
    }}
    QPushButton#dangerBtn:hover {{
        background-color: #B91C1C;
    }}
    QComboBox, QSpinBox, QTimeEdit, QListWidget, QTableWidget, QLineEdit {{
        background-color: {bg_surface};
        border: 1px solid {border};
        border-radius: 6px;
        padding: 5px 8px;
        color: {text_primary};
    }}
    QListWidget::item:hover, QTableWidget::item:hover {{
        background-color: {bg_hover};
    }}
    QListWidget::item:selected, QTableWidget::item:selected {{
        background-color: #2563EB;
        color: #FFFFFF;
    }}
    QHeaderView::section {{
        background-color: {bg_card};
        color: {text_secondary};
        border: none;
        border-bottom: 1px solid {border};
        padding: 6px;
        font-weight: 600;
    }}
    QMenu {{
        background-color: {bg_card};
        border: 1px solid {border};
        border-radius: 6px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 7px 16px;
        border-radius: 4px;
        color: {text_primary};
    }}
    QMenu::item:selected {{
        background-color: #2563EB;
        color: #FFFFFF;
    }}
    QProgressBar {{
        border: 1px solid {border};
        border-radius: 6px;
        text-align: center;
        background-color: {bg_card};
        color: {text_primary};
        height: 18px;
    }}
    QProgressBar::chunk {{
        background-color: #16A34A;
        border-radius: 5px;
    }}
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}
    QScrollBar:vertical {{
        background: {scroll_bg};
        width: 8px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical {{
        background: {border};
        border-radius: 4px;
    }}
    """

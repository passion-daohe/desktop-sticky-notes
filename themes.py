from typing import Dict

THEMES: Dict[str, Dict[str, str]] = {
    "warm_paper": {
        "name": "暖纸便签",
        "bg": "#FFFDF5",
        "header_bg": "#FBF3D5",
        "card_bg": "#FFFFFF",
        "card_hover": "#FFF9E6",
        "card_border": "#EFE3BE",
        "border": "#E6D7A8",
        "text": "#2D2A24",
        "text_muted": "#8A8170",
        "text_done": "#B0A899",
        "accent": "#D97706",
        "accent_hover": "#B45309",
        "accent_soft": "#FEF3C7",
        "accent_text": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "input_border": "#E5D5A5",
        "tag_daily_bg": "#FEF3C7",
        "tag_daily_fg": "#B45309",
        "tag_once_bg": "#F3F4F6",
        "tag_once_fg": "#6B7280",
        "danger": "#DC2626",
        "progress_bg": "#F3E8C8",
        "progress_fg": "#D97706",
        "scrollbar": "#DECFA1",
    },
    "midnight_slate": {
        "name": "暗夜磨砂",
        "bg": "#181B22",
        "header_bg": "#20242E",
        "card_bg": "#222733",
        "card_hover": "#2A303E",
        "card_border": "#303747",
        "border": "#323A4B",
        "text": "#ECEFF4",
        "text_muted": "#9099AD",
        "text_done": "#5D667A",
        "accent": "#60A5FA",
        "accent_hover": "#3B82F6",
        "accent_soft": "#1E3A5F",
        "accent_text": "#FFFFFF",
        "input_bg": "#1E232E",
        "input_border": "#3A4357",
        "tag_daily_bg": "#1E3A5F",
        "tag_daily_fg": "#93C5FD",
        "tag_once_bg": "#2D3342",
        "tag_once_fg": "#9CA3AF",
        "danger": "#F87171",
        "progress_bg": "#2A3140",
        "progress_fg": "#60A5FA",
        "scrollbar": "#3F485C",
    },
    "mint_breeze": {
        "name": "薄荷清新",
        "bg": "#F5FBF8",
        "header_bg": "#E1F5EC",
        "card_bg": "#FFFFFF",
        "card_hover": "#EDF9F3",
        "card_border": "#CBEAD9",
        "border": "#B8E1CC",
        "text": "#1D2F27",
        "text_muted": "#668477",
        "text_done": "#9CB3A8",
        "accent": "#059669",
        "accent_hover": "#047857",
        "accent_soft": "#D1FAE5",
        "accent_text": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "input_border": "#BDE3D0",
        "tag_daily_bg": "#D1FAE5",
        "tag_daily_fg": "#047857",
        "tag_once_bg": "#EFF3F1",
        "tag_once_fg": "#64748B",
        "danger": "#DC2626",
        "progress_bg": "#D6EFE3",
        "progress_fg": "#059669",
        "scrollbar": "#A9D9C1",
    },
    "lavender_mist": {
        "name": "淡紫微光",
        "bg": "#FAF8FF",
        "header_bg": "#EFE9FE",
        "card_bg": "#FFFFFF",
        "card_hover": "#F5F1FF",
        "card_border": "#DFD5FA",
        "border": "#D1C4F6",
        "text": "#272236",
        "text_muted": "#7C7394",
        "text_done": "#ABA3BE",
        "accent": "#7C3AED",
        "accent_hover": "#6D28D9",
        "accent_soft": "#EDE9FE",
        "accent_text": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "input_border": "#D2C4F5",
        "tag_daily_bg": "#EDE9FE",
        "tag_daily_fg": "#6D28D9",
        "tag_once_bg": "#F3F2F7",
        "tag_once_fg": "#6B7280",
        "danger": "#DC2626",
        "progress_bg": "#E5DCF9",
        "progress_fg": "#7C3AED",
        "scrollbar": "#C4B4EE",
    },
}


def build_stylesheet(theme_key: str) -> str:
    t = THEMES.get(theme_key, THEMES["warm_paper"])
    return f"""
    * {{
        font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    }}

    QFrame#mainContainer {{
        background-color: {t['bg']};
        border: 1px solid {t['border']};
        border-radius: 16px;
    }}

    QFrame#headerBar {{
        background-color: {t['header_bg']};
        border-top-left-radius: 15px;
        border-top-right-radius: 15px;
        border-bottom: 1px solid {t['card_border']};
    }}

    QFrame#headerBar[collapsed="true"] {{
        border-bottom-left-radius: 15px;
        border-bottom-right-radius: 15px;
        border-bottom: none;
    }}

    QLabel#appTitle {{
        color: {t['text']};
        font-size: 14px;
        font-weight: 700;
        background: transparent;
    }}

    QLabel#dateBadge {{
        color: {t['text_muted']};
        font-size: 11px;
        background: transparent;
    }}

    QPushButton[class="headerBtn"] {{
        background-color: transparent;
        color: {t['text_muted']};
        border: none;
        border-radius: 6px;
        padding: 4px 7px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton[class="headerBtn"]:hover {{
        background-color: {t['card_hover']};
        color: {t['text']};
    }}
    QPushButton[class="headerBtn"][active="true"] {{
        background-color: {t['accent_soft']};
        color: {t['accent']};
    }}
    QPushButton#closeBtn:hover {{
        background-color: #FEE2E2;
        color: {t['danger']};
    }}

    QFrame#quickCaptureBox {{
        background-color: {t['input_bg']};
        border: 1.5px solid {t['input_border']};
        border-radius: 12px;
    }}
    QFrame#quickCaptureBox[focused="true"] {{
        border: 1.5px solid {t['accent']};
    }}

    QPlainTextEdit#quickInput {{
        background-color: transparent;
        color: {t['text']};
        border: none;
        font-size: 13px;
        padding: 2px;
        selection-background-color: {t['accent_soft']};
        selection-color: {t['text']};
    }}

    QPushButton#modeToggleBtn {{
        background-color: {t['accent_soft']};
        color: {t['accent']};
        border: none;
        border-radius: 7px;
        padding: 4px 9px;
        font-size: 11px;
        font-weight: 600;
    }}
    QPushButton#modeToggleBtn:hover {{
        background-color: {t['card_border']};
    }}

    QPushButton#recurringToggleBtn {{
        background-color: {t['tag_once_bg']};
        color: {t['tag_once_fg']};
        border: none;
        border-radius: 7px;
        padding: 4px 8px;
        font-size: 11px;
        font-weight: 600;
    }}
    QPushButton#recurringToggleBtn[active="true"] {{
        background-color: {t['tag_daily_bg']};
        color: {t['tag_daily_fg']};
    }}

    QPushButton#sendBtn {{
        background-color: {t['accent']};
        color: {t['accent_text']};
        border: none;
        border-radius: 8px;
        padding: 4px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#sendBtn:hover {{
        background-color: {t['accent_hover']};
    }}

    QPushButton[class="tabBtn"] {{
        background-color: transparent;
        color: {t['text_muted']};
        border: none;
        border-radius: 8px;
        padding: 5px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton[class="tabBtn"]:hover {{
        background-color: {t['card_hover']};
        color: {t['text']};
    }}
    QPushButton[class="tabBtn"][active="true"] {{
        background-color: {t['accent_soft']};
        color: {t['accent']};
    }}

    QLineEdit#searchInput {{
        background-color: {t['input_bg']};
        color: {t['text']};
        border: 1px solid {t['card_border']};
        border-radius: 8px;
        padding: 4px 10px;
        font-size: 12px;
    }}
    QLineEdit#searchInput:focus {{
        border: 1px solid {t['accent']};
    }}

    QLabel[class="sectionTitle"] {{
        color: {t['text']};
        font-size: 12px;
        font-weight: 700;
        background: transparent;
    }}
    QLabel[class="sectionSub"] {{
        color: {t['text_muted']};
        font-size: 11px;
        background: transparent;
    }}

    QProgressBar#taskProgress {{
        background-color: {t['progress_bg']};
        border: none;
        border-radius: 3px;
        max-height: 6px;
        min-height: 6px;
    }}
    QProgressBar#taskProgress::chunk {{
        background-color: {t['progress_fg']};
        border-radius: 3px;
    }}

    QFrame[class="itemCard"] {{
        background-color: {t['card_bg']};
        border: 1px solid {t['card_border']};
        border-radius: 10px;
    }}
    QFrame[class="itemCard"]:hover {{
        background-color: {t['card_hover']};
        border: 1px solid {t['border']};
    }}
    QFrame[class="itemCard"][pinned="true"] {{
        border-left: 3px solid {t['accent']};
    }}

    QLabel[class="itemText"] {{
        color: {t['text']};
        font-size: 13px;
        background: transparent;
    }}
    QLabel[class="itemText"][done="true"] {{
        color: {t['text_done']};
        text-decoration: line-through;
    }}

    QLabel[class="itemMeta"] {{
        color: {t['text_muted']};
        font-size: 10px;
        background: transparent;
    }}

    QLabel[class="dailyTag"] {{
        background-color: {t['tag_daily_bg']};
        color: {t['tag_daily_fg']};
        border-radius: 5px;
        padding: 1px 6px;
        font-size: 10px;
        font-weight: 600;
    }}
    QLabel[class="onceTag"] {{
        background-color: {t['tag_once_bg']};
        color: {t['tag_once_fg']};
        border-radius: 5px;
        padding: 1px 6px;
        font-size: 10px;
    }}

    QPushButton[class="checkBtn"] {{
        background-color: transparent;
        color: {t['accent']};
        border: 1.5px solid {t['border']};
        border-radius: 9px;
        min-width: 18px;
        max-width: 18px;
        min-height: 18px;
        max-height: 18px;
        font-size: 11px;
        font-weight: 700;
    }}
    QPushButton[class="checkBtn"]:hover {{
        border-color: {t['accent']};
        background-color: {t['accent_soft']};
    }}
    QPushButton[class="checkBtn"][done="true"] {{
        background-color: {t['accent']};
        border-color: {t['accent']};
        color: {t['accent_text']};
    }}

    QPushButton[class="miniIconBtn"] {{
        background-color: transparent;
        color: {t['text_muted']};
        border: none;
        border-radius: 5px;
        padding: 2px 5px;
        font-size: 11px;
    }}
    QPushButton[class="miniIconBtn"]:hover {{
        background-color: {t['accent_soft']};
        color: {t['accent']};
    }}
    QPushButton[class="miniIconBtn"][danger="true"]:hover {{
        background-color: #FEE2E2;
        color: {t['danger']};
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QWidget#scrollContent {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 6px;
        margin: 2px 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {t['scrollbar']};
        border-radius: 3px;
        min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
    }}

    QLabel#footerHint {{
        color: {t['text_muted']};
        font-size: 10px;
        background: transparent;
    }}

    QMenu {{
        background-color: {t['card_bg']};
        color: {t['text']};
        border: 1px solid {t['border']};
        border-radius: 8px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 14px;
        border-radius: 5px;
        font-size: 12px;
    }}
    QMenu::item:selected {{
        background-color: {t['accent_soft']};
        color: {t['accent']};
    }}

    /* ---- Theme-matched Edit Dialog ---- */
    QFrame#editContainer {{
        background-color: {t['bg']};
        border: 1px solid {t['border']};
        border-radius: 14px;
    }}
    QFrame#editHeader {{
        background-color: {t['header_bg']};
        border-top-left-radius: 13px;
        border-top-right-radius: 13px;
        border-bottom: 1px solid {t['card_border']};
    }}
    QLabel#editTitle {{
        color: {t['text']};
        font-size: 13px;
        font-weight: 700;
        background: transparent;
    }}
    QPlainTextEdit#editTextArea {{
        background-color: {t['input_bg']};
        color: {t['text']};
        border: 1.5px solid {t['input_border']};
        border-radius: 10px;
        padding: 8px;
        font-size: 13px;
        selection-background-color: {t['accent_soft']};
        selection-color: {t['text']};
    }}
    QPlainTextEdit#editTextArea:focus {{
        border: 1.5px solid {t['accent']};
    }}
    QPushButton#editCancelBtn {{
        background-color: {t['tag_once_bg']};
        color: {t['text_muted']};
        border: 1px solid {t['card_border']};
        border-radius: 8px;
        padding: 5px 14px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#editCancelBtn:hover {{
        background-color: {t['card_hover']};
        color: {t['text']};
    }}
    QPushButton#editSaveBtn {{
        background-color: {t['accent']};
        color: {t['accent_text']};
        border: none;
        border-radius: 8px;
        padding: 5px 16px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#editSaveBtn:hover {{
        background-color: {t['accent_hover']};
    }}
    """

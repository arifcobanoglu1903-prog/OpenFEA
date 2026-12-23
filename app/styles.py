"""
OpenFEA Modern Dark Engineering Theme
Provides consistent, high-contrast styles for PySide6 GUI components.
"""

DARK_THEME_QSS = """
QMainWindow {
    background-color: #1e1e24;
    color: #e0e0e6;
}

QWidget {
    background-color: #1e1e24;
    color: #d1d5db;
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    font-size: 13px;
}

QDockWidget {
    color: #f3f4f6;
    titlebar-close-icon: none;
    titlebar-normal-icon: none;
    font-weight: 600;
}

QDockWidget::title {
    background-color: #272730;
    padding: 8px 12px;
    border-bottom: 1px solid #374151;
    font-size: 13px;
}

QTabWidget::pane {
    border: 1px solid #374151;
    background-color: #1e1e24;
}

QTabBar::tab {
    background-color: #272730;
    color: #9ca3af;
    padding: 8px 16px;
    border: 1px solid #374151;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}

QTabBar::tab:selected {
    background-color: #1e1e24;
    color: #60a5fa;
    border-bottom: 2px solid #3b82f6;
    font-weight: 600;
}

QGroupBox {
    border: 1px solid #374151;
    border-radius: 6px;
    margin-top: 18px;
    padding-top: 14px;
    padding-bottom: 10px;
    padding-left: 10px;
    padding-right: 10px;
    font-weight: 600;
    color: #93c5fd;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
}

QPushButton {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 5px;
    padding: 7px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #1d4ed8;
}

QPushButton:pressed {
    background-color: #1e40af;
}

QPushButton:disabled {
    background-color: #374151;
    color: #6b7280;
}

QPushButton#secondaryButton {
    background-color: #374151;
    color: #e5e7eb;
}

QPushButton#secondaryButton:hover {
    background-color: #4b5563;
}

QPushButton#dangerButton {
    background-color: #dc2626;
    color: #ffffff;
}

QPushButton#dangerButton:hover {
    background-color: #b91c1c;
}

QPushButton#successButton {
    background-color: #16a34a;
    color: #ffffff;
}

QPushButton#successButton:hover {
    background-color: #15803d;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #111827;
    border: 1px solid #374151;
    border-radius: 4px;
    padding: 6px 8px;
    color: #f9fafb;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid #3b82f6;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #374151;
}

QComboBox QAbstractItemView {
    background-color: #111827;
    color: #f9fafb;
    border: 1px solid #374151;
    selection-background-color: #2563eb;
}

QListWidget, QTableWidget {
    background-color: #111827;
    border: 1px solid #374151;
    border-radius: 4px;
    color: #f3f4f6;
}

QListWidget::item:selected, QTableWidget::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}

QScrollBar:vertical {
    border: none;
    background-color: #1e1e24;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #4b5563;
    border-radius: 4px;
    min-height: 20px;
}

QScrollBar::handle:vertical:hover {
    background-color: #6b7280;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QProgressBar {
    border: 1px solid #374151;
    border-radius: 4px;
    text-align: center;
    background-color: #111827;
    color: #f3f4f6;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: #3b82f6;
    border-radius: 3px;
}

QStatusBar {
    background-color: #111827;
    color: #9ca3af;
    border-top: 1px solid #374151;
}

QSlider::groove:horizontal {
    height: 6px;
    background: #374151;
    border-radius: 3px;
}

QSlider::sub-page:horizontal {
    background: #3b82f6;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #60a5fa;
    border: 1px solid #2563eb;
    width: 16px;
    margin-top: -5px;
    margin-bottom: -5px;
    border-radius: 8px;
}

QSlider::handle:horizontal:hover {
    background: #93c5fd;
}
"""

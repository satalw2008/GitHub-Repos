"""
utils/helpers.py
─────────────────
Shared UI helper functions used across all screens.
No business logic here — pure UI utilities only.
"""

import os
from datetime import datetime
from utils.constants import C, APP_NAME

from PyQt5.QtWidgets import QTableWidgetItem, QHeaderView, QFileDialog
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor

try:
    from openpyxl import Workbook
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


# ── Stylesheet ────────────────────────────────────────────────

def get_stylesheet():
    """Return the global application stylesheet."""
    def hover(hex_color, factor=0.85):
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        r = int(r * factor); g = int(g * factor); b = int(b * factor)
        return f"#{r:02x}{g:02x}{b:02x}"

    acc  = C["accent"]
    acc2 = C["accent2"]
    pri  = C["primary"]

    return f"""
QMainWindow, QDialog {{
    background: {C['bg']}; color: {C['text']};
    font-family: 'Segoe UI', Arial, sans-serif; font-size: 13px;
}}
QWidget {{
    background: {C['bg']}; color: {C['text']};
    font-family: 'Segoe UI', Arial, sans-serif; font-size: 13px;
}}
QTabWidget::pane {{
    border: 1px solid {C['border']}; background: {C['surface']};
    border-radius: 0 6px 6px 6px;
}}
QTabBar::tab {{
    background: #c8e6c9; color: {C['primary']};
    padding: 10px 20px; min-width: 110px;
    border: 1px solid {C['border']}; border-bottom: none;
    border-radius: 5px 5px 0 0; margin-right: 3px;
    font-size: 13px; font-weight: bold;
}}
QTabBar::tab:selected {{ background: {C['primary']}; color: white; }}
QTabBar::tab:hover:!selected {{ background: #a5d6a7; }}
QTableWidget {{
    gridline-color: {C['border']}; background: {C['surface']};
    border: 1px solid {C['border']}; border-radius: 4px;
    selection-background-color: {C['accent']}; selection-color: white;
    alternate-background-color: {C['row_alt']};
}}
QTableWidget::item {{ padding: 5px 10px; }}
QHeaderView::section {{
    background: {C['hdr_bg']}; color: {C['hdr_fg']};
    padding: 8px 10px; border: none;
    font-weight: bold; font-size: 12px;
}}
QPushButton {{
    background: {acc}; color: white; border: none;
    border-radius: 5px; padding: 8px 16px;
    font-weight: bold; font-size: 13px; min-width: 60px;
}}
QPushButton:hover  {{ background: {hover(acc2)}; color: white; }}
QPushButton:pressed {{ background: {hover(pri, 0.70)}; color: white; }}
QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox, QSpinBox {{
    border: 1px solid {C['border']}; border-radius: 4px;
    padding: 6px 10px; background: {C['surface']}; font-size: 13px;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus {{
    border: 2px solid {C['accent']}; background: white;
}}
QGroupBox {{
    border: 1px solid {C['border']}; border-radius: 8px;
    margin-top: 14px; padding: 14px 12px 10px 12px;
    background: {C['surface']}; font-weight: bold;
    color: {C['primary']}; font-size: 13px;
}}
QGroupBox::title {{
    subcontrol-origin: margin; left: 14px;
    padding: 0 6px; background: {C['surface']};
}}
QStatusBar {{
    background: {C['hdr_bg']}; color: {C['hdr_fg']};
    font-size: 12px; padding: 3px 10px;
}}
QListWidget {{
    border: 1px solid {C['border']}; border-radius: 4px;
    background: {C['surface']}; font-size: 13px;
}}
QListWidget::item {{
    padding: 7px 12px;
    border-bottom: 1px solid {C['row_alt']};
}}
QListWidget::item:selected {{
    background: {C['accent']}; color: white; border-radius: 3px;
}}
QListWidget::item:hover:!selected {{ background: {C['lite']}; }}
QScrollArea {{ border: none; background: transparent; }}
"""


# ── Table filling ─────────────────────────────────────────────

def fill_table(table, rows, columns=None):
    """
    Populate a QTableWidget from a list of dicts or list of lists.

    rows    — list of dicts (keys = column headers) OR list of lists
    columns — optional list of column names to control order
              (only used when rows are dicts)
    """
    table.setRowCount(0)

    if not rows:
        return

    # Determine columns
    if columns is None:
        if isinstance(rows[0], dict):
            columns = list(rows[0].keys())
        else:
            columns = [str(i) for i in range(len(rows[0]))]

    table.setColumnCount(len(columns))
    table.setHorizontalHeaderLabels(columns)

    for row_data in rows:
        row_idx = table.rowCount()
        table.insertRow(row_idx)

        for col_idx, col_name in enumerate(columns):
            if isinstance(row_data, dict):
                value = row_data.get(col_name, "")
            else:
                value = row_data[col_idx] if col_idx < len(row_data) else ""

            item = QTableWidgetItem(str(value) if value is not None else "")
            item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            table.setItem(row_idx, col_idx, item)

    table.resizeColumnsToContents()
    table.horizontalHeader().setStretchLastSection(True)
    table.setAlternatingRowColors(True)


def fill_table_from_dicts(table, data, col_keys, col_headers=None):
    """
    Fill table from list of dicts using explicit key→header mapping.

    col_keys    — list of dict keys to extract
    col_headers — list of display headers (defaults to col_keys)
    """
    headers = col_headers or col_keys
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setRowCount(0)

    for row_data in data:
        row_idx = table.rowCount()
        table.insertRow(row_idx)
        for col_idx, key in enumerate(col_keys):
            value = row_data.get(key, "")
            item  = QTableWidgetItem(str(value) if value is not None else "")
            item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            table.setItem(row_idx, col_idx, item)

    table.resizeColumnsToContents()
    table.horizontalHeader().setStretchLastSection(True)
    table.setAlternatingRowColors(True)


def tint_rows(table, hex_color, alpha=25):
    """Apply a faint background tint to all rows in a table."""
    bg = QColor(hex_color)
    bg.setAlpha(alpha)
    for r in range(table.rowCount()):
        for c in range(table.columnCount()):
            it = table.item(r, c)
            if it:
                it.setBackground(bg)


def color_status_column(table, col_index, color_map):
    """
    Color cells in col_index based on their text value.
    color_map: {"OK": "#16a34a", "LOW": "#d97706", ...}
    """
    for r in range(table.rowCount()):
        it = table.item(r, col_index)
        if it:
            color = color_map.get(it.text(), "")
            if color:
                it.setForeground(QColor(color))


def setup_table(table, stretch_last=True, row_height=28):
    """Apply standard table settings."""
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(table.SelectRows)
    table.setEditTriggers(table.NoEditTriggers)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.verticalHeader().setVisible(False)
    if stretch_last:
        table.horizontalHeader().setStretchLastSection(True)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)


# ── Date helpers ──────────────────────────────────────────────

def today_str():
    """Return today's date as dd-mm-yyyy string."""
    return datetime.now().strftime("%d-%m-%Y")


def parse_date(date_str):
    """Parse dd-mm-yyyy string to datetime.date. Returns None on failure."""
    try:
        return datetime.strptime(date_str, "%d-%m-%Y").date()
    except Exception:
        return None


def qdate_to_date(qdate):
    """Convert PyQt5 QDate to Python datetime.date."""
    from datetime import date
    return date(qdate.year(), qdate.month(), qdate.day())


# ── Export to Excel ───────────────────────────────────────────

def export_tables_to_excel(parent_widget, tables_dict):
    """
    Export multiple tables to an Excel file.

    tables_dict: {"Sheet Name": list_of_dicts, ...}
    """
    if not HAS_OPENPYXL:
        from PyQt5.QtWidgets import QMessageBox
        QMessageBox.warning(parent_widget, "Export Error",
                            "openpyxl not installed. Run: pip install openpyxl")
        return None

    path, _ = QFileDialog.getSaveFileName(
        parent_widget,
        "Export to Excel",
        f"kansha_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
        "Excel Files (*.xlsx)"
    )
    if not path:
        return None

    wb = Workbook()
    first = True

    for sheet_name, rows in tables_dict.items():
        if not rows:
            continue
        ws = wb.active if first else wb.create_sheet()
        ws.title = sheet_name[:31]  # Excel sheet name limit
        first = False

        if rows:
            headers = list(rows[0].keys())
            ws.append(headers)
            for row in rows:
                ws.append([row.get(h, "") for h in headers])

    wb.save(path)
    return path

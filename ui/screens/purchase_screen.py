"""
ui/screens/purchase_screen.py
──────────────────────────────
Purchase Entry — 3-column layout.
Fixes:
  1. Shortcut hints: single underline = Alt, double underline = Ctrl (HTML labels)
  2. Unit Price is read-only — populated only from Auto-calculate
  3. Last 4 prices always visible (even if empty)
  4. Tab order: Date→Item→PackSize→PackUnit→NoPackets→AutoQty→AutoValue→X→PaymentType→Category→Brand→Vendor→Notes→HideUnused→SearchBox
  5. Name = Sika Solutions (in constants)
  6. Logo = Sika_Solutions_logo.png (in constants)
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel,
    QLineEdit, QComboBox, QGroupBox,
    QMessageBox, QDoubleSpinBox, QDateEdit, QFrame,
    QHeaderView, QShortcut, QSizePolicy, QAbstractSpinBox
)
from PyQt5.QtCore import Qt, QDate, QTimer, QEvent
from PyQt5.QtGui import QColor, QKeySequence, QFont

from utils.helpers import setup_table, qdate_to_date
from utils.constants import C
from services.purchase_service import (
    add_purchase, update_purchase, soft_delete_purchase,
    get_all_purchases, get_purchases_filtered, get_purchases_by_item,
)
from services.item_service import (
    get_item_names, get_category_names,
    get_vendor_names, get_brand_names, get_unit_names,
    get_item_by_name,
)


# ── Custom QDateEdit: white bg, select section on focus ───────
class SmartDateEdit(QDateEdit):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setCalendarPopup(True)
        self.setDisplayFormat("dd-MM-yyyy")
        self.setStyleSheet(
            "background:white;color:#1e293b;border:1px solid #c8e6c9;"
            "border-radius:4px;padding:5px 8px;font-size:13px;"
        )

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.setSelectedSection(self.currentSection())

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.setSelectedSection(self.currentSection())


# ── Custom QComboBox: select all text on Tab focus ────────────
class FocusSelectComboBox(QComboBox):
    def focusInEvent(self, event):
        super().focusInEvent(event)
        if self.isEditable() and self.lineEdit():
            QTimer.singleShot(0, self.lineEdit().selectAll)


class PurchaseScreen(QWidget):
    def __init__(self, status_cb):
        super().__init__()
        self.status_cb = status_cb
        self._selected_purchase_id = None
        self._editing_mode = False
        self._all_purchases = []
        self._undo_backup = None
        self._all_item_names = []
        self._form_qty = 0
        self._qty_mismatch_loop = False
        self._tab_cycling = False
        self._build()
        self.reload_combos()
        self._load_purchases()

    # ══════════════════════════════════════════════════════════
    # BUILD UI
    # ══════════════════════════════════════════════════════════
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        title_lbl = QLabel("Purchase Entry")
        title_lbl.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{C['primary']};padding:2px 0;"
        )
        root.addWidget(title_lbl)

        # ── Form card ─────────────────────────────────────────
        form_card = QGroupBox("Record New Purchase")
        form_card.setStyleSheet(
            f"QGroupBox{{border:1px solid {C['border']};border-radius:8px;"
            f"margin-top:10px;padding:12px 10px 10px 10px;background:{C['surface']};}}"
            f"QGroupBox::title{{subcontrol-origin:margin;left:14px;"
            f"padding:0 6px;background:{C['surface']};color:{C['primary']};"
            f"font-weight:bold;font-size:13px;}}"
        )
        form_lay = QHBoxLayout(form_card)
        form_lay.setSpacing(14)

        # ══════════════════════════════════════════════════════
        # LEFT COLUMN
        # ══════════════════════════════════════════════════════
        left = QVBoxLayout()
        left.setSpacing(8)

        # Date — Alt+D (underline D, dark color)
        self.date_edit = SmartDateEdit(QDate.currentDate())
        self.date_edit.setFixedWidth(130)
        left.addWidget(self._row(
            "<u style='text-decoration-color:#1e293b;color:#1e293b'>D</u>"
            "<span style='color:#1e293b'>ate *:</span>", self.date_edit))

        # Item — Alt+I (underline I, dark color)
        self.item_cb = QComboBox()
        self.item_cb.setEditable(True)
        self.item_cb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.item_cb.setStyleSheet("background:white;color:#1e293b;")
        self.item_cb.currentTextChanged.connect(self._on_item_changed)
        left.addWidget(self._row(
            "<u style='text-decoration-color:#1e293b;color:#1e293b'>I</u>"
            "<span style='color:#1e293b'>tem *:</span>", self.item_cb))

        # Pack Size / Unit — Alt+W / Alt+U
        pack_row = QHBoxLayout()
        pack_row.setSpacing(4)
        self.pack_size_spin = self._spin(999999, 3)
        self.pack_size_spin.setSpecialValueText("—")
        self.pack_size_spin.setFixedWidth(90)
        self.pack_size_spin.valueChanged.connect(self._auto_calc_quantity)
        self.pack_unit_cb = QComboBox()
        self.pack_unit_cb.setFixedWidth(78)
        self.unit_cb = self.pack_unit_cb   # alias for save logic
        pack_row.addWidget(self.pack_size_spin)
        pack_row.addWidget(self.pack_unit_cb)
        pack_row.addStretch()
        pack_widget = QWidget()
        pack_widget.setStyleSheet("background:transparent;")
        pack_vlay = QVBoxLayout(pack_widget)
        pack_vlay.setContentsMargins(0, 0, 0, 0)
        pack_vlay.setSpacing(1)
        pack_vlay.addWidget(self._row(
            "<u style='text-decoration-color:#1e293b;color:#1e293b'>W</u>"
            "<span style='color:#1e293b'>eight/Pack Size:</span>", pack_row))
        pack_desc = QLabel("(Eg: gms in packet, kgs in a bag)")
        pack_desc.setStyleSheet("color:#94a3b8;font-size:10px;padding-left:166px;")
        pack_vlay.addWidget(pack_desc)
        left.addWidget(pack_widget)

        # No. of Packets — Alt+N
        self.num_packets_spin = self._spin(999999, 3)
        self.num_packets_spin.setSpecialValueText("—")
        self.num_packets_spin.setFixedWidth(100)
        self.num_packets_spin.valueChanged.connect(self._auto_calc_quantity)
        pkt_widget = QWidget()
        pkt_widget.setStyleSheet("background:transparent;")
        pkt_vlay = QVBoxLayout(pkt_widget)
        pkt_vlay.setContentsMargins(0, 0, 0, 0)
        pkt_vlay.setSpacing(1)
        pkt_vlay.addWidget(self._row(
            "<span style='color:#1e293b'>No. of Pac</span>"
            "<u style='text-decoration-color:#1e293b;color:#1e293b'>k</u>"
            "<span style='color:#1e293b'>ets:</span>", self.num_packets_spin))
        pkt_desc = QLabel("(Bags, Bottles, Box...)")
        pkt_desc.setStyleSheet("color:#94a3b8;font-size:10px;padding-left:166px;")
        pkt_vlay.addWidget(pkt_desc)
        left.addWidget(pkt_widget)

        # Unit Price (read-only) + Last 4 Prices compact box on same row
        unit_price_row = QHBoxLayout()
        unit_price_row.setSpacing(8)

        self.unit_price_spin = QDoubleSpinBox()
        self.unit_price_spin.setRange(0, 9999999)
        self.unit_price_spin.setDecimals(4)
        self.unit_price_spin.setFixedWidth(115)
        self.unit_price_spin.setReadOnly(True)
        self.unit_price_spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.unit_price_spin.setFocusPolicy(Qt.NoFocus)
        self.unit_price_spin.setStyleSheet(
            "background:#e8f5e9;color:#1e293b;border:1px solid #c8e6c9;"
            "border-radius:4px;padding:4px 6px;font-size:13px;"
        )
        self.unit_price_spin.valueChanged.connect(self._auto_calc_total)
        unit_price_row.addWidget(self.unit_price_spin)

        # Last 4 Prices — compact, inline to the right of Unit Price
        self.last4_frame = QFrame()
        self.last4_frame.setMinimumWidth(310)
        self.last4_frame.setStyleSheet(
            f"background:#f0fff4;border:1px solid {C['border']};"
            f"border-radius:4px;"
        )
        last4_inner = QVBoxLayout(self.last4_frame)
        last4_inner.setContentsMargins(6, 4, 6, 4)
        last4_inner.setSpacing(1)

        last4_title = QLabel("Last 4 Prices")
        last4_title.setStyleSheet(
            f"color:{C['primary']};font-size:10px;font-weight:bold;"
        )
        last4_inner.addWidget(last4_title)

        self.last4_labels = []
        for _ in range(4):
            l = QLabel("—")
            l.setStyleSheet(f"color:{C['text']};font-size:11px;")
            last4_inner.addWidget(l)
            self.last4_labels.append(l)

        unit_price_row.addWidget(self.last4_frame)
        unit_price_row.addStretch()

        left.addWidget(self._row("Unit Price (Rs.):", unit_price_row))
        # No stretch — keep left column compact
        form_lay.addLayout(left, 42)

        # ── Separator ─────────────────────────────────────────
        form_lay.addWidget(self._vline())

        # ══════════════════════════════════════════════════════
        # MIDDLE COLUMN
        # ══════════════════════════════════════════════════════
        mid = QVBoxLayout()
        mid.setSpacing(8)

        # Auto-calculate unit price — Alt+A (underline A, dark color)
        auto_box = QGroupBox()
        auto_box.setTitle("")
        auto_box.setStyleSheet(
            "QGroupBox{border:1px solid #c8e6c9;border-radius:6px;"
            "margin-top:6px;padding:8px 8px 8px 8px;"
            "background:#f8fffe;}"
        )
        # Title label inside box (HTML)
        auto_inner_lay = QVBoxLayout(auto_box)
        auto_inner_lay.setContentsMargins(4, 2, 4, 2)
        auto_inner_lay.setSpacing(4)

        auto_title = QLabel(
            "<span style='color:#64748b;font-size:11px;'>"
            "<u style='text-decoration-color:#1e293b;color:#1e293b'>A</u>"
            "uto-calculate Unit Price "
            "<span style='color:#94a3b8;font-size:10px;'>(Description as in Vendor Bill)</span>"
            "</span>"
        )
        auto_inner_lay.addWidget(auto_title)

        auto_inner = QHBoxLayout()
        auto_inner.setSpacing(4)
        auto_inner.setContentsMargins(0, 0, 0, 0)

        lbl_qty_auto = QLabel("Total Qty:")
        lbl_qty_auto.setStyleSheet(f"color:{C['text']};font-size:12px;")
        auto_inner.addWidget(lbl_qty_auto)

        self.auto_qty_spin = self._spin(999999, 3)
        self.auto_qty_spin.setSpecialValueText("—")
        self.auto_qty_spin.setFixedWidth(78)
        self.auto_qty_spin.valueChanged.connect(self._auto_calc_unit_price)
        self.auto_qty_spin.editingFinished.connect(self._validate_auto_qty)
        auto_inner.addWidget(self.auto_qty_spin)

        div_lbl = QLabel("÷")
        div_lbl.setStyleSheet(
            f"color:{C['primary']};font-size:15px;font-weight:bold;"
            "padding:0 2px;"
        )
        auto_inner.addWidget(div_lbl)

        # Value spin — right next to ÷, no label in between
        self.auto_value_spin = self._spin(9999999, 2)
        self.auto_value_spin.setSpecialValueText("—")
        self.auto_value_spin.setFixedWidth(88)
        self.auto_value_spin.valueChanged.connect(self._auto_calc_unit_price)
        auto_inner.addWidget(self.auto_value_spin)

        self.clr_auto_btn = QPushButton("✖")
        self.clr_auto_btn.setFixedWidth(26)
        self.clr_auto_btn.setStyleSheet(
            f"QPushButton{{background:{C['muted']};color:white;border:none;"
            f"border-radius:3px;padding:3px;font-size:11px;}}"
        )
        self.clr_auto_btn.clicked.connect(self._clear_auto)
        auto_inner.addWidget(self.clr_auto_btn)
        auto_inner.addStretch()
        auto_inner_lay.addLayout(auto_inner)
        mid.addWidget(auto_box)

        # ── Large Total Price banner ───────────────────────────
        total_frame = QFrame()
        total_frame.setStyleSheet(f"background:{C['primary']};border-radius:8px;")
        total_inner = QVBoxLayout(total_frame)
        total_inner.setContentsMargins(16, 10, 16, 10)
        total_inner.setSpacing(2)

        lbl_total_title = QLabel("TOTAL PRICE")
        lbl_total_title.setStyleSheet(
            "color:#a5d6a7;font-size:11px;font-weight:bold;letter-spacing:1px;"
        )
        total_inner.addWidget(lbl_total_title)

        self.total_price_spin = QDoubleSpinBox()
        self.total_price_spin.setRange(0, 99999999)
        self.total_price_spin.setDecimals(2)
        self.total_price_spin.setPrefix("Rs. ")
        self.total_price_spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.total_price_spin.setFocusPolicy(Qt.NoFocus)   # skip in tab order
        self.total_price_spin.setStyleSheet(
            "background:transparent;border:none;color:white;"
            "font-size:22px;font-weight:bold;"
        )
        total_inner.addWidget(self.total_price_spin)
        mid.addWidget(total_frame)

        # Payment Type — white background, tab stop after total
        self.payment_cb = FocusSelectComboBox()
        self.payment_cb.setEditable(True)
        self.payment_cb.setStyleSheet(
            "background:white;color:#1e293b;border:1px solid #c8e6c9;"
            "border-radius:4px;padding:5px 8px;font-size:13px;"
        )
        mid.addWidget(self._row("Payment Type:", self.payment_cb))

        # Save Ctrl+S / Clear Esc — plain text buttons
        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("💾  Save")
        self.save_btn.setFixedHeight(38)
        self.save_btn.clicked.connect(self._save_purchase)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(
            self._save_purchase)

        self.clear_btn = QPushButton("✖  Clear  Esc")
        self.clear_btn.setFixedHeight(38)
        self.clear_btn.setStyleSheet(
            f"QPushButton{{background:{C['warning']};color:white;border:none;"
            f"border-radius:5px;padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#b45309;color:white;}}"
        )
        self.clear_btn.clicked.connect(self.clear_form)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.clear_form)

        btn_row.addWidget(self.save_btn)
        btn_row.addWidget(self.clear_btn)
        btn_row.addStretch()
        mid.addLayout(btn_row)

        form_lay.addLayout(mid, 32)

        # ── Separator ─────────────────────────────────────────
        form_lay.addWidget(self._vline())

        # ══════════════════════════════════════════════════════
        # RIGHT COLUMN
        # ══════════════════════════════════════════════════════
        right = QVBoxLayout()
        right.setSpacing(8)

        self.cat_cb = FocusSelectComboBox()
        self.cat_cb.setEditable(True)
        self.cat_cb.setStyleSheet("background:white;color:#1e293b;")
        right.addWidget(self._row("Category:", self.cat_cb))

        self.brand_cb = QComboBox()
        self.brand_cb.setEditable(True)
        right.addWidget(self._row("Brand:", self.brand_cb))

        self.vendor_cb = QComboBox()
        self.vendor_cb.setEditable(True)
        self.vendor_cb.setStyleSheet("background:white;color:#1e293b;")
        right.addWidget(self._row("Vendor:", self.vendor_cb))

        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional notes...")
        right.addWidget(self._row("Notes:", self.notes_edit))

        # Hide unused items
        hide_row = QHBoxLayout()
        hide_row.setSpacing(6)
        self.show_all_cb = QComboBox()
        self.show_all_cb.addItems(["Show all", "Hide rarely used"])
        self.show_all_cb.setFixedWidth(130)
        self.show_all_cb.setStyleSheet("background:white;color:#1e293b;")
        apply_btn = QPushButton("Apply")
        apply_btn.setFixedWidth(55)
        apply_btn.setStyleSheet(
            f"QPushButton{{background:{C['primary']};color:white;border:none;"
            f"border-radius:4px;padding:5px 6px;font-size:12px;font-weight:bold;}}"
            f"QPushButton:hover{{background:{C['accent2']};}}"
        )
        apply_btn.clicked.connect(self.reload_combos)
        hide_row.addWidget(self.show_all_cb)
        hide_row.addWidget(apply_btn)
        hide_row.addStretch()
        right.addWidget(self._row("Hide unused items:", hide_row))

        right.addStretch()
        form_lay.addLayout(right, 22)

        root.addWidget(form_card)

        # ══════════════════════════════════════════════════════
        # KEYBOARD SHORTCUTS  (Alt = single underline in labels)
        # ══════════════════════════════════════════════════════
        QShortcut(QKeySequence("Alt+D"), self).activated.connect(
            lambda: self.date_edit.setFocus())
        QShortcut(QKeySequence("Alt+I"), self).activated.connect(
            lambda: (self.item_cb.setFocus(),
                     self.item_cb.lineEdit().selectAll()))
        QShortcut(QKeySequence("Alt+W"), self).activated.connect(
            lambda: (self.pack_size_spin.setFocus(),
                     self.pack_size_spin.selectAll()))
        QShortcut(QKeySequence("Alt+U"), self).activated.connect(
            lambda: self.pack_unit_cb.setFocus())
        QShortcut(QKeySequence("Alt+N"), self).activated.connect(
            lambda: (self.num_packets_spin.setFocus(),
                     self.num_packets_spin.selectAll()))
        QShortcut(QKeySequence("Alt+A"), self).activated.connect(
            lambda: (self.auto_qty_spin.setFocus(),
                     self.auto_qty_spin.selectAll()))

        # ══════════════════════════════════════════════════════
        # PURCHASE HISTORY
        # ══════════════════════════════════════════════════════
        hist_title = QLabel("Purchase History")
        hist_title.setStyleSheet(
            f"font-size:14px;font-weight:bold;color:{C['primary']};"
            f"padding:4px 0 2px 0;"
        )
        root.addWidget(hist_title)

        toolbar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search...")
        self.search_edit.setMinimumWidth(200)
        self.search_edit.textChanged.connect(self._search_purchases)
        toolbar.addWidget(self.search_edit)

        self.filter_cat_cb = QComboBox()
        self.filter_cat_cb.setMinimumWidth(130)
        self.filter_cat_cb.currentTextChanged.connect(
            self._apply_history_filter)
        toolbar.addWidget(self.filter_cat_cb)

        toolbar.addStretch()

        self.edit_btn = QPushButton("✏ Edit")
        self.edit_btn.clicked.connect(self._start_edit)
        self.edit_btn.setStyleSheet(
            f"QPushButton{{background:{C['teal']};color:white;border:none;"
            f"border-radius:5px;padding:8px 14px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#0e7490;color:white;}}"
        )
        self.del_btn = QPushButton("🗑 Delete")
        self.del_btn.clicked.connect(self._delete_purchase)
        self.del_btn.setStyleSheet(
            f"QPushButton{{background:{C['danger']};color:white;border:none;"
            f"border-radius:5px;padding:8px 14px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#b91c1c;color:white;}}"
        )
        self.undo_btn = QPushButton("↩ Undo")
        self.undo_btn.clicked.connect(self._undo_delete)
        self.undo_btn.setStyleSheet(
            f"QPushButton{{background:{C['gold']};color:white;border:none;"
            f"border-radius:5px;padding:8px 14px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#92400e;color:white;}}"
        )
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.del_btn)
        toolbar.addWidget(self.undo_btn)
        root.addLayout(toolbar)

        self.table = QTableWidget()
        setup_table(self.table)
        self.table.setStyleSheet(
            f"QHeaderView::section{{background:{C['hdr_bg']};color:white;"
            f"padding:7px 10px;border:none;font-weight:bold;font-size:12px;}}"
        )
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        root.addWidget(self.table)

        # ── Tab order ─────────────────────────────────────────
        # Date → Item → PackSize → PackUnit → NoPackets
        # → AutoQty → AutoValue → ClearAutoBtn
        # → PaymentType → Category → Brand → Vendor → Notes
        # → HideUnused → Save → Clear → SearchBox
        # (unit_price and total_price have NoFocus so they are skipped)
        self.setTabOrder(self.date_edit,        self.item_cb)
        self.setTabOrder(self.item_cb,           self.pack_size_spin)
        self.setTabOrder(self.pack_size_spin,    self.pack_unit_cb)
        self.setTabOrder(self.pack_unit_cb,      self.num_packets_spin)
        self.setTabOrder(self.num_packets_spin,  self.auto_qty_spin)
        self.setTabOrder(self.auto_qty_spin,     self.auto_value_spin)
        self.setTabOrder(self.auto_value_spin,   self.clr_auto_btn)
        self.setTabOrder(self.clr_auto_btn,      self.payment_cb)
        self.setTabOrder(self.payment_cb,        self.cat_cb)
        self.setTabOrder(self.cat_cb,            self.brand_cb)
        self.setTabOrder(self.brand_cb,          self.vendor_cb)
        self.setTabOrder(self.vendor_cb,         self.notes_edit)
        self.setTabOrder(self.notes_edit,        self.show_all_cb)
        self.setTabOrder(self.show_all_cb,       self.save_btn)
        self.setTabOrder(self.save_btn,          self.clear_btn)
        self.setTabOrder(self.clear_btn,         self.search_edit)

        # ── Qty-mismatch Tab-loop event filters ───────────────
        self.auto_qty_spin.installEventFilter(self)
        self.pack_size_spin.installEventFilter(self)
        self.num_packets_spin.installEventFilter(self)

    # ══════════════════════════════════════════════════════════
    # WIDGET HELPERS
    # ══════════════════════════════════════════════════════════
    def _spin(self, max_val, decimals):
        sp = QDoubleSpinBox()
        sp.setRange(0, max_val)
        sp.setDecimals(decimals)
        sp.setStyleSheet(
            "background:white;color:#1e293b;border:1px solid #c8e6c9;"
            "border-radius:4px;padding:4px 6px;font-size:13px;"
        )
        return sp

    def _row(self, label_html, widget):
        """Fixed-width HTML label + widget in a row."""
        w = QWidget()
        w.setStyleSheet("background:transparent;")
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lbl = QLabel()
        lbl.setText(label_html)
        lbl.setFixedWidth(158)
        lbl.setStyleSheet(f"color:{C['text']};font-size:12px;")
        lay.addWidget(lbl)
        if isinstance(widget, QHBoxLayout):
            lay.addLayout(widget)
        else:
            lay.addWidget(widget)
        lay.addStretch()
        return w

    def _vline(self):
        line = QFrame()
        line.setFrameShape(QFrame.VLine)
        line.setStyleSheet(f"color:{C['border']};")
        return line

    def _set_combo(self, cb, val):
        if not val:
            return
        idx = cb.findText(str(val))
        if idx >= 0:
            cb.setCurrentIndex(idx)
        elif cb.isEditable():
            cb.setEditText(str(val))

    def _safe_spin(self, spin, val):
        try:
            spin.setValue(float(val))
        except Exception:
            spin.setValue(0)

    # ══════════════════════════════════════════════════════════
    # COMBOS
    # ══════════════════════════════════════════════════════════
    def reload_combos(self):
        self._all_item_names = get_item_names()
        items   = [""] + self._all_item_names
        cats    = [""] + get_category_names()
        units   = [""] + get_unit_names()
        vendors = [""] + get_vendor_names()
        brands  = [""] + get_brand_names()
        payment = ["", "Cash", "UPI", "Credit (Pay Later)",
                   "Bank Transfer", "Paid by Satish", "Paid by Anitha"]
        filter_cats = ["All Categories"] + get_category_names()

        for cb, vals in [
            (self.item_cb,       items),
            (self.cat_cb,        cats),
            (self.unit_cb,       units),
            (self.vendor_cb,     vendors),
            (self.brand_cb,      brands),
            (self.payment_cb,    payment),
            (self.filter_cat_cb, filter_cats),
        ]:
            cb.blockSignals(True)
            current = cb.currentText()
            cb.clear()
            cb.addItems(vals)
            idx = cb.findText(current)
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            cb.blockSignals(False)

    # ══════════════════════════════════════════════════════════
    # LOAD TABLE
    # ══════════════════════════════════════════════════════════
    def _load_purchases(self, purchases=None):
        if purchases is None:
            purchases = get_all_purchases()
        self._all_purchases = purchases

        col_keys = ["id", "date", "item", "category", "pack_size", "pack_unit",
                    "num_packets", "quantity", "unit", "unit_price",
                    "total_price", "payment_type", "brand", "vendor", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Category", "Pack Size", "Pack Unit",
                    "No. Packets", "Quantity", "Unit", "Unit Price (Rs.)",
                    "Total Price (Rs.)", "Payment Type", "Brand", "Vendor", "Notes"]

        self.table.setRowCount(0)
        self.table.setColumnCount(len(col_hdrs))
        self.table.setHorizontalHeaderLabels(col_hdrs)

        for p in purchases:
            r = self.table.rowCount()
            self.table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = p.get(key, "") or ""
                it  = QTableWidgetItem(str(val))
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                if key == "total_price":
                    try:
                        if float(val) > 0:
                            it.setForeground(QColor(C["success"]))
                    except Exception:
                        pass
                self.table.setItem(r, c, it)

        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.status_cb(f"Purchase history: {len(purchases)} records.")

    # ══════════════════════════════════════════════════════════
    # ITEM CHANGED → autofill ALL defaults + last 4 prices
    # ══════════════════════════════════════════════════════════
    def _on_item_changed(self, item_name):
        if not item_name:
            self._clear_last4()
            return
        item = get_item_by_name(item_name)
        if item:
            if item.get("category"):
                self._set_combo(self.cat_cb, item["category"])
            if item.get("default_unit"):
                self._set_combo(self.unit_cb, item["default_unit"])
            if item.get("vendor"):
                self._set_combo(self.vendor_cb, item["vendor"])
            if item.get("brand"):
                self._set_combo(self.brand_cb, item["brand"])

        # Autofill last used payment type
        try:
            history = get_purchases_by_item(item_name)
            if history:
                last_payment = history[0].get("payment_type", "")
                if last_payment:
                    self._set_combo(self.payment_cb, last_payment)
        except Exception:
            pass

        # Always refresh last 4 prices
        self._refresh_last4(item_name)

    def _refresh_last4(self, item_name):
        try:
            purchases = get_purchases_by_item(item_name)
            with_price = [
                p for p in purchases
                if p.get("unit_price") is not None
                and float(p["unit_price"]) > 0
            ]
            for i, lbl in enumerate(self.last4_labels):
                if i < len(with_price):
                    p = with_price[i]
                    vendor = p.get("vendor") or "—"
                    lbl.setText(
                        f"Rs. {float(p['unit_price']):.4f}   "
                        f"{p['date']}   {vendor}"
                    )
                else:
                    lbl.setText("—")
        except Exception:
            self._clear_last4()

    def _clear_last4(self):
        for lbl in self.last4_labels:
            lbl.setText("—")

    # ══════════════════════════════════════════════════════════
    # AUTO CALCULATIONS
    # ══════════════════════════════════════════════════════════
    def _auto_calc_quantity(self):
        ps = self.pack_size_spin.value()
        np = self.num_packets_spin.value()
        if ps > 0 and np > 0:
            self._form_qty = round(ps * np, 3)
            self._auto_calc_total()

    def _auto_calc_total(self):
        qty = self._form_qty
        up  = self.unit_price_spin.value()
        if qty > 0 and up > 0:
            self.total_price_spin.setValue(round(qty * up, 2))

    def _auto_calc_unit_price(self):
        qty = self.auto_qty_spin.value()
        val = self.auto_value_spin.value()
        if qty > 0 and val > 0:
            up = round(val / qty, 4)
            self.unit_price_spin.setValue(up)
            self._auto_calc_total()

    def _validate_auto_qty(self):
        # Suppress when eventFilter already showed the popup this cycle
        if self._tab_cycling:
            return
        aq   = self.auto_qty_spin.value()
        ps   = self.pack_size_spin.value()
        np_v = self.num_packets_spin.value()
        if ps > 0 and np_v > 0 and aq > 0:
            expected = round(ps * np_v, 3)
            if abs(aq - expected) > 0.001:
                self._qty_mismatch_loop = True
                QMessageBox.warning(
                    self, "Quantity Mismatch",
                    "Pls check Total Qty against Weight and No. of Packets",
                    QMessageBox.Ok
                )
                QTimer.singleShot(0, lambda: (
                    self.auto_qty_spin.setFocus(),
                    self.auto_qty_spin.selectAll()
                ))
            else:
                self._qty_mismatch_loop = False
        else:
            self._qty_mismatch_loop = False

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.KeyPress
                and event.key() == Qt.Key_Tab
                and obj in (self.auto_qty_spin,
                            self.pack_size_spin,
                            self.num_packets_spin)):
            aq   = self.auto_qty_spin.value()
            ps   = self.pack_size_spin.value()
            np_v = self.num_packets_spin.value()
            if ps > 0 and np_v > 0 and aq > 0:
                expected = round(ps * np_v, 3)
                if abs(aq - expected) > 0.001:
                    # Mismatch — show popup every time, then cycle
                    self._qty_mismatch_loop = True
                    self._tab_cycling = True   # silence editingFinished
                    QMessageBox.warning(
                        self, "Quantity Mismatch",
                        "Pls check Total Qty against Weight and No. of Packets",
                        QMessageBox.Ok
                    )
                    if obj is self.auto_qty_spin:
                        self.pack_size_spin.setFocus()
                        self.pack_size_spin.selectAll()
                    elif obj is self.pack_size_spin:
                        self.num_packets_spin.setFocus()
                        self.num_packets_spin.selectAll()
                    else:
                        self.auto_qty_spin.setFocus()
                        self.auto_qty_spin.selectAll()
                    self._tab_cycling = False
                    return True  # consume Tab
                else:
                    self._qty_mismatch_loop = False
        return super().eventFilter(obj, event)

    def _clear_auto(self):
        self.auto_qty_spin.setValue(0)
        self.auto_value_spin.setValue(0)

    # ══════════════════════════════════════════════════════════
    # SAVE / UPDATE
    # ══════════════════════════════════════════════════════════
    def _save_purchase(self):
        item_name = self.item_cb.currentText().strip()
        # Derive quantity
        ps = self.pack_size_spin.value()
        np = self.num_packets_spin.value()
        quantity = round(ps * np, 3) if ps > 0 and np > 0 else self._form_qty

        if not item_name:
            QMessageBox.warning(self, "Required", "Please select an item.")
            return
        if quantity <= 0:
            QMessageBox.warning(
                self, "Required",
                "Quantity is zero.\nEnter Pack Size and No. of Packets."
            )
            return

        kwargs = dict(
            purchase_date     = qdate_to_date(self.date_edit.date()),
            vendor_name       = self.vendor_cb.currentText() or None,
            brand_name        = self.brand_cb.currentText() or None,
            payment_type_name = self.payment_cb.currentText() or None,
            unit_name         = self.unit_cb.currentText() or None,
            pack_size         = self.pack_size_spin.value() or None,
            pack_unit_name    = self.pack_unit_cb.currentText() or None,
            num_packets       = self.num_packets_spin.value() or None,
            quantity          = quantity,
            unit_price        = self.unit_price_spin.value() or None,
            total_price       = self.total_price_spin.value() or None,
            notes             = self.notes_edit.text().strip() or None,
        )

        if self._editing_mode and self._selected_purchase_id:
            try:
                update_purchase(self._selected_purchase_id,
                                item_name=item_name, **kwargs)
                self.clear_form()
                self._load_purchases()
                self.status_cb(
                    f"✅  Purchase #{self._selected_purchase_id} updated.")
            except Exception as e:
                QMessageBox.critical(self, "Update Error", str(e))
            return

        try:
            pid = add_purchase(item_name=item_name, **kwargs)
            self.clear_form()
            self._load_purchases()
            self.status_cb(f"✅  Purchase #{pid} saved.")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    # ══════════════════════════════════════════════════════════
    # EDIT / DELETE / UNDO
    # ══════════════════════════════════════════════════════════
    def _start_edit(self):
        if not self._selected_purchase_id:
            QMessageBox.warning(self, "No Selection", "Select a row to edit.")
            return
        self._editing_mode = True
        self.save_btn.setText("💾  Update")
        self.save_btn.setStyleSheet(
            f"QPushButton{{background:{C['teal']};color:white;border:none;"
            f"border-radius:5px;padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#0e7490;color:white;}}"
        )
        self.status_cb(
            f"Editing Purchase #{self._selected_purchase_id}"
            " — press Update to save.")

    def _delete_purchase(self):
        if not self._selected_purchase_id:
            QMessageBox.warning(self, "No Selection",
                                "Select a purchase to delete.")
            return
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete Purchase #{self._selected_purchase_id}?\n"
            "Ledger entry will also be removed.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._undo_backup = self._selected_purchase_id
            soft_delete_purchase(self._selected_purchase_id)
            self.clear_form()
            self._load_purchases()
            self.status_cb("🗑  Purchase deleted. Press Undo to restore.")

    def _undo_delete(self):
        if not self._undo_backup:
            QMessageBox.information(self, "Nothing to Undo",
                                    "No recent delete to undo.")
            return
        try:
            from database.connection import get_session
            from database.models import Purchase, InventoryTransaction
            with get_session() as session:
                p = session.query(Purchase).filter(
                    Purchase.id == self._undo_backup).first()
                if p:
                    p.is_deleted = False
                    existing = session.query(InventoryTransaction).filter(
                        InventoryTransaction.purchase_id
                        == self._undo_backup).first()
                    if not existing:
                        session.add(InventoryTransaction(
                            date=p.date, item_id=p.item_id,
                            transaction_type="PURCHASE",
                            quantity=float(p.quantity),
                            unit_id=p.unit_id,
                            reference=f"Purchase #{p.id} (Restored)",
                            purchase_id=p.id,
                        ))
                    session.commit()
            self._load_purchases()
            self.status_cb(f"✅  Purchase #{self._undo_backup} restored.")
            self._undo_backup = None
        except Exception as e:
            QMessageBox.critical(self, "Undo Error", str(e))

    # ══════════════════════════════════════════════════════════
    # ROW SELECTION → populate form
    # ══════════════════════════════════════════════════════════
    def _on_row_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        def _cell(c):
            it = self.table.item(row, c)
            return it.text() if it else ""
        try:
            self._selected_purchase_id = int(_cell(0))
        except Exception:
            return
        try:
            from datetime import datetime
            d = datetime.strptime(_cell(1), "%d-%m-%Y")
            self.date_edit.setDate(QDate(d.year, d.month, d.day))
        except Exception:
            pass

        self._set_combo(self.item_cb,          _cell(2))
        self._set_combo(self.cat_cb,           _cell(3))
        self._safe_spin(self.pack_size_spin,   _cell(4))
        self._set_combo(self.pack_unit_cb,     _cell(5))
        self._safe_spin(self.num_packets_spin, _cell(6))
        try:
            self._form_qty = float(_cell(7))
        except Exception:
            self._form_qty = 0
        self._set_combo(self.unit_cb,          _cell(8))
        self._safe_spin(self.unit_price_spin,  _cell(9))
        self._safe_spin(self.total_price_spin, _cell(10))
        self._set_combo(self.payment_cb,       _cell(11))
        self._set_combo(self.brand_cb,         _cell(12))
        self._set_combo(self.vendor_cb,        _cell(13))
        self.notes_edit.setText(_cell(14))
        # Refresh last 4 for selected item
        self._refresh_last4(_cell(2))

    # ══════════════════════════════════════════════════════════
    # SEARCH / FILTER
    # ══════════════════════════════════════════════════════════
    def _search_purchases(self, text):
        if not text:
            self._load_purchases(self._all_purchases)
            return
        s = text.lower()
        filtered = [
            p for p in self._all_purchases
            if s in str(p.get("item", "")).lower()
            or s in str(p.get("vendor", "")).lower()
            or s in str(p.get("category", "")).lower()
        ]
        self._load_purchases(filtered)

    def _apply_history_filter(self):
        cat = self.filter_cat_cb.currentText()
        if not cat or cat == "All Categories":
            self._load_purchases()
            return
        self._load_purchases(get_purchases_filtered(category_name=cat))

    # ══════════════════════════════════════════════════════════
    # CLEAR FORM
    # ══════════════════════════════════════════════════════════
    def clear_form(self):
        self._selected_purchase_id = None
        self._editing_mode = False
        self._form_qty = 0
        self._qty_mismatch_loop = False
        self._tab_cycling = False
        self.save_btn.setText("💾  Save")
        self.save_btn.setStyleSheet("")
        self.date_edit.setDate(QDate.currentDate())
        for cb in [self.item_cb, self.cat_cb, self.unit_cb,
                   self.vendor_cb, self.brand_cb, self.payment_cb]:
            cb.setCurrentIndex(0)
        for sp in [self.pack_size_spin, self.num_packets_spin,
                   self.unit_price_spin, self.total_price_spin,
                   self.auto_qty_spin, self.auto_value_spin]:
            sp.setValue(0)
        self.notes_edit.clear()
        self._clear_last4()
        self.table.clearSelection()
        self.status_cb("Form cleared — ready for new entry.")

"""
utils/constants.py
───────────────────
All application-wide constants: colors, column definitions, app name.
Import from here — never hardcode these in UI screens.
"""

# ── App identity ──────────────────────────────────────────────
APP_NAME  = "Sika Solutions"
APP_SUB   = "Mess Inventory Management System"
LOGO_FILE = "Sika_Solutions_logo.png"

# ── Color palette ─────────────────────────────────────────────
C = {
    "bg":       "#f0f7f0",
    "surface":  "#ffffff",
    "primary":  "#1a5c3a",
    "accent":   "#2e7d32",
    "accent2":  "#1b5e20",
    "success":  "#16a34a",
    "warning":  "#d97706",
    "danger":   "#dc2626",
    "purple":   "#7c3aed",
    "teal":     "#0891b2",
    "text":     "#1e293b",
    "muted":    "#64748b",
    "border":   "#c8e6c9",
    "row_alt":  "#f9fbf9",
    "hdr_bg":   "#1a5c3a",
    "hdr_fg":   "#ffffff",
    "gold":     "#b45309",
    "blue":     "#1565c0",
    "lite":     "#e8f5e9",
    "warn_bg":  "#fffbeb",
    "danger_bg":"#fef2f2",
    "ok":       "#16a34a",
}

# ── Table column definitions ──────────────────────────────────
PURCHASE_COLS = [
    "ID", "Date", "Item", "Category", "Pack Size", "Pack Unit",
    "No. of Packets", "Quantity", "Unit", "Unit Price (Rs.)",
    "Total Price (Rs.)", "Payment Type", "Brand", "Vendor", "Notes"
]

STOCK_COLS = [
    "ID", "Date", "Item", "Category",
    "Physical Stock", "Unit", "Min Stock Alert", "Reason", "Notes"
]

TRANS_COLS = [
    "ID", "Date", "Item", "Type", "Quantity",
    "Unit", "Reference", "Notes"
]

LEDGER_COLS = [
    "ID", "Date", "Item", "Type", "Quantity",
    "Unit", "Running Balance", "Reference", "Notes"
]

ITEM_COLS = [
    "ID", "Item", "Category", "Default Unit",
    "Brand", "Vendor", "Min Stock Alert",
    "Order Unit", "Order Conv. Factor"
]

BALANCE_COLS = [
    "Item", "Category", "Balance", "Unit", "Min Alert", "Status"
]

ALERT_STALE_COLS    = ["Item", "Category", "Last Count Date", "Days Since Last Count"]
ALERT_NEGATIVE_COLS = ["Item", "Category", "Current Balance", "Unit"]
ALERT_VARIANCE_COLS = ["Item", "Category", "Consecutive Shortages", "Avg Shortage Qty"]
ALERT_ZERO_COLS     = ["Item", "Category", "Last Transaction Date"]

# ── Payment types treated as credit/outstanding ───────────────
CREDIT_TYPES = {"Credit", "Credit (Pay Later)"}

# ── Transaction type display labels ──────────────────────────
TXN_TYPE_LABELS = {
    "PURCHASE":     "Purchase",
    "CONSUMPTION":  "Consumption",
    "STOCK_TAKING": "Stock Taking",
    "ADJUSTMENT":   "Adjustment",
    "OPENING":      "Opening Balance",
}

# ── Status color mapping for stock balance table ──────────────
STATUS_COLORS = {
    "OK":       "#16a34a",   # green
    "LOW":      "#d97706",   # amber
    "ZERO":     "#1565c0",   # blue
    "NEGATIVE": "#dc2626",   # red
}

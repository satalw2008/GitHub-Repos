"""
services/stock_service.py
──────────────────────────
Business logic for physical stock-taking entries.

Key rule: Every stock entry automatically creates a STOCK_TAKING
entry in inventory_transactions to adjust the running balance.

The adjustment quantity = physical_count - current_ledger_balance
  positive → surplus (stock is more than expected)
  negative → shortage (stock is less than expected)
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from datetime import date
from database.connection import get_session
from database.models import (
    StockEntry, InventoryTransaction,
    Item, Unit, StockTakingReasonType
)


# ══════════════════════════════════════════════════════════════
# ADD STOCK ENTRY
# ══════════════════════════════════════════════════════════════

def add_stock_entry(
    item_name,
    physical_stock,
    stock_date=None,
    unit_name=None,
    min_stock_alert=None,
    reason_type=None,
    notes=None,
):
    """
    Record a physical stock count and post a STOCK_TAKING ledger adjustment.

    physical_stock  — actual quantity counted physically
    reason_type     — shortage/surplus reason (string name)

    The ledger adjustment = physical_stock - current_balance
    """
    if not item_name:
        raise ValueError("Item name is required.")
    if physical_stock is None or float(physical_stock) < 0:
        raise ValueError("Physical stock must be zero or greater.")

    stock_date = stock_date or date.today()

    with get_session() as session:
        item    = _get_item(session, item_name)
        unit_id = _lookup_id(session, Unit, unit_name)

        # Get current ledger balance for this item
        current_balance = _get_item_balance(session, item.id)

        # Calculate adjustment needed
        adjustment = float(physical_stock) - current_balance

        # Resolve reason type
        reason_id = None
        if reason_type:
            rt = session.query(StockTakingReasonType).filter(
                StockTakingReasonType.reason_type == reason_type
            ).first()
            reason_id = rt.id if rt else None

        # Create stock entry
        entry = StockEntry(
            date            = stock_date,
            item_id         = item.id,
            physical_stock  = float(physical_stock),
            unit_id         = unit_id,
            min_stock_alert = float(min_stock_alert) if min_stock_alert is not None else None,
            reason_type_id  = reason_id,
            notes           = notes,
            is_deleted      = False,
        )
        session.add(entry)
        session.flush()

        # Post ledger adjustment (only if there is a discrepancy)
        reference = f"Stock Taking #{entry.id} — {reason_type or 'Physical Count'}"
        txn = InventoryTransaction(
            date             = stock_date,
            item_id          = item.id,
            transaction_type = "STOCK_TAKING",
            quantity         = round(adjustment, 3),
            unit_id          = unit_id,
            reference        = reference,
            notes            = notes,
        )
        session.add(txn)

        # Update item's min_stock_alert if provided
        if min_stock_alert is not None:
            item.min_stock_alert = float(min_stock_alert)

        session.commit()

        return {
            "stock_entry_id":  entry.id,
            "item":            item_name,
            "physical_stock":  float(physical_stock),
            "previous_balance": round(current_balance, 3),
            "adjustment":      round(adjustment, 3),
            "direction":       "surplus" if adjustment >= 0 else "shortage",
        }


# ══════════════════════════════════════════════════════════════
# GET STOCK ENTRIES
# ══════════════════════════════════════════════════════════════

def get_all_stock_entries(include_deleted=False):
    """Return all stock entries as list of dicts, newest first."""
    with get_session() as session:
        query = session.query(StockEntry)
        if not include_deleted:
            query = query.filter(StockEntry.is_deleted == False)
        entries = query.order_by(StockEntry.date.desc(), StockEntry.id.desc()).all()
        return [_stock_to_dict(e) for e in entries]


def get_stock_entries_by_item(item_name):
    """Return all stock entries for a specific item."""
    with get_session() as session:
        item = session.query(Item).filter(Item.name == item_name).first()
        if not item:
            return []
        entries = (
            session.query(StockEntry)
            .filter(StockEntry.item_id == item.id)
            .filter(StockEntry.is_deleted == False)
            .order_by(StockEntry.date.desc())
            .all()
        )
        return [_stock_to_dict(e) for e in entries]


def get_last_stock_entry(item_name):
    """Return the most recent stock entry for an item."""
    with get_session() as session:
        item = session.query(Item).filter(Item.name == item_name).first()
        if not item:
            return None
        entry = (
            session.query(StockEntry)
            .filter(StockEntry.item_id == item.id)
            .filter(StockEntry.is_deleted == False)
            .order_by(StockEntry.date.desc(), StockEntry.id.desc())
            .first()
        )
        return _stock_to_dict(entry) if entry else None


# ══════════════════════════════════════════════════════════════
# CURRENT STOCK BALANCES
# ══════════════════════════════════════════════════════════════

def get_current_balance(item_name):
    """Return the current ledger balance for a single item."""
    with get_session() as session:
        item = session.query(Item).filter(Item.name == item_name).first()
        if not item:
            return 0.0
        return round(_get_item_balance(session, item.id), 3)


def get_all_balances():
    """
    Return current ledger balance for every item.
    Returns list of dicts: item, category, balance, unit, min_alert, status
    """
    with get_session() as session:
        from sqlalchemy import func

        # Sum all transactions per item
        txn_totals = (
            session.query(
                InventoryTransaction.item_id,
                func.sum(InventoryTransaction.quantity).label("balance")
            )
            .group_by(InventoryTransaction.item_id)
            .subquery()
        )

        items = (
            session.query(Item)
            .filter(Item.is_deleted == False)
            .order_by(Item.name)
            .all()
        )

        # Build balance map
        balance_map = {
            row.item_id: float(row.balance or 0)
            for row in session.query(txn_totals).all()
        }

        results = []
        for item in items:
            balance     = round(balance_map.get(item.id, 0.0), 3)
            min_alert   = float(item.min_stock_alert or 0)
            unit_name   = item.default_unit_rel.name if item.default_unit_rel else ""
            cat_name    = item.category_rel.name     if item.category_rel     else ""

            # Status
            if balance < 0:
                status = "NEGATIVE"
            elif balance == 0:
                status = "ZERO"
            elif min_alert > 0 and balance <= min_alert:
                status = "LOW"
            else:
                status = "OK"

            results.append({
                "item":       item.name,
                "category":   cat_name,
                "balance":    balance,
                "unit":       unit_name,
                "min_alert":  min_alert,
                "status":     status,
            })

        return results


def get_low_stock_items():
    """Return only items where balance <= min_stock_alert (and alert is set)."""
    all_balances = get_all_balances()
    return [
        b for b in all_balances
        if b["min_alert"] > 0 and b["balance"] <= b["min_alert"]
    ]


def get_negative_stock_items():
    """Return items with negative balance."""
    all_balances = get_all_balances()
    return [b for b in all_balances if b["balance"] < 0]


# ══════════════════════════════════════════════════════════════
# DELETE STOCK ENTRY
# ══════════════════════════════════════════════════════════════

def soft_delete_stock_entry(entry_id):
    """Soft-delete a stock entry and remove its ledger adjustment."""
    with get_session() as session:
        entry = session.query(StockEntry).filter(StockEntry.id == entry_id).first()
        if not entry:
            raise ValueError(f"Stock entry #{entry_id} not found.")

        entry.is_deleted = True

        # Remove the linked STOCK_TAKING ledger entry
        txn = session.query(InventoryTransaction).filter(
            InventoryTransaction.transaction_type == "STOCK_TAKING",
            InventoryTransaction.reference.like(f"Stock Taking #{entry_id}%")
        ).first()
        if txn:
            session.delete(txn)

        session.commit()
        return True


# ══════════════════════════════════════════════════════════════
# REASON TYPES
# ══════════════════════════════════════════════════════════════

def get_shortage_reasons():
    """Return list of shortage reason type names."""
    with get_session() as session:
        rows = (
            session.query(StockTakingReasonType.reason_type)
            .filter(StockTakingReasonType.direction == "shortage")
            .order_by(StockTakingReasonType.reason_type)
            .all()
        )
        return [r[0] for r in rows]


def get_surplus_reasons():
    """Return list of surplus reason type names."""
    with get_session() as session:
        rows = (
            session.query(StockTakingReasonType.reason_type)
            .filter(StockTakingReasonType.direction == "surplus")
            .order_by(StockTakingReasonType.reason_type)
            .all()
        )
        return [r[0] for r in rows]


# ══════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ══════════════════════════════════════════════════════════════

def _get_item(session, item_name):
    item = session.query(Item).filter(Item.name == item_name).first()
    if not item:
        raise ValueError(f"Item '{item_name}' not found.")
    return item


def _lookup_id(session, model, name):
    if not name or str(name).strip() == "":
        return None
    row = session.query(model).filter(model.name == name).first()
    return row.id if row else None


def _get_item_balance(session, item_id):
    """Calculate current ledger balance for an item."""
    from sqlalchemy import func
    result = session.query(
        func.sum(InventoryTransaction.quantity)
    ).filter(
        InventoryTransaction.item_id == item_id
    ).scalar()
    return float(result or 0)


def _stock_to_dict(e):
    if e is None:
        return None
    return {
        "id":             e.id,
        "date":           e.date.strftime("%d-%m-%Y") if e.date else "",
        "item":           e.item_rel.name             if e.item_rel         else "",
        "physical_stock": float(e.physical_stock)     if e.physical_stock   else 0,
        "unit":           e.unit_rel.name             if e.unit_rel         else "",
        "min_stock_alert": float(e.min_stock_alert)   if e.min_stock_alert  else 0,
        "reason_type":    e.reason_type_rel.reason_type if e.reason_type_rel else "",
        "notes":          e.notes or "",
        "is_deleted":     e.is_deleted,
    }


# ── Quick self-test ───────────────────────────────────────────
if __name__ == "__main__":
    print("Testing stock_service...\n")

    # First add a purchase so Rice has stock
    from services.purchase_service import add_purchase, soft_delete_purchase
    pid = add_purchase(
        item_name="Rice", quantity=25,
        unit_name="kgs", unit_price=45.00,
        payment_type_name="Cash"
    )
    print(f"✅  Test purchase added (ID: {pid}), Rice balance should be 25 kgs")

    # Check balance
    bal = get_current_balance("Rice")
    print(f"✅  Current balance for Rice: {bal} kgs")

    # Do a stock take — say we physically counted only 22 kgs
    result = add_stock_entry(
        item_name      = "Rice",
        physical_stock = 22,
        unit_name      = "kgs",
        reason_type    = "Wastage",
        notes          = "Test stock taking",
    )
    print(f"✅  Stock entry result: {result}")

    # Check balance again — should be 22
    bal2 = get_current_balance("Rice")
    print(f"✅  Balance after stock taking: {bal2} kgs (should be 22)")

    # Check low stock
    low = get_low_stock_items()
    print(f"✅  Low stock items: {len(low)}")

    # Cleanup
    soft_delete_purchase(pid)
    print(f"✅  Cleanup done.")

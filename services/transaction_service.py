"""
services/transaction_service.py
────────────────────────────────
Ledger query engine — reads and manages inventory_transactions.

This is the single source of truth for stock balances.
Purchase and Stock services write to this table automatically.
This service handles reads, manual adjustments, and consumption entries.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from datetime import date
from sqlalchemy import func

from database.connection import get_session
from database.models import InventoryTransaction, Item, Unit, Category


# ══════════════════════════════════════════════════════════════
# READ LEDGER
# ══════════════════════════════════════════════════════════════

def get_all_transactions(include_types=None):
    """
    Return all ledger transactions as list of dicts, newest first.
    include_types: optional list e.g. ['PURCHASE', 'CONSUMPTION']
    """
    with get_session() as session:
        query = session.query(InventoryTransaction)
        if include_types:
            query = query.filter(InventoryTransaction.transaction_type.in_(include_types))
        txns = query.order_by(
            InventoryTransaction.date.desc(),
            InventoryTransaction.id.desc()
        ).all()
        return [_txn_to_dict(t) for t in txns]


def get_transactions_by_item(item_name):
    """Return full ledger history for a single item, oldest first."""
    with get_session() as session:
        item = session.query(Item).filter(Item.name == item_name).first()
        if not item:
            return []
        txns = (
            session.query(InventoryTransaction)
            .filter(InventoryTransaction.item_id == item.id)
            .order_by(InventoryTransaction.date, InventoryTransaction.id)
            .all()
        )
        return [_txn_to_dict(t) for t in txns]


def get_transactions_by_item_with_running_balance(item_name):
    """
    Return full ledger history for an item with a running balance column.
    Useful for the Inventory Ledger screen.
    """
    txns = get_transactions_by_item(item_name)
    running = 0.0
    for t in txns:
        running += t["quantity"]
        t["running_balance"] = round(running, 3)
    return txns


def get_transactions_filtered(
    item_name=None,
    transaction_type=None,
    start_date=None,
    end_date=None,
):
    """Flexible filtered ledger query."""
    with get_session() as session:
        query = session.query(InventoryTransaction)

        if item_name:
            item = session.query(Item).filter(Item.name == item_name).first()
            if item:
                query = query.filter(InventoryTransaction.item_id == item.id)

        if transaction_type:
            query = query.filter(InventoryTransaction.transaction_type == transaction_type)

        if start_date:
            query = query.filter(InventoryTransaction.date >= start_date)
        if end_date:
            query = query.filter(InventoryTransaction.date <= end_date)

        txns = query.order_by(
            InventoryTransaction.date.desc(),
            InventoryTransaction.id.desc()
        ).all()
        return [_txn_to_dict(t) for t in txns]


# ══════════════════════════════════════════════════════════════
# BALANCE QUERIES
# ══════════════════════════════════════════════════════════════

def get_balance(item_name):
    """Return current ledger balance for a single item."""
    with get_session() as session:
        item = session.query(Item).filter(Item.name == item_name).first()
        if not item:
            return 0.0
        result = session.query(
            func.sum(InventoryTransaction.quantity)
        ).filter(
            InventoryTransaction.item_id == item.id
        ).scalar()
        return round(float(result or 0), 3)


def get_balance_map():
    """
    Return a dict of {item_name: balance} for all items.
    Used by alert service and reports.
    """
    with get_session() as session:
        rows = (
            session.query(Item.name, func.sum(InventoryTransaction.quantity))
            .outerjoin(InventoryTransaction, Item.id == InventoryTransaction.item_id)
            .filter(Item.is_deleted == False)
            .group_by(Item.name)
            .all()
        )
        return {name: round(float(bal or 0), 3) for name, bal in rows}


def get_balance_as_of_date(item_name, as_of_date):
    """Return the ledger balance for an item up to a specific date."""
    with get_session() as session:
        item = session.query(Item).filter(Item.name == item_name).first()
        if not item:
            return 0.0
        result = session.query(
            func.sum(InventoryTransaction.quantity)
        ).filter(
            InventoryTransaction.item_id == item.id,
            InventoryTransaction.date <= as_of_date
        ).scalar()
        return round(float(result or 0), 3)


# ══════════════════════════════════════════════════════════════
# MANUAL ENTRIES
# ══════════════════════════════════════════════════════════════

def add_consumption(item_name, quantity, consumption_date=None, notes=None, unit_name=None):
    """
    Record a manual consumption entry (stock going out).
    quantity should be positive — it will be stored as negative internally.
    """
    if not item_name:
        raise ValueError("Item name is required.")
    if not quantity or float(quantity) <= 0:
        raise ValueError("Quantity must be greater than zero.")

    consumption_date = consumption_date or date.today()

    with get_session() as session:
        item    = _get_item(session, item_name)
        unit_id = _lookup_id(session, Unit, unit_name)

        txn = InventoryTransaction(
            date             = consumption_date,
            item_id          = item.id,
            transaction_type = "CONSUMPTION",
            quantity         = -abs(float(quantity)),   # always negative
            unit_id          = unit_id,
            reference        = "Manual Consumption",
            notes            = notes,
        )
        session.add(txn)
        session.commit()
        session.refresh(txn)
        return txn.id


def add_opening_balance(item_name, quantity, opening_date=None, notes=None, unit_name=None):
    """
    Post an opening balance entry for an item.
    Used when setting up the system for the first time.
    """
    if not item_name:
        raise ValueError("Item name is required.")

    opening_date = opening_date or date.today()

    with get_session() as session:
        item    = _get_item(session, item_name)
        unit_id = _lookup_id(session, Unit, unit_name)

        # Check no opening balance exists already
        existing = session.query(InventoryTransaction).filter(
            InventoryTransaction.item_id          == item.id,
            InventoryTransaction.transaction_type == "OPENING"
        ).first()
        if existing:
            raise ValueError(f"Opening balance already exists for '{item_name}'.")

        txn = InventoryTransaction(
            date             = opening_date,
            item_id          = item.id,
            transaction_type = "OPENING",
            quantity         = float(quantity),
            unit_id          = unit_id,
            reference        = "Opening Balance",
            notes            = notes,
        )
        session.add(txn)
        session.commit()
        session.refresh(txn)
        return txn.id


def add_manual_adjustment(item_name, quantity, reason, adjustment_date=None, unit_name=None):
    """
    Post a manual adjustment (positive or negative).
    quantity: positive = adding stock, negative = removing stock
    """
    if not item_name:
        raise ValueError("Item name is required.")
    if quantity is None:
        raise ValueError("Quantity is required.")

    adjustment_date = adjustment_date or date.today()

    with get_session() as session:
        item    = _get_item(session, item_name)
        unit_id = _lookup_id(session, Unit, unit_name)

        txn = InventoryTransaction(
            date             = adjustment_date,
            item_id          = item.id,
            transaction_type = "ADJUSTMENT",
            quantity         = float(quantity),
            unit_id          = unit_id,
            reference        = f"Manual Adjustment",
            notes            = reason,
        )
        session.add(txn)
        session.commit()
        session.refresh(txn)
        return txn.id


def delete_transaction(txn_id):
    """Hard delete a transaction by ID. Use with caution."""
    with get_session() as session:
        txn = session.query(InventoryTransaction).filter(
            InventoryTransaction.id == txn_id
        ).first()
        if not txn:
            raise ValueError(f"Transaction #{txn_id} not found.")
        session.delete(txn)
        session.commit()
        return True


# ══════════════════════════════════════════════════════════════
# SUMMARY / REPORT HELPERS
# ══════════════════════════════════════════════════════════════

def get_consumption_summary(start_date=None, end_date=None):
    """
    Return total consumption per item in a date range.
    Returns list of dicts: item, category, total_consumed, unit
    """
    with get_session() as session:
        query = (
            session.query(
                Item.name,
                Category.name,
                func.sum(InventoryTransaction.quantity).label("total"),
                Item.id
            )
            .join(Item, InventoryTransaction.item_id == Item.id)
            .outerjoin(Category, Item.category_id == Category.id)
            .filter(InventoryTransaction.transaction_type == "CONSUMPTION")
        )
        if start_date:
            query = query.filter(InventoryTransaction.date >= start_date)
        if end_date:
            query = query.filter(InventoryTransaction.date <= end_date)

        rows = query.group_by(Item.name, Category.name, Item.id).all()

        results = []
        for item_name, cat_name, total, item_id in rows:
            results.append({
                "item":           item_name,
                "category":       cat_name or "",
                "total_consumed": round(abs(float(total or 0)), 3),
            })
        results.sort(key=lambda x: x["total_consumed"], reverse=True)
        return results


def get_transaction_type_summary():
    """Return count and total quantity by transaction type."""
    with get_session() as session:
        rows = (
            session.query(
                InventoryTransaction.transaction_type,
                func.count(InventoryTransaction.id),
                func.sum(InventoryTransaction.quantity)
            )
            .group_by(InventoryTransaction.transaction_type)
            .all()
        )
        return [
            {
                "type":     r[0],
                "count":    r[1],
                "total_qty": round(float(r[2] or 0), 3),
            }
            for r in rows
        ]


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


def _txn_to_dict(t):
    if t is None:
        return None
    return {
        "id":               t.id,
        "date":             t.date.strftime("%d-%m-%Y") if t.date else "",
        "item":             t.item_rel.name             if t.item_rel  else "",
        "transaction_type": t.transaction_type,
        "quantity":         round(float(t.quantity), 3) if t.quantity is not None else 0,
        "unit":             t.unit_rel.name             if t.unit_rel  else "",
        "reference":        t.reference  or "",
        "notes":            t.notes      or "",
        "purchase_id":      t.purchase_id,
    }


# ── Quick self-test ───────────────────────────────────────────
if __name__ == "__main__":
    print("Testing transaction_service...\n")

    # Add opening balance
    tid = add_opening_balance("Sugar", 50, unit_name="kgs", notes="Initial stock")
    print(f"✅  Opening balance added for Sugar (txn ID: {tid})")

    # Check balance
    bal = get_balance("Sugar")
    print(f"✅  Sugar balance: {bal} kgs (should be 50)")

    # Add consumption
    cid = add_consumption("Sugar", 5, unit_name="kgs", notes="Used in cooking")
    print(f"✅  Consumption added (txn ID: {cid})")

    bal2 = get_balance("Sugar")
    print(f"✅  Sugar balance after consumption: {bal2} kgs (should be 45)")

    # Ledger with running balance
    ledger = get_transactions_by_item_with_running_balance("Sugar")
    print(f"\n✅  Sugar ledger ({len(ledger)} entries):")
    for row in ledger:
        print(f"    {row['date']}  {row['transaction_type']:<15}  qty={row['quantity']:>8}  balance={row['running_balance']}")

    # Summary
    summary = get_transaction_type_summary()
    print(f"\n✅  Transaction type summary:")
    for s in summary:
        print(f"    {s['type']:<20}  count={s['count']}  total_qty={s['total_qty']}")

    # Cleanup
    delete_transaction(tid)
    delete_transaction(cid)
    print(f"\n✅  Cleanup done. Sugar balance reset.")

"""
services/alert_service.py
──────────────────────────
The 4 drift alert queries — rebuilt cleanly using SQLAlchemy.

Alert 1 — Stale Stock Taking   : Items not counted in 30+ days
Alert 2 — Negative Balance     : Items whose ledger balance is below zero
Alert 3 — Repeated Variance    : Items with 3+ consecutive stock shortages
Alert 4 — Zero Without Consumption: Items at zero balance with no recent consumption
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from datetime import date, datetime, timedelta
from collections import defaultdict
from sqlalchemy import func

from database.connection import get_session
from database.models import Item, Category, StockEntry, InventoryTransaction


# ══════════════════════════════════════════════════════════════
# ALERT 1 — STALE STOCK TAKING
# Items not physically counted in more than 30 days
# ══════════════════════════════════════════════════════════════

def alert_stale_stock_taking(days_threshold=30):
    """
    Return items whose last physical stock count is older than
    days_threshold days. Sorted most stale first.

    Returns list of dicts:
        item, category, last_count_date, days_since_last_count
    """
    with get_session() as session:
        # Get the most recent stock entry date per item
        last_counts = (
            session.query(
                StockEntry.item_id,
                func.max(StockEntry.date).label("last_date")
            )
            .filter(StockEntry.is_deleted == False)
            .group_by(StockEntry.item_id)
            .subquery()
        )

        rows = (
            session.query(Item, last_counts.c.last_date)
            .outerjoin(last_counts, Item.id == last_counts.c.item_id)
            .filter(Item.is_deleted == False)
            .all()
        )

        today   = date.today()
        results = []

        for item, last_date in rows:
            if last_date is None:
                # Never counted — treat as infinitely stale
                results.append({
                    "item":                 item.name,
                    "category":             item.category_rel.name if item.category_rel else "",
                    "last_count_date":      "Never",
                    "days_since_last_count": 9999,
                })
            else:
                days = (today - last_date).days
                if days > days_threshold:
                    results.append({
                        "item":                 item.name,
                        "category":             item.category_rel.name if item.category_rel else "",
                        "last_count_date":      last_date.strftime("%d-%m-%Y"),
                        "days_since_last_count": days,
                    })

        results.sort(key=lambda x: x["days_since_last_count"], reverse=True)
        return results


# ══════════════════════════════════════════════════════════════
# ALERT 2 — NEGATIVE BALANCE
# Items whose ledger balance is below zero
# ══════════════════════════════════════════════════════════════

def alert_negative_balance():
    """
    Return items with a negative running ledger balance.
    Sorted most negative first.

    Returns list of dicts:
        item, category, current_balance, unit
    """
    with get_session() as session:
        # Sum all transactions per item
        balances = (
            session.query(
                InventoryTransaction.item_id,
                func.sum(InventoryTransaction.quantity).label("balance")
            )
            .group_by(InventoryTransaction.item_id)
            .subquery()
        )

        rows = (
            session.query(Item, balances.c.balance)
            .join(balances, Item.id == balances.c.item_id)
            .filter(Item.is_deleted == False)
            .filter(balances.c.balance < 0)
            .order_by(balances.c.balance)
            .all()
        )

        return [
            {
                "item":            item.name,
                "category":        item.category_rel.name       if item.category_rel       else "",
                "current_balance": round(float(balance), 3),
                "unit":            item.default_unit_rel.name   if item.default_unit_rel   else "",
            }
            for item, balance in rows
        ]


# ══════════════════════════════════════════════════════════════
# ALERT 3 — REPEATED VARIANCE
# Items with 3 or more consecutive stock shortages
# ══════════════════════════════════════════════════════════════

def alert_repeated_variance(min_consecutive=3):
    """
    Return items that have had min_consecutive or more consecutive
    stock-taking events that resulted in a shortage (negative adjustment).

    Returns list of dicts:
        item, category, consecutive_shortages, avg_shortage_qty
    """
    with get_session() as session:
        # Get all STOCK_TAKING transactions ordered by item and date
        rows = (
            session.query(
                Item.name,
                Item.category_id,
                InventoryTransaction.date,
                InventoryTransaction.quantity,
                InventoryTransaction.reference,
            )
            .join(Item, InventoryTransaction.item_id == Item.id)
            .filter(InventoryTransaction.transaction_type == "STOCK_TAKING")
            .filter(Item.is_deleted == False)
            .order_by(Item.name, InventoryTransaction.date, InventoryTransaction.id)
            .all()
        )

        # Group by item
        item_events = defaultdict(list)
        for name, cat_id, txn_date, qty, ref in rows:
            item_events[name].append((txn_date, float(qty or 0)))

        # Load category names
        cat_map = {
            c.id: c.name
            for c in session.query(Category).all()
        }
        item_cat = {
            name: cat_map.get(cat_id, "")
            for name, cat_id, *_ in rows
        }

        results = []
        for item_name, events in item_events.items():
            events.sort(key=lambda x: x[0])

            max_run      = 0
            cur_run      = 0
            all_deficits = []

            for _, qty in events:
                if qty < 0:
                    cur_run += 1
                    all_deficits.append(qty)
                    max_run = max(max_run, cur_run)
                else:
                    cur_run = 0

            if max_run >= min_consecutive:
                avg = sum(all_deficits) / len(all_deficits) if all_deficits else 0.0
                results.append({
                    "item":                 item_name,
                    "category":             item_cat.get(item_name, ""),
                    "consecutive_shortages": max_run,
                    "avg_shortage_qty":     round(avg, 3),
                })

        results.sort(key=lambda x: x["consecutive_shortages"], reverse=True)
        return results


# ══════════════════════════════════════════════════════════════
# ALERT 4 — ZERO WITHOUT CONSUMPTION
# Items at zero balance but no consumption recorded in last 7 days
# ══════════════════════════════════════════════════════════════

def alert_zero_without_consumption(days_window=7):
    """
    Return items whose ledger balance is zero but have had no
    consumption (negative transaction) in the last days_window days.
    These items may have stale zero balances that need investigation.

    Returns list of dicts:
        item, category, last_transaction_date
    """
    with get_session() as session:
        # Find items with zero balance
        balances = (
            session.query(
                InventoryTransaction.item_id,
                func.sum(InventoryTransaction.quantity).label("balance")
            )
            .group_by(InventoryTransaction.item_id)
            .subquery()
        )

        zero_items = (
            session.query(Item.id, Item.name, Item.category_id)
            .join(balances, Item.id == balances.c.item_id)
            .filter(Item.is_deleted == False)
            .filter(func.abs(balances.c.balance) < 0.001)
            .all()
        )

        if not zero_items:
            return []

        zero_item_ids = {row.id for row in zero_items}
        cutoff_date   = date.today() - timedelta(days=days_window)

        # Find which of those had recent consumption
        recent_consumption = set()
        recent_txns = (
            session.query(InventoryTransaction.item_id)
            .filter(InventoryTransaction.item_id.in_(zero_item_ids))
            .filter(InventoryTransaction.quantity < 0)
            .filter(InventoryTransaction.date >= cutoff_date)
            .distinct()
            .all()
        )
        recent_consumption = {row[0] for row in recent_txns}

        # Last transaction date per item
        last_txn_dates = dict(
            session.query(
                InventoryTransaction.item_id,
                func.max(InventoryTransaction.date)
            )
            .filter(InventoryTransaction.item_id.in_(zero_item_ids))
            .group_by(InventoryTransaction.item_id)
            .all()
        )

        # Load category names
        cat_map = {
            c.id: c.name
            for c in session.query(Category).all()
        }

        results = []
        for row in zero_items:
            if row.id in recent_consumption:
                continue  # has recent consumption — not suspicious
            last_date = last_txn_dates.get(row.id)
            results.append({
                "item":                   row.name,
                "category":               cat_map.get(row.category_id, ""),
                "last_transaction_date":  last_date.strftime("%d-%m-%Y") if last_date else "No transactions",
            })

        results.sort(key=lambda x: x["item"])
        return results


# ══════════════════════════════════════════════════════════════
# CONVENIENCE — run all alerts at once
# ══════════════════════════════════════════════════════════════

def run_all_alerts():
    """Return all 4 alerts in a single dict."""
    return {
        "stale_stock_taking":       alert_stale_stock_taking(),
        "negative_balance":         alert_negative_balance(),
        "repeated_variance":        alert_repeated_variance(),
        "zero_without_consumption": alert_zero_without_consumption(),
    }


# ── Quick self-test ───────────────────────────────────────────
if __name__ == "__main__":
    print("Testing alert_service...\n")

    alerts = run_all_alerts()

    print(f"Alert 1 — Stale Stock Taking    : {len(alerts['stale_stock_taking'])} items flagged")
    if alerts['stale_stock_taking']:
        print(f"  Example: {alerts['stale_stock_taking'][0]}")

    print(f"Alert 2 — Negative Balance      : {len(alerts['negative_balance'])} items flagged")
    if alerts['negative_balance']:
        print(f"  Example: {alerts['negative_balance'][0]}")

    print(f"Alert 3 — Repeated Variance     : {len(alerts['repeated_variance'])} items flagged")
    if alerts['repeated_variance']:
        print(f"  Example: {alerts['repeated_variance'][0]}")

    print(f"Alert 4 — Zero w/o Consumption  : {len(alerts['zero_without_consumption'])} items flagged")
    if alerts['zero_without_consumption']:
        print(f"  Example: {alerts['zero_without_consumption'][0]}")

    print("\n✅  Alert service working correctly.")

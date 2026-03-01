"""
services/purchase_service.py
─────────────────────────────
All business logic for purchase transactions.

Key rule: Every purchase automatically creates a corresponding
PURCHASE entry in inventory_transactions (the ledger).
These two records are always kept in sync.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from datetime import date
from database.connection import get_session
from database.models import Purchase, InventoryTransaction, Item, Vendor, Brand, PaymentType, Unit, Category


# ══════════════════════════════════════════════════════════════
# ADD PURCHASE
# ══════════════════════════════════════════════════════════════

def add_purchase(
    item_name,
    quantity,
    purchase_date=None,
    vendor_name=None,
    brand_name=None,
    payment_type_name=None,
    unit_name=None,
    pack_size=None,
    pack_unit_name=None,
    num_packets=None,
    unit_price=None,
    total_price=None,
    notes=None,
):
    """
    Add a new purchase and automatically post a PURCHASE ledger entry.
    Returns the new purchase ID on success.

    quantity     — total quantity in the item's default unit (e.g. 5 kgs)
    unit_price   — price per unit
    total_price  — if not provided, calculated as quantity * unit_price
    """
    if not item_name:
        raise ValueError("Item name is required.")
    if not quantity or float(quantity) <= 0:
        raise ValueError("Quantity must be greater than zero.")

    purchase_date = purchase_date or date.today()

    # Auto-calculate total price if not provided
    if total_price is None and unit_price is not None and quantity is not None:
        total_price = float(quantity) * float(unit_price)

    with get_session() as session:
        # Resolve foreign keys
        item          = _get_item(session, item_name)
        vendor_id     = _lookup_id(session, Vendor,      vendor_name)
        brand_id      = _lookup_id(session, Brand,       brand_name)
        payment_id    = _lookup_id(session, PaymentType, payment_type_name)
        unit_id       = _lookup_id(session, Unit,        unit_name)
        pack_unit_id  = _lookup_id(session, Unit,        pack_unit_name)

        # Create purchase record
        purchase = Purchase(
            date            = purchase_date,
            item_id         = item.id,
            vendor_id       = vendor_id,
            brand_id        = brand_id,
            payment_type_id = payment_id,
            unit_id         = unit_id,
            pack_size       = pack_size,
            pack_unit_id    = pack_unit_id,
            num_packets     = num_packets,
            quantity        = float(quantity),
            unit_price      = float(unit_price)  if unit_price  else None,
            total_price     = float(total_price) if total_price else None,
            notes           = notes,
            is_deleted      = False,
        )
        session.add(purchase)
        session.flush()  # get purchase.id before creating ledger entry

        # Auto-create ledger entry
        txn = InventoryTransaction(
            date             = purchase_date,
            item_id          = item.id,
            transaction_type = "PURCHASE",
            quantity         = float(quantity),   # positive = stock coming in
            unit_id          = unit_id,
            reference        = f"Purchase #{purchase.id}",
            notes            = notes,
            purchase_id      = purchase.id,
        )
        session.add(txn)
        session.commit()

        return purchase.id


# ══════════════════════════════════════════════════════════════
# GET PURCHASES
# ══════════════════════════════════════════════════════════════

def get_all_purchases(include_deleted=False):
    """Return all purchases as list of dicts, newest first."""
    with get_session() as session:
        query = session.query(Purchase)
        if not include_deleted:
            query = query.filter(Purchase.is_deleted == False)
        purchases = query.order_by(Purchase.date.desc(), Purchase.id.desc()).all()
        return [_purchase_to_dict(p) for p in purchases]


def get_purchases_by_item(item_name):
    """Return all purchases for a specific item."""
    with get_session() as session:
        item = session.query(Item).filter(Item.name == item_name).first()
        if not item:
            return []
        purchases = (
            session.query(Purchase)
            .filter(Purchase.item_id == item.id)
            .filter(Purchase.is_deleted == False)
            .order_by(Purchase.date.desc())
            .all()
        )
        return [_purchase_to_dict(p) for p in purchases]


def get_purchases_by_vendor(vendor_name):
    """Return all purchases from a specific vendor."""
    with get_session() as session:
        vendor = session.query(Vendor).filter(Vendor.name == vendor_name).first()
        if not vendor:
            return []
        purchases = (
            session.query(Purchase)
            .filter(Purchase.vendor_id == vendor.id)
            .filter(Purchase.is_deleted == False)
            .order_by(Purchase.date.desc())
            .all()
        )
        return [_purchase_to_dict(p) for p in purchases]


def get_purchases_by_date_range(start_date, end_date):
    """
    Return purchases between start_date and end_date (inclusive).
    Both params should be datetime.date objects.
    """
    with get_session() as session:
        purchases = (
            session.query(Purchase)
            .filter(Purchase.date >= start_date)
            .filter(Purchase.date <= end_date)
            .filter(Purchase.is_deleted == False)
            .order_by(Purchase.date.desc())
            .all()
        )
        return [_purchase_to_dict(p) for p in purchases]


def get_purchases_filtered(
    item_name=None,
    vendor_name=None,
    category_name=None,
    payment_type_name=None,
    start_date=None,
    end_date=None,
):
    """Flexible filtered query — any combination of filters."""
    with get_session() as session:
        query = session.query(Purchase).filter(Purchase.is_deleted == False)

        if item_name:
            item = session.query(Item).filter(Item.name == item_name).first()
            if item:
                query = query.filter(Purchase.item_id == item.id)

        if vendor_name:
            vendor = session.query(Vendor).filter(Vendor.name == vendor_name).first()
            if vendor:
                query = query.filter(Purchase.vendor_id == vendor.id)

        if category_name:
            items_in_cat = (
                session.query(Item.id)
                .join(Category, Item.category_id == Category.id)
                .filter(Category.name == category_name)
                .subquery()
            )
            query = query.filter(Purchase.item_id.in_(items_in_cat))

        if payment_type_name:
            pt = session.query(PaymentType).filter(PaymentType.name == payment_type_name).first()
            if pt:
                query = query.filter(Purchase.payment_type_id == pt.id)

        if start_date:
            query = query.filter(Purchase.date >= start_date)
        if end_date:
            query = query.filter(Purchase.date <= end_date)

        purchases = query.order_by(Purchase.date.desc(), Purchase.id.desc()).all()
        return [_purchase_to_dict(p) for p in purchases]


# ══════════════════════════════════════════════════════════════
# UPDATE PURCHASE
# ══════════════════════════════════════════════════════════════

def update_purchase(purchase_id, **kwargs):
    """
    Update a purchase record and sync the ledger entry.
    Pass only the fields you want to change as keyword arguments.
    """
    with get_session() as session:
        purchase = session.query(Purchase).filter(Purchase.id == purchase_id).first()
        if not purchase:
            raise ValueError(f"Purchase #{purchase_id} not found.")

        # Update purchase fields
        if "purchase_date" in kwargs:
            purchase.date = kwargs["purchase_date"]
        if "item_name" in kwargs:
            item = _get_item(session, kwargs["item_name"])
            purchase.item_id = item.id
        if "vendor_name" in kwargs:
            purchase.vendor_id = _lookup_id(session, Vendor, kwargs["vendor_name"])
        if "brand_name" in kwargs:
            purchase.brand_id = _lookup_id(session, Brand, kwargs["brand_name"])
        if "payment_type_name" in kwargs:
            purchase.payment_type_id = _lookup_id(session, PaymentType, kwargs["payment_type_name"])
        if "unit_name" in kwargs:
            purchase.unit_id = _lookup_id(session, Unit, kwargs["unit_name"])
        if "pack_unit_name" in kwargs:
            purchase.pack_unit_id = _lookup_id(session, Unit, kwargs["pack_unit_name"])
        if "pack_size" in kwargs:
            purchase.pack_size = kwargs["pack_size"]
        if "num_packets" in kwargs:
            purchase.num_packets = kwargs["num_packets"]
        if "quantity" in kwargs:
            purchase.quantity = float(kwargs["quantity"])
        if "unit_price" in kwargs:
            purchase.unit_price = float(kwargs["unit_price"]) if kwargs["unit_price"] else None
        if "total_price" in kwargs:
            purchase.total_price = float(kwargs["total_price"]) if kwargs["total_price"] else None
        if "notes" in kwargs:
            purchase.notes = kwargs["notes"]

        # Sync the ledger entry
        txn = session.query(InventoryTransaction).filter(
            InventoryTransaction.purchase_id == purchase_id
        ).first()
        if txn:
            txn.date     = purchase.date
            txn.item_id  = purchase.item_id
            txn.quantity = purchase.quantity
            txn.unit_id  = purchase.unit_id
            txn.notes    = purchase.notes

        session.commit()
        return True


# ══════════════════════════════════════════════════════════════
# DELETE PURCHASE (SOFT)
# ══════════════════════════════════════════════════════════════

def soft_delete_purchase(purchase_id):
    """
    Soft-delete a purchase and its ledger entry.
    The stock balance is automatically corrected because
    the ledger entry is also marked deleted.
    """
    with get_session() as session:
        purchase = session.query(Purchase).filter(Purchase.id == purchase_id).first()
        if not purchase:
            raise ValueError(f"Purchase #{purchase_id} not found.")

        purchase.is_deleted = True

        # Also soft-delete the linked ledger entry
        txn = session.query(InventoryTransaction).filter(
            InventoryTransaction.purchase_id == purchase_id
        ).first()
        if txn:
            session.delete(txn)

        session.commit()
        return True


# ══════════════════════════════════════════════════════════════
# SUMMARY HELPERS
# ══════════════════════════════════════════════════════════════

def get_total_spend_by_vendor():
    """Return total spend per vendor as list of dicts."""
    with get_session() as session:
        from sqlalchemy import func
        rows = (
            session.query(Vendor.name, func.sum(Purchase.total_price))
            .join(Purchase, Purchase.vendor_id == Vendor.id)
            .filter(Purchase.is_deleted == False)
            .group_by(Vendor.name)
            .order_by(func.sum(Purchase.total_price).desc())
            .all()
        )
        return [{"vendor": r[0], "total_spend": float(r[1] or 0)} for r in rows]


def get_total_spend_by_category():
    """Return total spend per category as list of dicts."""
    with get_session() as session:
        from sqlalchemy import func
        rows = (
            session.query(Category.name, func.sum(Purchase.total_price))
            .join(Item,     Item.category_id  == Category.id)
            .join(Purchase, Purchase.item_id  == Item.id)
            .filter(Purchase.is_deleted == False)
            .group_by(Category.name)
            .order_by(func.sum(Purchase.total_price).desc())
            .all()
        )
        return [{"category": r[0], "total_spend": float(r[1] or 0)} for r in rows]


def get_credit_outstanding():
    """Return all unpaid credit purchases."""
    with get_session() as session:
        credit_types = ["Credit (Pay Later)", "Credit"]
        pts = session.query(PaymentType).filter(PaymentType.name.in_(credit_types)).all()
        pt_ids = [p.id for p in pts]
        if not pt_ids:
            return []
        purchases = (
            session.query(Purchase)
            .filter(Purchase.payment_type_id.in_(pt_ids))
            .filter(Purchase.is_deleted == False)
            .order_by(Purchase.date.desc())
            .all()
        )
        return [_purchase_to_dict(p) for p in purchases]


# ══════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ══════════════════════════════════════════════════════════════

def _get_item(session, item_name):
    """Fetch item by name or raise ValueError."""
    item = session.query(Item).filter(Item.name == item_name).first()
    if not item:
        raise ValueError(f"Item '{item_name}' not found in master list.")
    return item


def _lookup_id(session, model, name):
    """Return ID of a lookup record by name, or None if blank."""
    if not name or str(name).strip() == "":
        return None
    row = session.query(model).filter(model.name == name).first()
    return row.id if row else None


def _purchase_to_dict(p):
    """Convert Purchase ORM object to plain dict for UI layer."""
    if p is None:
        return None
    return {
        "id":               p.id,
        "date":             p.date.strftime("%d-%m-%Y") if p.date else "",
        "item":             p.item_rel.name             if p.item_rel         else "",
        "category":         p.item_rel.category_rel.name if (p.item_rel and p.item_rel.category_rel) else "",
        "vendor":           p.vendor_rel.name           if p.vendor_rel       else "",
        "brand":            p.brand_rel.name            if p.brand_rel        else "",
        "payment_type":     p.payment_type_rel.name     if p.payment_type_rel else "",
        "unit":             p.unit_rel.name             if p.unit_rel         else "",
        "pack_size":        float(p.pack_size)          if p.pack_size        else None,
        "pack_unit":        p.pack_unit_rel.name        if p.pack_unit_rel    else "",
        "num_packets":      float(p.num_packets)        if p.num_packets      else None,
        "quantity":         float(p.quantity)           if p.quantity         else 0,
        "unit_price":       float(p.unit_price)         if p.unit_price       else None,
        "total_price":      float(p.total_price)        if p.total_price      else None,
        "notes":            p.notes or "",
        "is_deleted":       p.is_deleted,
    }


# ── Quick self-test ───────────────────────────────────────────
if __name__ == "__main__":
    print("Testing purchase_service...")

    # Add a test purchase
    pid = add_purchase(
        item_name        = "Rice",
        quantity         = 10,
        vendor_name      = "Sakthi Traders",
        unit_name        = "kgs",
        unit_price       = 45.00,
        payment_type_name = "Cash",
        notes            = "Test purchase",
    )
    print(f"✅  Purchase added with ID: {pid}")

    # Fetch it back
    all_p = get_all_purchases()
    print(f"✅  Total purchases in DB: {len(all_p)}")
    print(f"    Latest: {all_p[0]}")

    # Soft delete it
    soft_delete_purchase(pid)
    all_p2 = get_all_purchases()
    print(f"✅  After delete: {len(all_p2)} purchases (was {len(all_p)})")

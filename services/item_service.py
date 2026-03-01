"""
services/item_service.py
─────────────────────────
All business logic for the Items Master.
UI layer calls these functions only — no SQL in the UI.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from database.connection import get_session
from database.models import Item, Category, Unit, Brand, Vendor


# ══════════════════════════════════════════════════════════════
# READ OPERATIONS
# ══════════════════════════════════════════════════════════════

def get_all_items(include_deleted=False):
    """
    Return all items as a list of dicts.
    By default excludes soft-deleted items.
    """
    with get_session() as session:
        query = session.query(Item)
        if not include_deleted:
            query = query.filter(Item.is_deleted == False)
        items = query.order_by(Item.name).all()
        return [_item_to_dict(i) for i in items]


def get_item_by_id(item_id):
    """Return a single item dict by ID, or None if not found."""
    with get_session() as session:
        item = session.query(Item).filter(Item.id == item_id).first()
        return _item_to_dict(item) if item else None


def get_item_by_name(name):
    """Return a single item dict by name, or None if not found."""
    with get_session() as session:
        item = session.query(Item).filter(
            Item.name == name,
            Item.is_deleted == False
        ).first()
        return _item_to_dict(item) if item else None


def get_items_by_category(category_name):
    """Return all items belonging to a given category name."""
    with get_session() as session:
        items = (
            session.query(Item)
            .join(Category, Item.category_id == Category.id)
            .filter(Category.name == category_name)
            .filter(Item.is_deleted == False)
            .order_by(Item.name)
            .all()
        )
        return [_item_to_dict(i) for i in items]


def search_items(query_str):
    """Return items whose name contains the search string (case-insensitive)."""
    with get_session() as session:
        items = (
            session.query(Item)
            .filter(Item.name.ilike(f"%{query_str}%"))
            .filter(Item.is_deleted == False)
            .order_by(Item.name)
            .all()
        )
        return [_item_to_dict(i) for i in items]


def get_item_names():
    """Return a simple sorted list of all active item names — for dropdowns."""
    with get_session() as session:
        rows = (
            session.query(Item.name)
            .filter(Item.is_deleted == False)
            .order_by(Item.name)
            .all()
        )
        return [r[0] for r in rows]


# ══════════════════════════════════════════════════════════════
# WRITE OPERATIONS
# ══════════════════════════════════════════════════════════════

def add_item(
    name,
    category_name=None,
    default_unit_name=None,
    brand_name=None,
    vendor_name=None,
    min_stock_alert=0,
    order_unit_name=None,
    order_conversion_factor=1,
    rarely_used_days=0,
):
    """
    Add a new item to the master list.
    Looks up foreign keys by name automatically.
    Returns the new item's ID on success, raises ValueError on duplicate.
    """
    with get_session() as session:
        # Check for duplicate name
        existing = session.query(Item).filter(Item.name == name).first()
        if existing:
            raise ValueError(f"Item '{name}' already exists.")

        item = Item(
            name                    = name,
            category_id             = _lookup_id(session, Category, category_name),
            default_unit_id         = _lookup_id(session, Unit,     default_unit_name),
            brand_id                = _lookup_id(session, Brand,    brand_name),
            vendor_id               = _lookup_id(session, Vendor,   vendor_name),
            min_stock_alert         = min_stock_alert or 0,
            order_unit_id           = _lookup_id(session, Unit,     order_unit_name),
            order_conversion_factor = order_conversion_factor or 1,
            rarely_used_days        = rarely_used_days or 0,
            is_deleted              = False,
        )
        session.add(item)
        session.commit()
        session.refresh(item)
        return item.id


def update_item(
    item_id,
    name=None,
    category_name=None,
    default_unit_name=None,
    brand_name=None,
    vendor_name=None,
    min_stock_alert=None,
    order_unit_name=None,
    order_conversion_factor=None,
    rarely_used_days=None,
):
    """
    Update an existing item. Only updates fields that are passed in.
    Returns True on success, raises ValueError if item not found.
    """
    with get_session() as session:
        item = session.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item ID {item_id} not found.")

        if name is not None:
            # Check no other item has this name
            dup = session.query(Item).filter(
                Item.name == name, Item.id != item_id
            ).first()
            if dup:
                raise ValueError(f"Another item named '{name}' already exists.")
            item.name = name

        if category_name is not None:
            item.category_id = _lookup_id(session, Category, category_name)
        if default_unit_name is not None:
            item.default_unit_id = _lookup_id(session, Unit, default_unit_name)
        if brand_name is not None:
            item.brand_id = _lookup_id(session, Brand, brand_name)
        if vendor_name is not None:
            item.vendor_id = _lookup_id(session, Vendor, vendor_name)
        if min_stock_alert is not None:
            item.min_stock_alert = min_stock_alert
        if order_unit_name is not None:
            item.order_unit_id = _lookup_id(session, Unit, order_unit_name)
        if order_conversion_factor is not None:
            item.order_conversion_factor = order_conversion_factor
        if rarely_used_days is not None:
            item.rarely_used_days = rarely_used_days

        session.commit()
        return True


def soft_delete_item(item_id):
    """
    Soft-delete an item — marks is_deleted=True, does not remove from DB.
    Returns True on success, raises ValueError if item not found.
    """
    with get_session() as session:
        item = session.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item ID {item_id} not found.")
        item.is_deleted = True
        session.commit()
        return True


def restore_item(item_id):
    """Restore a soft-deleted item."""
    with get_session() as session:
        item = session.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item ID {item_id} not found.")
        item.is_deleted = False
        session.commit()
        return True


# ══════════════════════════════════════════════════════════════
# REFERENCE LIST HELPERS  (used to populate dropdowns in UI)
# ══════════════════════════════════════════════════════════════

def get_category_names():
    with get_session() as session:
        rows = session.query(Category.name).order_by(Category.name).all()
        return [r[0] for r in rows]


def get_unit_names():
    with get_session() as session:
        rows = session.query(Unit.name).order_by(Unit.name).all()
        return [r[0] for r in rows]


def get_brand_names():
    with get_session() as session:
        rows = session.query(Brand.name).order_by(Brand.name).all()
        return [r[0] for r in rows]


def get_vendor_names():
    with get_session() as session:
        rows = session.query(Vendor.name).order_by(Vendor.name).all()
        return [r[0] for r in rows]


def add_category(name):
    with get_session() as session:
        if session.query(Category).filter(Category.name == name).first():
            raise ValueError(f"Category '{name}' already exists.")
        session.add(Category(name=name))
        session.commit()


def add_unit(name):
    with get_session() as session:
        if session.query(Unit).filter(Unit.name == name).first():
            raise ValueError(f"Unit '{name}' already exists.")
        session.add(Unit(name=name))
        session.commit()


def add_brand(name):
    with get_session() as session:
        if session.query(Brand).filter(Brand.name == name).first():
            raise ValueError(f"Brand '{name}' already exists.")
        session.add(Brand(name=name))
        session.commit()


def add_vendor(name):
    with get_session() as session:
        if session.query(Vendor).filter(Vendor.name == name).first():
            raise ValueError(f"Vendor '{name}' already exists.")
        session.add(Vendor(name=name))
        session.commit()


# ══════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ══════════════════════════════════════════════════════════════

def _lookup_id(session, model, name):
    """Return the ID of a lookup record by name, or None if name is blank."""
    if not name or str(name).strip() == "":
        return None
    row = session.query(model).filter(model.name == name).first()
    return row.id if row else None


def _item_to_dict(item):
    """Convert an Item ORM object to a plain dict for the UI layer."""
    if item is None:
        return None
    return {
        "id":                      item.id,
        "name":                    item.name,
        "category":                item.category_rel.name  if item.category_rel  else "",
        "default_unit":            item.default_unit_rel.name if item.default_unit_rel else "",
        "brand":                   item.brand_rel.name     if item.brand_rel     else "",
        "vendor":                  item.vendor_rel.name    if item.vendor_rel    else "",
        "min_stock_alert":         float(item.min_stock_alert or 0),
        "order_unit":              item.order_unit_rel.name if item.order_unit_rel else "",
        "order_conversion_factor": float(item.order_conversion_factor or 1),
        "rarely_used_days":        int(item.rarely_used_days or 0),
        "is_deleted":              item.is_deleted,
    }


# ── Quick self-test ───────────────────────────────────────────
if __name__ == "__main__":
    items = get_all_items()
    print(f"Total active items: {len(items)}")
    print("First 5 items:")
    for i in items[:5]:
        print(f"  {i['id']:>4}  {i['name']:<40}  {i['category']}")
    cats = get_category_names()
    print(f"\nCategories ({len(cats)}): {cats}")

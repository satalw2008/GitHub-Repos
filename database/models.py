"""
database/models.py
──────────────────
SQLAlchemy ORM models for the Kansha Mess Inventory System.

Design rules enforced here:
  - No TEXT storage for numeric values (Quantity, Price, etc. are NUMERIC)
  - No TEXT storage for dates (all dates are DATE type)
  - All tables have proper integer primary keys
  - All foreign keys reference primary keys (not name strings)
  - No branch_id anywhere — inventory is centralized at Central Kitchen
  - No recipe / production / dispatch tables — future roadmap only

Future modules (DO NOT ADD NOW) will reference:
  - items.id         ← recipes
  - purchases.id     ← audit trail
  - inventory_transactions.id ← production batches
"""

from datetime import date, datetime
from sqlalchemy import (
    Column, Integer, String, Numeric, Date, DateTime,
    ForeignKey, Text, Boolean, CheckConstraint
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


# ══════════════════════════════════════════════════════════════
# REFERENCE / LOOKUP TABLES
# ══════════════════════════════════════════════════════════════

class Category(Base):
    __tablename__ = "categories"

    id   = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)

    # back-references
    items = relationship("Item", back_populates="category_rel")

    def __repr__(self):
        return f"<Category {self.name}>"


class Unit(Base):
    __tablename__ = "units"

    id   = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True)

    def __repr__(self):
        return f"<Unit {self.name}>"


class Brand(Base):
    __tablename__ = "brands"

    id   = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)

    items     = relationship("Item",     back_populates="brand_rel")
    purchases = relationship("Purchase", back_populates="brand_rel")

    def __repr__(self):
        return f"<Brand {self.name}>"


class Vendor(Base):
    __tablename__ = "vendors"

    id   = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(150), nullable=False, unique=True)

    items     = relationship("Item",     back_populates="vendor_rel")
    purchases = relationship("Purchase", back_populates="vendor_rel")

    def __repr__(self):
        return f"<Vendor {self.name}>"


class PaymentType(Base):
    __tablename__ = "payment_types"

    id   = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)

    purchases = relationship("Purchase", back_populates="payment_type_rel")

    def __repr__(self):
        return f"<PaymentType {self.name}>"


class StockTakingReasonType(Base):
    """
    Reason types for stock discrepancies during physical stock-taking.
    direction: 'shortage' or 'surplus'
    """
    __tablename__ = "stock_taking_reason_types"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    reason_type = Column(String(100), nullable=False, unique=True)
    direction   = Column(
        String(10), nullable=False,
        # enforce only valid directions at DB level
    )

    __table_args__ = (
        CheckConstraint("direction IN ('shortage', 'surplus')", name="chk_direction"),
    )

    def __repr__(self):
        return f"<ReasonType {self.reason_type} ({self.direction})>"


# ══════════════════════════════════════════════════════════════
# ITEMS MASTER
# ══════════════════════════════════════════════════════════════

class Item(Base):
    """
    Master list of all inventory items.
    Foreign keys replace the old TEXT name references.
    """
    __tablename__ = "items"

    id                    = Column(Integer, primary_key=True, autoincrement=True)
    name                  = Column(String(200), nullable=False, unique=True)

    category_id           = Column(Integer, ForeignKey("categories.id"), nullable=True)
    default_unit_id       = Column(Integer, ForeignKey("units.id"),      nullable=True)
    brand_id              = Column(Integer, ForeignKey("brands.id"),      nullable=True)
    vendor_id             = Column(Integer, ForeignKey("vendors.id"),     nullable=True)

    min_stock_alert       = Column(Numeric(12, 3), default=0)
    order_unit_id         = Column(Integer, ForeignKey("units.id"),      nullable=True)
    order_conversion_factor = Column(Numeric(12, 4), default=1)
    rarely_used_days      = Column(Integer, default=0)
    is_deleted            = Column(Boolean, default=False)   # soft delete

    created_at            = Column(DateTime, default=datetime.utcnow)
    updated_at            = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # relationships
    category_rel    = relationship("Category", back_populates="items",     foreign_keys=[category_id])
    default_unit_rel = relationship("Unit",    foreign_keys=[default_unit_id])
    order_unit_rel   = relationship("Unit",    foreign_keys=[order_unit_id])
    brand_rel       = relationship("Brand",    back_populates="items",     foreign_keys=[brand_id])
    vendor_rel      = relationship("Vendor",   back_populates="items",     foreign_keys=[vendor_id])
    purchases       = relationship("Purchase", back_populates="item_rel")
    transactions    = relationship("InventoryTransaction", back_populates="item_rel")
    stock_entries   = relationship("StockEntry", back_populates="item_rel")

    def __repr__(self):
        return f"<Item {self.name}>"


# ══════════════════════════════════════════════════════════════
# PURCHASES
# ══════════════════════════════════════════════════════════════

class Purchase(Base):
    """
    Every purchase transaction.
    Numeric fields are properly typed — no more TEXT price storage.
    """
    __tablename__ = "purchases"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    date             = Column(Date,    nullable=False, default=date.today)

    item_id          = Column(Integer, ForeignKey("items.id"),         nullable=False)
    vendor_id        = Column(Integer, ForeignKey("vendors.id"),       nullable=True)
    brand_id         = Column(Integer, ForeignKey("brands.id"),        nullable=True)
    payment_type_id  = Column(Integer, ForeignKey("payment_types.id"), nullable=True)

    # Pack details
    pack_size        = Column(Numeric(12, 3), nullable=True)   # e.g. 500 (grams per packet)
    pack_unit_id     = Column(Integer, ForeignKey("units.id"), nullable=True)
    num_packets      = Column(Numeric(12, 3), nullable=True)   # number of packets bought

    # Totals (computed in service layer, stored for reporting)
    quantity         = Column(Numeric(12, 3), nullable=False)  # total qty in default unit
    unit_id          = Column(Integer, ForeignKey("units.id"), nullable=True)
    unit_price       = Column(Numeric(12, 4), nullable=True)   # price per unit
    total_price      = Column(Numeric(14, 4), nullable=True)   # total cost

    notes            = Column(Text, nullable=True)
    is_deleted       = Column(Boolean, default=False)

    created_at       = Column(DateTime, default=datetime.utcnow)

    # relationships
    item_rel         = relationship("Item",        back_populates="purchases")
    vendor_rel       = relationship("Vendor",      back_populates="purchases")
    brand_rel        = relationship("Brand",       back_populates="purchases")
    payment_type_rel = relationship("PaymentType", back_populates="purchases")
    pack_unit_rel    = relationship("Unit",        foreign_keys=[pack_unit_id])
    unit_rel         = relationship("Unit",        foreign_keys=[unit_id])

    def __repr__(self):
        return f"<Purchase #{self.id} item_id={self.item_id} qty={self.quantity}>"


# ══════════════════════════════════════════════════════════════
# INVENTORY TRANSACTIONS  (the ledger)
# ══════════════════════════════════════════════════════════════

class InventoryTransaction(Base):
    """
    Double-entry style ledger for all stock movements.

    transaction_type values:
      'PURCHASE'       — stock added via purchase
      'CONSUMPTION'    — stock used/consumed
      'STOCK_TAKING'   — physical count adjustment (+/-)
      'ADJUSTMENT'     — manual correction
      'OPENING'        — opening balance entry
    """
    __tablename__ = "inventory_transactions"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    date             = Column(Date,    nullable=False, default=date.today)

    item_id          = Column(Integer, ForeignKey("items.id"), nullable=False)
    transaction_type = Column(String(20), nullable=False)
    quantity         = Column(Numeric(12, 3), nullable=False)  # positive=in, negative=out
    unit_id          = Column(Integer, ForeignKey("units.id"), nullable=True)

    reference        = Column(String(200), nullable=True)  # e.g. "Purchase #42"
    notes            = Column(Text, nullable=True)

    # Link to source purchase if type='PURCHASE'
    purchase_id      = Column(Integer, ForeignKey("purchases.id"), nullable=True)

    created_at       = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('PURCHASE','CONSUMPTION','STOCK_TAKING','ADJUSTMENT','OPENING')",
            name="chk_txn_type"
        ),
    )

    # relationships
    item_rel    = relationship("Item", back_populates="transactions")
    unit_rel    = relationship("Unit", foreign_keys=[unit_id])
    purchase_rel = relationship("Purchase", foreign_keys=[purchase_id])

    def __repr__(self):
        return f"<Txn #{self.id} {self.transaction_type} item_id={self.item_id} qty={self.quantity}>"


# ══════════════════════════════════════════════════════════════
# STOCK ENTRIES  (physical stock-taking)
# ══════════════════════════════════════════════════════════════

class StockEntry(Base):
    """
    Records of physical stock counts.
    Each entry creates a corresponding STOCK_TAKING InventoryTransaction.
    """
    __tablename__ = "stock_entries"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    date             = Column(Date,    nullable=False, default=date.today)

    item_id          = Column(Integer, ForeignKey("items.id"), nullable=False)
    physical_stock   = Column(Numeric(12, 3), nullable=False)
    unit_id          = Column(Integer, ForeignKey("units.id"), nullable=True)
    min_stock_alert  = Column(Numeric(12, 3), nullable=True)

    reason_type_id   = Column(Integer, ForeignKey("stock_taking_reason_types.id"), nullable=True)
    notes            = Column(Text, nullable=True)
    is_deleted       = Column(Boolean, default=False)

    created_at       = Column(DateTime, default=datetime.utcnow)

    # relationships
    item_rel         = relationship("Item", back_populates="stock_entries")
    unit_rel         = relationship("Unit", foreign_keys=[unit_id])
    reason_type_rel  = relationship("StockTakingReasonType")

    def __repr__(self):
        return f"<StockEntry #{self.id} item_id={self.item_id} physical={self.physical_stock}>"


# ══════════════════════════════════════════════════════════════
# RECYCLE BIN
# ══════════════════════════════════════════════════════════════

class DeletedRecord(Base):
    """
    Soft-delete audit trail. Any deletion goes here first.
    The original row's data is stored as JSON in row_data.
    """
    __tablename__ = "deleted_records"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    source_table = Column(String(100), nullable=False)
    deleted_at   = Column(DateTime, default=datetime.utcnow)
    row_data     = Column(Text, nullable=False)   # JSON string of original row

    def __repr__(self):
        return f"<DeletedRecord #{self.id} from {self.source_table}>"

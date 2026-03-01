"""
services/seed_service.py
─────────────────────────
Populates all default reference data into PostgreSQL.
Run once after test_connection.py — safe to run multiple times (skips existing).
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from database.connection import get_session
from database.models import (
    Category, Unit, Brand, Vendor, PaymentType,
    StockTakingReasonType, Item
)

# ── Default seed data ─────────────────────────────────────────

DEFAULT_CATEGORIES = [
    "Powder", "Provisions", "Flour", "OIL", "Rava, Noodles",
    "Sauces", "Rice", "Market", "Cleaning Items", "Delivery",
]

DEFAULT_UNITS = ["gms", "kgs", "ltrs", "ml", "Packets", "Bottle", "Box"]

DEFAULT_BRANDS = [
    "Bru Trupthi", "Ashirwad", "Sakthi", "Everest", "JP",
    "Rozanna", "Peacock", "Tajmahal", "Double Deer",
]

DEFAULT_VENDORS = [
    "Sakthi Traders", "KT", "VDS", "Jeyam Traders", "Mani Traders",
    "Marudham", "Nalam", "KVS", "Lakshmi Garlic", "Meenukadai",
    "Arumuga Nadar", "Agilam", "Uma Chicken", "Solai", "Arumugam",
    "Ramesh", "KM Traders", "Rahmaniya", "Bai Shop",
]

DEFAULT_PAYMENT_TYPES = [
    "Cash", "UPI", "Credit (Pay Later)",
    "Bank Transfer", "Paid by Satish", "Paid by Anitha",
]

DEFAULT_SHORTAGE_REASONS = [
    "Wastage", "Spoilage", "Delivery Shortage", "Offer / Given Away", "Other",
]

DEFAULT_SURPLUS_REASONS = [
    "Vendor Offer", "Recount",
]

DEFAULT_ITEMS = [
    # Masala / Powder
    ("Chenna Masala",               "Powder"),
    ("Chicken Masala",              "Powder"),
    ("Chilli Chicken Masala",       "Powder"),
    ("Chilli Gobi Masala",          "Powder"),
    ("Chilli Powder",               "Powder"),
    ("Coriander (Malli) Powder",    "Powder"),
    ("Cumin (Seeraga) Powder",      "Powder"),
    ("Curry Powder",                "Powder"),
    ("Egg Masala",                  "Powder"),
    ("Fish Curry Masala",           "Powder"),
    ("Flour & Spice Pwdr (Noodles)","Powder"),
    ("Garam Masala",                "Powder"),
    ("Kashmiri Chilli",             "Powder"),
    ("Kasthuri Methi",              "Powder"),
    ("Kitchen King Masala",         "Powder"),
    ("Kulambu Chilli Powder",       "Powder"),
    ("Mutton Masala",               "Powder"),
    ("Pepper Powder",               "Powder"),
    ("Sambar Powder",               "Powder"),
    ("Turmeric Powder",             "Powder"),
    ("Vathal Kulambu Masala",       "Powder"),
    # Provisions
    ("Ajinomotto",                  "Provisions"),
    ("Appalam",                     "Provisions"),
    ("Aval Thin",                   "Provisions"),
    ("Baking Soda",                 "Provisions"),
    ("Biriyani Leaf",               "Provisions"),
    ("Black Sundal",                "Provisions"),
    ("Cashew",                      "Provisions"),
    ("Cofee",                       "Provisions"),
    ("Crystal Salt",                "Provisions"),
    ("Dry Grapes",                  "Provisions"),
    ("Elachi",                      "Provisions"),
    ("Groundnut",                   "Provisions"),
    ("Jam",                         "Provisions"),
    ("Jathikkai",                   "Provisions"),
    ("Jathipathri",                 "Provisions"),
    ("Javvarisi",                   "Provisions"),
    ("Kadala Paruppu",              "Provisions"),
    ("Kadugu",                      "Provisions"),
    ("Kal Paasi",                   "Provisions"),
    ("Kasa Kasa",                   "Provisions"),
    ("Kollu Paruppu",               "Provisions"),
    ("Krambu",                      "Provisions"),
    ("Maratti Mokku",               "Provisions"),
    ("Milaku",                      "Provisions"),
    ("Pacha Pattani",               "Provisions"),
    ("Pacha Payiru",                "Provisions"),
    ("Pasi Paruppu",                "Provisions"),
    ("Patta",                       "Provisions"),
    ("Perungayam Katti",            "Provisions"),
    ("Perungayam Powder",           "Provisions"),
    ("Pickle",                      "Provisions"),
    ("Pottu Kadalai",               "Provisions"),
    ("Roja Mokku",                  "Provisions"),
    ("Saa Jeera",                   "Provisions"),
    ("Sombu",                       "Provisions"),
    ("Soya Big",                    "Provisions"),
    ("Soya Small",                  "Provisions"),
    ("Soya Sticks",                 "Provisions"),
    ("Star Anise (Annachi Poo)",    "Provisions"),
    ("Sugar",                       "Provisions"),
    ("Sunda Vadagam (Vathal)",      "Provisions"),
    ("Surul Patta",                 "Provisions"),
    ("Table Salt",                  "Provisions"),
    ("Thatta Payiru",               "Provisions"),
    ("Tuvaram Paruppu",             "Provisions"),
    ("Ulundam Paruppu",             "Provisions"),
    ("Urunda Vellam",               "Provisions"),
    ("Vada Paruppu",                "Provisions"),
    ("Vara Malli",                  "Provisions"),
    ("Vara Milaga",                 "Provisions"),
    ("Vendayam",                    "Provisions"),
    ("White Sundal",                "Provisions"),
    ("Zeeragam",                    "Provisions"),
    # Flour
    ("Arisi Maavu",                 "Flour"),
    ("Atta",                        "Flour"),
    ("Corn Flour",                  "Flour"),
    ("Kadala Maavu",                "Flour"),
    ("Kilangu Maavu",               "Flour"),
    ("Maida",                       "Flour"),
    ("Ragi Maavu",                  "Flour"),
    # Oil
    ("Coconut Oil",                 "OIL"),
    ("Ghee",                        "OIL"),
    ("Gingely Oil",                 "OIL"),
    ("Groundnut Oil",               "OIL"),
    ("Palm Oil",                    "OIL"),
    ("Vanaspathy",                  "OIL"),
    # Rava / Noodles
    ("Noodles",                     "Rava, Noodles"),
    ("Semiya",                      "Rava, Noodles"),
    ("Sevai Dry",                   "Rava, Noodles"),
    ("White Ravai",                 "Rava, Noodles"),
    # Sauces
    ("Green Chilli Sauce",          "Sauces"),
    ("Red Chilli Sauce",            "Sauces"),
    ("Soy Sauce",                   "Sauces"),
    ("Tomato Sauce",                "Sauces"),
    # Rice
    ("Basmati Rice",                "Rice"),
    ("Idly Rice",                   "Rice"),
    ("Raw Rice",                    "Rice"),
    ("Rice",                        "Rice"),
    ("Zeeraga Samba",               "Rice"),
    # Market
    ("Broken Cashew",               "Market"),
    ("Ginger",                      "Market"),
    ("Lemon Salt",                  "Market"),
    ("Pal Poondu",                  "Market"),
    ("Puli",                        "Market"),
    # Cleaning
    ("Metal Scrub",                 "Cleaning Items"),
    ("Scrub",                       "Cleaning Items"),
    ("Surf Quick Wash Powder 10rs", "Cleaning Items"),
    ("Vim Bar",                     "Cleaning Items"),
    # Delivery
    ("Chicken",                     "Delivery"),
    ("Curd",                        "Delivery"),
    ("Egg",                         "Delivery"),
    ("Idiyappam",                   "Delivery"),
    ("Milk",                        "Delivery"),
    ("Mushroom",                    "Delivery"),
]


# ── Seeding helpers ───────────────────────────────────────────

def _seed_simple(session, model, name_field, values, label):
    """Seed a simple lookup table — skips values that already exist."""
    existing = {getattr(r, name_field) for r in session.query(model).all()}
    added = 0
    for v in values:
        if v not in existing:
            session.add(model(**{name_field: v}))
            added += 1
    session.flush()
    print(f"  {label}: {added} added, {len(existing)} already existed.")


def seed_all():
    """Seed all reference data. Safe to run multiple times."""
    print("\nSeeding default data into PostgreSQL...")
    print("=" * 50)

    with get_session() as session:
        try:
            # Reference tables
            _seed_simple(session, Category,    "name", DEFAULT_CATEGORIES,    "Categories   ")
            _seed_simple(session, Unit,        "name", DEFAULT_UNITS,         "Units        ")
            _seed_simple(session, Brand,       "name", DEFAULT_BRANDS,        "Brands       ")
            _seed_simple(session, Vendor,      "name", DEFAULT_VENDORS,       "Vendors      ")
            _seed_simple(session, PaymentType, "name", DEFAULT_PAYMENT_TYPES, "Payment Types")

            # Stock taking reason types
            existing_reasons = {r.reason_type for r in session.query(StockTakingReasonType).all()}
            added = 0
            for reason in DEFAULT_SHORTAGE_REASONS:
                if reason not in existing_reasons:
                    session.add(StockTakingReasonType(reason_type=reason, direction="shortage"))
                    added += 1
            for reason in DEFAULT_SURPLUS_REASONS:
                if reason not in existing_reasons:
                    session.add(StockTakingReasonType(reason_type=reason, direction="surplus"))
                    added += 1
            session.flush()
            print(f"  Reason Types  : {added} added, {len(existing_reasons)} already existed.")

            # Items — link to category by name
            category_map = {c.name: c.id for c in session.query(Category).all()}
            existing_items = {i.name for i in session.query(Item).all()}
            added = 0
            for item_name, cat_name in DEFAULT_ITEMS:
                if item_name not in existing_items:
                    session.add(Item(
                        name=item_name,
                        category_id=category_map.get(cat_name),
                    ))
                    added += 1
            session.flush()
            print(f"  Items         : {added} added, {len(existing_items)} already existed.")

            session.commit()
            print("=" * 50)
            print("✅  All seed data committed successfully.")

        except Exception as e:
            session.rollback()
            print(f"❌  Seeding failed: {e}")
            raise


if __name__ == "__main__":
    seed_all()

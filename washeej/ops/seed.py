"""Demonstration data. Everything is SYNTHETIC: customers come from the dataset's public tables, users and company
contacts are made up (reserved `.example` addresses, impossible phone numbers).

  DATABASE_URL=... WASHEEJ_SEED_PASSWORD=... python -m washeej.ops.seed

The password for the demonstration accounts comes from the environment; none is written in the repository.
Repeating the command adds nothing twice and does not change existing passwords.
"""
from __future__ import annotations

import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from washeej.api.auth import hash_password
from washeej.ops import db
from washeej.ops.models import Contact, Customer, Grant, MonthlyRecord, Sector, Team, TeamMember, User, now
from washeej.team.context import read_public

DOMAIN = "washeej.example"
# data value -> (English, Arabic, group named in the product brief)
SECTORS = {
    "food_restaurants": ("Food and beverages", "الأغذية والمشروبات", "food_and_beverages"),
    "logistics": ("Logistics and transportation", "الخدمات اللوجستية والنقل", "logistics_and_transport"),
    "retail": ("Retail", "التجزئة", "retail"),
    "construction": ("Construction", "المقاولات", "construction"),
    "manufacturing": ("Manufacturing", "التصنيع", "manufacturing"),
    "wholesale": ("Wholesale", "تجارة الجملة", "other"),
    "healthcare": ("Healthcare", "الرعاية الصحية", "other"),
    "technology": ("Technology", "التقنية", "other"),
    "real_estate": ("Real estate", "العقارات", "other"),
}
STAFF = [("admin", "System administrator (demo)", "admin", []),
         ("supervisor", "Team supervisor (demo)", "supervisor", []),
         ("analyst", "Banking analyst (demo)", "analyst", [("sector", "food_restaurants"), ("sector", "retail")]),
         ("junior.food", "Junior team member, food (demo)", "junior", [("sector", "food_restaurants")]),
         ("junior.logistics", "Junior team member, logistics (demo)", "junior", [("sector", "logistics")])]
PEOPLE = [("Representative A", "Finance director", "Finance"), ("Representative B", "Treasury manager", "Treasury")]


def _get_or_add(s: Session, model, where: dict, values: dict):
    row = s.scalars(select(model).filter_by(**where)).first()
    if row is None:
        row = model(**where, **values)
        s.add(row)
        s.flush()
    return row


def seed(s: Session, dataset: str, password: str) -> None:
    if len(password) < 10:
        raise ValueError("WASHEEJ_SEED_PASSWORD must have at least 10 characters")
    frames = read_public(dataset)
    sectors = {code: _get_or_add(s, Sector, dict(code=code), dict(name_en=en, name_ar=ar, group_name=group))
               for code, (en, ar, group) in SECTORS.items()}
    customers = {c.customer_ref: c for c in s.scalars(select(Customer).where(Customer.dataset == dataset))}
    for r in frames["customers"].itertuples():
        if r.customer_id not in customers:
            customers[r.customer_id] = c = Customer(dataset=dataset, customer_ref=r.customer_id, name=str(r.company_name),
                                                    sector_id=sectors[r.sector].id, size_band=str(r.size_band), rm_code=str(r.rm_id))
            s.add(c)
    s.flush()

    have = set(s.execute(select(MonthlyRecord.customer_id, MonthlyRecord.month)).all())
    cols = ("inflow_amount", "outflow_amount", "payroll_amount", "avg_balance", "digital_logins", "active_users")
    for r in frames["monthly"].itertuples():
        key = (customers[r.customer_id].id, r.month.date())
        if key not in have:
            values = {k: (None if getattr(r, k) != getattr(r, k) else float(getattr(r, k))) for k in cols}      # NaN stays missing
            s.add(MonthlyRecord(customer_id=key[0], month=key[1], **values))

    hashed = hash_password(password)
    rm_codes = sorted({c.rm_code for c in customers.values()})
    people = STAFF + [(f"rm{code[-3:]}", f"Relationship manager {code} (demo)", "rm", [("portfolio", code)]) for code in rm_codes]
    users = {}
    for handle, name, role, grants in people:
        users[handle] = u = _get_or_add(s, User, dict(email=f"{handle}@{DOMAIN}"), dict(name=name, role=role, password_hash=hashed))
        for kind, value in grants:
            _get_or_add(s, Grant, dict(user_id=u.id, kind=kind, value=value), {})
    team = _get_or_add(s, Team, dict(name="Corporate relationships (demo)"), dict(supervisor_id=users["supervisor"].id))
    for handle, u in users.items():
        if u.role in ("rm", "junior"):
            _get_or_add(s, TeamMember, dict(team_id=team.id, user_id=u.id), {})

    stamped = now()
    for n, (ref, c) in enumerate(sorted(customers.items())):
        for k, (person, position, department) in enumerate(PEOPLE):
            _get_or_add(s, Contact, dict(customer_id=c.id, position=position),
                        dict(name=f"{person}, {ref}", department=department, email=f"{department.lower()}@{ref.lower()}.example",
                             phone=f"+966 00 {n:03d} {k:04d}", verified_at=stamped, verified_by=users["admin"].id))
    s.flush()


def main() -> int:
    url, password = os.environ.get("DATABASE_URL"), os.environ.get("WASHEEJ_SEED_PASSWORD", "")
    if not url or not password:
        print("set DATABASE_URL and WASHEEJ_SEED_PASSWORD")
        return 2
    dataset = os.environ.get("WASHEEJ_DATASET", "team_v1")
    engine = db.make_engine(url)
    with db.sessions(engine).begin() as s:
        seed(s, dataset, password)
        print(f"seeded {dataset}: demo accounts are <name>@{DOMAIN} (admin, supervisor, analyst, junior.food, junior.logistics, rm001...)")
    engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())

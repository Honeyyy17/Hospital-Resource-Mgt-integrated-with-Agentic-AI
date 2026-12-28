"""Idempotent reference data. This script never creates user accounts."""

import os
import sys

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from database.models import Permission, Role, RolePermission
from mediflow_shared.rbac import PERMISSIONS, ROLE_PERMISSIONS, ROLES


def seed_reference_data(session: Session) -> None:
    roles = {name: Role(name=name, description=f"{name} role") for name in ROLES}
    existing_roles = {row.name: row for row in session.scalars(select(Role))}
    for name, role in roles.items():
        if name not in existing_roles:
            session.add(role)
        else:
            roles[name] = existing_roles[name]
    session.flush()

    permissions = {code: Permission(code=code, description=code) for code in PERMISSIONS}
    existing_permissions = {row.code: row for row in session.scalars(select(Permission))}
    for code, permission in permissions.items():
        if code not in existing_permissions:
            session.add(permission)
        else:
            permissions[code] = existing_permissions[code]
    session.flush()

    existing_links = {(link.role_id, link.permission_id) for link in session.scalars(select(RolePermission))}
    for role_name, codes in ROLE_PERMISSIONS.items():
        role = roles[role_name]
        for code in codes:
            permission = permissions[code]
            key = (role.id, permission.id)
            if key not in existing_links:
                session.add(RolePermission(role_id=role.id, permission_id=permission.id))
    session.commit()


def main() -> int:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is required. No default database is used.", file=sys.stderr)
        return 2
    engine = create_engine(database_url)
    with Session(engine) as session:
        seed_reference_data(session)
    print("Seeded roles and permissions. No staff or patient accounts were created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

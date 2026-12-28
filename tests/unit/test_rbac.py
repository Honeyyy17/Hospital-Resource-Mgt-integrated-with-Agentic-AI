from mediflow_shared.rbac import PERMISSIONS, ROLE_PERMISSIONS, ROLES, permissions_for


def test_roles_match_the_product_catalogue():
    assert ROLES == (
        "SUPER_ADMIN",
        "ADMIN",
        "DOCTOR",
        "NURSE",
        "RESOURCE_MANAGER",
        "OPERATIONS_MANAGER",
        "RECEPTIONIST",
        "PATIENT",
    )


def test_every_permission_is_granted_and_known():
    granted = set().union(*ROLE_PERMISSIONS.values())
    assert granted == set(PERMISSIONS)
    for codes in ROLE_PERMISSIONS.values():
        assert codes <= set(PERMISSIONS)


def test_admin_holds_every_permission_and_patient_does_not_hold_staff_powers():
    assert ROLE_PERMISSIONS["ADMIN"] == frozenset(PERMISSIONS)
    forbidden = {
        "staff.manage",
        "audit.read",
        "settings.manage",
        "beds.assign",
        "approvals.review_clinical",
        "approvals.review_resource",
        "oxygen.manage",
    }
    assert ROLE_PERMISSIONS["PATIENT"].isdisjoint(forbidden)
    assert ROLE_PERMISSIONS["RECEPTIONIST"].isdisjoint({"beds.assign", "staff.manage", "audit.read"})
    assert "oxygen.manage" not in ROLE_PERMISSIONS["NURSE"]
    assert "staff.manage" not in ROLE_PERMISSIONS["DOCTOR"]


def test_unknown_role_is_rejected():
    try:
        permissions_for("SUPERUSER")
    except ValueError as exc:
        assert "SUPERUSER" in str(exc)
    else:
        raise AssertionError("unknown role was accepted")

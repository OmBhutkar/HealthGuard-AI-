"""
utils/auth_helpers.py — Super admin detection and data scope helpers.
"""

from typing import Optional

ADMIN_USERNAME = "Healthguard_AI"
import os
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
ADMIN_USER_ID = "ADMIN"

SIGNUP_ROLES = [
    "Caretaker",
    "Doctor",
    "Patient",
    "Family Member",
]


def is_super_admin(user: Optional[dict]) -> bool:
    """True for the built-in system administrator account."""
    if not user:
        return False
    return (
        user.get("user_id") == ADMIN_USER_ID
        or user.get("username") == ADMIN_USERNAME
    )


def get_caregiver_scope(user: dict) -> Optional[str]:
    """
    Return caregiver_id to filter data, or None for all records (super admin).
    """
    if is_super_admin(user):
        return None
    return user.get("user_id")


def resolve_write_caregiver_id(user: dict, patient_id: Optional[str] = None) -> str:
    """Caregiver id for database writes (admin uses patient's owner)."""
    if is_super_admin(user) and patient_id:
        from utils.database import get_patient_by_id
        patient = get_patient_by_id(patient_id)
        if patient:
            return patient["caregiver_id"]
    return user.get("user_id", ADMIN_USER_ID)

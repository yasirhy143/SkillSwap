"""
Centralized authentication and authorization module for SkillSwap.

Pure database-driven Role-Based Access Control (RBAC).
Admin status is determined solely by the 'role' field in Firestore users/{uid}.
No email addresses or UIDs are hardcoded in source — all configuration lives
in the database or environment variables for first-time setup only.
"""
import os
from flask import session, g
from .firebase_config import db


def is_admin(user_id=None):
    """
    Check if the current user (or specified user) is an admin.
    Reads the 'role' field from Firestore users/{uid}. That is the ONLY source of truth.
    """
    if user_id is None:
        user_id = session.get('user_id')
    if not user_id:
        return False

    # Per-request caching
    cache_key = f'admin_check_{user_id}'
    if hasattr(g, '_admin_cache') and cache_key in g._admin_cache:
        return g._admin_cache[cache_key]
    if not hasattr(g, '_admin_cache'):
        g._admin_cache = {}

    try:
        user_doc = db.collection('users').document(user_id).get()
        if user_doc.exists:
            result = user_doc.to_dict().get('role') == 'admin'
            g._admin_cache[cache_key] = result
            return result
    except Exception:
        pass

    g._admin_cache[cache_key] = False
    return False


def get_user_role(user_id=None):
    """
    Get the role of the current user (or specified user).
    Returns 'admin', 'user', or None if not found.
    """
    if user_id is None:
        user_id = session.get('user_id')
    if not user_id:
        return None

    try:
        user_doc = db.collection('users').document(user_id).get()
        if user_doc.exists:
            return user_doc.to_dict().get('role', 'user')
    except Exception:
        pass

    return 'user'


def set_user_role(user_id, role='admin'):
    """
    Set a user's role in Firestore.
    Safe to call — will not break existing user data (uses merge=True).
    """
    try:
        db.collection('users').document(user_id).set(
            {'role': role},
            merge=True
        )
        return True
    except Exception:
        return False


def migrate_admin_roles():
    """
    One-time migration: ensures at least one admin exists in the database.

    On first run (no admin in DB):
      - Looks for ADMIN_EMAIL env var
      - If a user with that email exists in Firestore, promotes them to admin
      - If no such user exists, creates a placeholder Firestore doc so they
        can sign up through the app and become admin automatically

    Safe to call multiple times (idempotent). Only acts when zero admins exist.
    """
    try:
        admins = list(
            db.collection('users').where('role', '==', 'admin').limit(1).stream()
        )
    except Exception:
        return 0

    if admins:
        return 0

    admin_email = os.environ.get('ADMIN_EMAIL', '').strip().lower()
    if not admin_email:
        return 0

    try:
        existing = list(
            db.collection('users').where('email', '==', admin_email).limit(1).stream()
        )
    except Exception:
        return 0

    if existing:
        doc = existing[0]
        if doc.to_dict().get('role') != 'admin':
            set_user_role(doc.id, 'admin')
            print(f"[Auth] Promoted {admin_email} to admin (from ADMIN_EMAIL env var).")
            return 1
    else:
        placeholder_uid = f"admin_{admin_email.split('@')[0]}"
        db.collection('users').document(placeholder_uid).set({
            'email': admin_email,
            'role': 'admin',
            'name': 'Admin',
            'isPlaceholder': True,
        }, merge=True)
        print(f"[Auth] Created placeholder admin doc for {admin_email}.")
        print(f"[Auth] Sign up with this email through the app to activate admin access.")
        return 1

    return 0


def create_admin_account(name, email, password):
    """
    Create a full admin account (Firebase Auth + Firestore).
    Used by seed.py for initial setup.

    Returns: (success: bool, uid: str or error: str)
    """
    import firebase_admin
    from firebase_admin import auth as fb_auth

    try:
        user = fb_auth.get_user_by_email(email)
        set_user_role(user.uid, 'admin')
        db.collection('users').document(user.uid).set({
            'name': name,
            'email': email,
            'role': 'admin',
        }, merge=True)
        print(f"[Admin] Promoted existing user {email} to admin (UID: {user.uid})")
        return True, user.uid
    except fb_auth.UserNotFoundError:
        pass

    try:
        user = fb_auth.create_user(email=email, password=password, display_name=name)
        db.collection('users').document(user.uid).set({
            'uid': user.uid,
            'name': name,
            'email': email,
            'role': 'admin',
            'photo_url': '/static/default-profile.png',
            'offeredSkill': [],
            'wantedSkill': [],
            'skills': [],
            'bio': 'Platform administrator',
            'swapCount': 0,
            'coins': 0,
        })
        print(f"[Admin] Created admin account: {email} (UID: {user.uid})")
        return True, user.uid
    except Exception as e:
        print(f"[Admin] Failed to create admin account: {e}")
        return False, str(e)

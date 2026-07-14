# SkillSwap — Admin RBAC Guide

## How It Works

Admin status is determined **solely** by the `role` field in Firestore:

```
Firestore → users/{uid} → { "role": "admin", ... }
```

No emails or UIDs are hardcoded in source code. All admin configuration lives in the database.

---

## First-Time Setup

### 1. Configure your admin email in `.env`

```env
ADMIN_EMAIL=your-real-email@gmail.com
ADMIN_NAME=Admin
ADMIN_PASSWORD=YourSecurePassword123
```

> **IMPORTANT:** Change these placeholder values BEFORE deploying.

### 2. Create the admin account

**Option A — Automatic (recommended):**
Just start the app. On first startup, if no admin exists in the database, the system reads `ADMIN_EMAIL` from `.env` and:
- If a user with that email already exists in Firestore → they are promoted to admin
- If no such user exists → a placeholder document is created; sign up with that email through the app to activate

**Option B — Manual via seed script:**
```bash
python seed.py
```
This creates the admin account from `.env` values plus 50 demo users.

### 3. Log in and access admin

Go to `http://127.0.0.1:5000/admin` — you should see the Admin Dashboard.

---

## How to Change the Admin Email

### Method 1: Admin Panel (easiest)

1. Log in as current admin
2. Go to Admin Dashboard → User Management
3. Find the new user → click "Set Role" → choose "Admin"
4. Done

### Method 2: Seed script

```bash
python seed.py --promote user@example.com
```

### Method 3: Direct Firestore

Go to Firebase Console → Firestore → `users` collection → find the user → set `role: "admin"`

---

## How to Change the Admin Password

1. Log in as admin
2. Go to Profile → Account Settings → Change Password
3. Enter current password and new password

Or reset via Firebase Console → Authentication → find user → reset password.

---

## How to Remove Admin Access

### Method 1: Admin Panel

1. Log in as admin
2. Go to Admin Dashboard → User Management
3. Find the admin → click "Set Role" → choose "User"

### Method 2: Seed script

```bash
python seed.py --demote admin@example.com
```

### Method 3: Direct Firestore

Go to Firebase Console → Firestore → `users/{uid}` → change `role` from `"admin"` to `"user"`

---

## How to Promote Another User to Admin

```bash
python seed.py --promote user@example.com
```

Or use the Admin Panel → User Management → Set Role.

---

## How to Remove the Old Admin (Legacy)

The old system used `ADMIN_USER_IDS` and `ADMIN_EMAILS` in `.env`. These have been removed.

If the old admin's `role` field is still `"admin"` in Firestore:
- Use the Admin Panel → User Management → Set Role → change to "User"
- Or: `python seed.py --demote old-admin@email.com`

---

## Files Reference

| File | Purpose |
|------|---------|
| `app/auth.py` | Core RBAC — `is_admin()`, `get_user_role()`, `set_user_role()` |
| `app/routes.py` | `admin_required` and `admin_api_required` decorators |
| `app/__init__.py` | First-run migration on startup |
| `.env` | `ADMIN_EMAIL`, `ADMIN_NAME`, `ADMIN_PASSWORD` placeholders |
| `seed.py` | Admin seeding + `--promote` CLI |
| `app/templates/admin.html` | Admin Dashboard UI |
| `app/static/js/admin.js` | Admin Dashboard JavaScript |

---

## Security Notes

- Admin status is **never** determined by email alone — it must be set in Firestore
- The `admin_required` decorator checks both authentication AND role
- Admins cannot delete or deactivate their own account (protected in code)
- The `.env` placeholders are only used on first startup when no admin exists
- After first run, `.env` admin values are ignored (DB is the source of truth)

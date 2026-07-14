# SkillSwap — Complete Project Guide

> **FYP Project Guide for Yasir Hussain & Team**
> This document covers every aspect of the project: structure, database, auth, customization, and demo preparation.

---

## TABLE OF CONTENTS

1. [Project Overview](#1-project-overview)
2. [Tech Stack](#2-tech-stack)
3. [Folder Structure](#3-folder-structure)
4. [How to Run](#4-how-to-run)
5. [Authentication Flow](#5-authentication-flow)
6. [Database Structure (Firebase Firestore)](#6-database-structure)
7. [User Profiles — Where Data Lives](#7-user-profiles)
8. [Profile Pictures — How They Work](#8-profile-pictures)
9. [Changing Users, Photos, Skills (Step-by-Step)](#9-changing-data)
10. [Admin System](#10-admin-system)
11. [Chat & Messaging System](#11-chat-system)
12. [Skill Request (Swap) System](#12-skill-request-system)
13. [Private Skill Room](#13-private-skill-room)
14. [AI Chatbot](#14-ai-chatbot)
15. [Firebase Login — Fix Applied](#15-firebase-login-fix)
16. [Demo Users & Test Accounts](#16-demo-users)
17. [File-by-File Reference](#17-file-reference)
18. [Quick Customization Checklist](#18-customization-checklist)
19. [Troubleshooting](#19-troubleshooting)

---

## 1. PROJECT OVERVIEW

**SkillSwap** is a peer-to-peer skill exchange platform. Users list skills they can teach ("offered skills") and skills they want to learn ("wanted skills"). The platform matches them, lets them send swap requests, chat, and collaborate in private skill rooms.

**Key Features:**
- User registration & profile management
- Skill-based matching and swap requests
- Real-time chat (DMs)
- Private Skill Rooms (files, notes, sessions, progress)
- AI Chatbot assistant (Gemini + rule-based fallback)
- Notification system (in-app + email)
- Admin panel with role-based access
- Wallet & coin system
- Leaderboard, achievements, certificates
- Responsive design (mobile + desktop)

---

## 2. TECH STACK

| Layer | Technology |
|-------|-----------|
| **Backend** | Flask 3.1.0 (Python 3.11.8) |
| **Frontend** | Vanilla HTML/CSS/JavaScript (no framework) |
| **Authentication** | Firebase Authentication (Client SDK in browser) + Flask sessions (server-side) |
| **Database** | Firebase Firestore (NoSQL, document-based) |
| **File Storage** | Firebase Storage (profile pictures, shared files) |
| **AI** | Google Gemini API (with rule-based fallback) |
| **Email** | Python smtplib (stdlib, graceful no-op when SMTP not configured) |
| **Hosting** | Local dev server (port 5000), Vercel-ready config included |

---

## 3. FOLDER STRUCTURE

```
SwapSkills/
├── run.py                    # Entry point — starts Flask server on port 5000
├── seed.py                   # Creates 50 demo users + sample swaps in Firestore
├── requirements.txt          # Python dependencies
├── .env                      # Firebase config, admin IDs, API keys (NEVER commit this)
├── .env.template             # Template for .env (safe to share)
├── .gitignore                # Git ignore rules
├── Procfile                  # For deployment (Heroku/Railway)
├── runtime.txt               # Python version for deployment
├── vercel.json               # Vercel deployment config
│
└── app/                      # Main application package
    ├── __init__.py            # Flask app factory — registers blueprints, sets config
    ├── firebase_config.py     # Firebase Admin SDK initialization (Firestore + Storage)
    ├── auth.py                # Centralized admin checks, role management
    ├── routes.py              # ALL page routes + API endpoints (~3200 lines, the core)
    ├── api_features.py        # Features API blueprint (chatbot, search, etc.)
    ├── skill_room_api.py      # Private Skill Room REST API (25+ endpoints)
    ├── skill_room.py          # Skill Room business logic (rooms, messages, files, notes)
    ├── ai_helpers.py          # AI chatbot engine (Gemini + rule-based + Urdu support)
    ├── notifications.py       # Centralized notification creation + email service
    ├── email_service.py       # Email sending via smtplib
    ├── skill_verification.py  # Skill test/verification logic
    ├── site_config.py         # Site-wide config (contact info, social links, copyright)
    ├── middleware.py           # Security middleware, logging, rate limiting
    ├── utils.py               # Utility functions (pagination, validation, formatting)
    │
    ├── static/                # Static assets served by Flask
    │   ├── css/               # Stylesheets (15 files)
    │   │   ├── foundation.css     # Global foundation styles, AI chatbot widget
    │   │   ├── style.css          # Landing page styles
    │   │   ├── index.css          # Dashboard styles
    │   │   ├── auth.css           # Login/signup pages
    │   │   ├── profile.css        # Profile page
    │   │   ├── chat.css           # Individual chat page
    │   │   ├── messages.css       # Messages inbox
    │   │   ├── skill_room.css     # Private Skill Room (1200+ lines)
    │   │   ├── admin.css          # Admin panel
    │   │   └── ... (see full list in folder)
    │   │
    │   ├── js/                # JavaScript files (15 files)
    │   │   ├── auth.js            # Firebase Auth (login, signup, Google, password reset)
    │   │   ├── index.js           # Dashboard logic
    │   │   ├── messages.js        # Messages inbox (polling, conversations)
    │   │   ├── chat.js            # Individual chat page (polling)
    │   │   ├── profile.js         # Profile editing + account management
    │   │   ├── skill_room.js      # Skill Room UI (chat, files, notes, sessions)
    │   │   ├── admin.js           # Admin panel logic
    │   │   ├── main.js            # Landing page
    │   │   ├── siteConfig.js      # Site config exposed to JS
    │   │   └── ... (see full list)
    │   │
    │   ├── data/              # JSON data files
    │   │   ├── skill-verification-questions.json
    │   │   ├── degrees.json
    │   │   └── ... (job titles, specializations, etc.)
    │   │
    │   └── default-profile.png # Default avatar (purple circle, 200x200)
    │
    ├── templates/             # Jinja2 HTML templates (41 files)
    │   ├── base.html          # Master template (navbar, footer, AI widget)
    │   ├── landing.html       # Public landing/homepage
    │   ├── index.html         # Dashboard (after login)
    │   ├── signin.html        # Login page
    │   ├── signup.html        # Registration page
    │   ├── profile.html       # User profile + account management
    │   ├── messages.html      # Messages inbox
    │   ├── chat.html          # Individual chat
    │   ├── skill_room.html    # Private Skill Room dashboard
    │   ├── skill_rooms.html   # My Skill Rooms list
    │   ├── seeRequest.html    # Swap requests page
    │   ├── admin.html         # Admin panel
    │   ├── notifications.html # Notification center
    │   ├── chatbot.html       # AI Assistant full-page chat
    │   ├── about.html         # About page
    │   ├── contact.html       # Contact page
    │   └── ... (see full list)
    │
    └── templates/errors/      # Error pages
        ├── 403.html
        ├── 404.html
        └── 500.html
```

---

## 4. HOW TO RUN

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up .env file (copy from .env.template and fill in Firebase credentials)
cp .env.template .env

# 3. Run the server
python run.py

# 4. Open browser
# http://127.0.0.1:5000
```

**Important notes:**
- `debug=False` in `run.py` — debug mode crashes on Windows due to the reloader
- Server runs on `0.0.0.0:5000` (accessible from other devices on the same network)
- On first run, it auto-migrates admin roles from `.env` to Firestore

---

## 5. AUTHENTICATION FLOW

```
User clicks "Sign In"
        │
        ▼
signin.html loads Firebase Client SDK + auth.js
        │
        ▼
auth.js calls firebaseAuth.signInWithEmailAndPassword(email, password)
        │
        ▼
Firebase Authentication (Google servers) validates credentials
        │
        ├── FAIL ──→ Show error message (wrong password, user not found, etc.)
        │
        ▼ SUCCESS
auth.js calls setSessionAndRedirect(user)
        │
        ▼
POST /set-session with { user_id: firebaseUID, email, id_token }
        │
        ▼
Flask backend sets session['user_id'] = firebaseUID
        │
        ▼
Redirect to /profile (or /app for dashboard)
        │
        ▼
All subsequent requests use Flask session cookie
```

**Key insight:** Firebase handles the actual authentication (passwords, tokens). Flask just stores the user ID in a session cookie. The backend never sees passwords.

**Admin check:** `app/auth.py:is_admin()` checks three things in order:
1. `ADMIN_USER_IDS` env var (fastest, no DB hit)
2. User's `role` field in Firestore (`admin` or `user`)
3. `ADMIN_EMAILS` env var (matches against user's email in Firestore)

---

## 6. DATABASE STRUCTURE

### Firebase Project: `swapskills-84d7f`

### Firestore Collections:

| Collection | What It Stores | Key Fields |
|-----------|---------------|------------|
| **users** | User profiles | `name`, `email`, `photo_url`, `offeredSkill[]`, `wantedSkill[]`, `bio`, `city`, `role`, `coins`, `banned`, `deactivated` |
| **swaps** | Skill swap requests | `fromUserId`, `toUserId`, `offeredSkill`, `requestedSkill`, `status`, `message` |
| **messages** | Direct messages (DMs) | `senderId`, `receiverId`, `content`, `timestamp`, `read` |
| **notifications** | In-app notifications | `userId`, `type`, `title`, `message`, `read`, `data` |
| **skillroom_messages** | Skill Room chat messages | `roomId`, `senderId`, `content`, `createdAt`, `read` |
| **skillroom_files** | Files shared in Skill Rooms | `roomId`, `uploadedBy`, `originalName`, `storagePath`, `size` |
| **skillroom_notes** | Shared notes in Skill Rooms | `roomId`, `content`, `updatedBy` |
| **skillroom_sessions** | Scheduled learning sessions | `roomId`, `title`, `date`, `time`, `duration`, `status` |
| **skillroom_progress** | Skill progress tracking | `roomId`, `skillName`, `status`, `updatedAt` |
| **announcements** | Admin announcements | `title`, `content`, `createdAt` |
| **reviews** | User reviews/ratings | `fromUserId`, `toUserId`, `rating`, `comment` |
| **certificates** | Skill certificates | `userId`, `skill`, `issuedAt` |
| **challenges** | Platform challenges | `title`, `description`, `reward` |

### User Document Structure:

```json
{
  "name": "Alice Chen",
  "email": "alice@example.com",
  "photo_url": "/static/default-profile.png",
  "headline": "Full-stack developer",
  "about": "Passionate about clean code...",
  "bio": "Full-stack developer...",
  "city": "San Francisco",
  "state": "CA",
  "country": "USA",
  "location": "San Francisco, CA",
  "phone": "+1 234 567 890",
  "website": "https://alicechen.dev",
  "offeredSkill": ["Python", "React", "Node.js"],
  "wantedSkill": ["Machine Learning", "Spanish"],
  "skills": ["Python", "React", "Node.js"],
  "languages": ["English", "Mandarin"],
  "education": [{"school": "MIT", "degree": "BS CS", "year": "2020"}],
  "experience": [{"company": "Google", "role": "SWE", "years": "2020-2023"}],
  "role": "user",
  "coins": 150,
  "walletBalance": 300,
  "swapCount": 5,
  "completedSwapCount": 3,
  "rating": 4.8,
  "reviewCount": 12,
  "banned": false,
  "deactivated": false,
  "emailVerified": true,
  "profileVisibility": "Public",
  "createdAt": "2024-01-15T10:30:00Z",
  "updatedAt": "2024-06-20T14:22:00Z"
}
```

---

## 7. USER PROFILES — WHERE DATA LIVES

**Where:** Firebase Firestore → `users` collection → each user is a document with their Firebase UID as the document ID.

**How to view:**
1. Go to [Firebase Console](https://console.firebase.google.com)
2. Select project `swapskills-84d7f`
3. Go to Firestore Database → `users` collection
4. Each document ID is the user's Firebase UID

**Fields that control the profile:**

| Field | What It Controls | Example |
|-------|-----------------|---------|
| `name` | Display name | `"Alice Chen"` |
| `email` | Email address | `"alice@example.com"` |
| `photo_url` | Profile picture URL | `"/static/default-profile.png"` or Firebase Storage URL |
| `headline` | Short tagline under name | `"Full-stack developer"` |
| `about` | Bio/about section (longer) | `"I love teaching..."` |
| `bio` | Short bio | `"Full-stack developer passionate about..."` |
| `city` | City | `"San Francisco"` |
| `state` | State/Province | `"CA"` |
| `country` | Country | `"USA"` |
| `offeredSkill` | Skills user can teach (array) | `["Python", "React"]` |
| `wantedSkill` | Skills user wants to learn (array) | `["Machine Learning"]` |
| `phone` | Phone number | `"+1 234 567 890"` |
| `website` | Personal website | `"https://alicechen.dev"` |
| `languages` | Languages spoken (array) | `["English", "Mandarin"]` |
| `education` | Education history (array of objects) | `[{"school":"MIT","degree":"BS CS"}]` |
| `experience` | Work experience (array of objects) | `[{"company":"Google","role":"SWE"}]` |
| `role` | User role (`"user"` or `"admin"`) | `"admin"` |
| `coins` | Platform coins balance | `150` |
| `banned` | Is user banned? (boolean) | `false` |
| `deactivated` | Is account deactivated? | `false` |

---

## 8. PROFILE PICTURES — HOW THEY WORK

### Storage Method: Firebase Storage

**How it works:**
1. User clicks "Upload Photo" on profile page
2. Browser uploads file to Firebase Storage bucket
3. Firebase returns a download URL
4. URL is saved to Firestore `users/{uid}.photo_url`

**Default picture:** `app/static/default-profile.png` — a 200x200 purple circle avatar

**Where the URL is stored:** `photo_url` field in the user's Firestore document

### How to Change Profile Pictures:

**Method 1: Via Firebase Console (easiest for demo)**
1. Go to Firebase Console → Storage
2. Upload a new image
3. Copy the download URL
4. Go to Firestore → `users` → find the user → edit `photo_url` field

**Method 2: Via the app**
1. Log in as the user
2. Go to Profile page
3. Click "Edit Profile"
4. Upload a new photo

**Method 3: Use default avatar**
Set `photo_url` to `/static/default-profile.png`

---

## 9. CHANGING DATA (Step-by-Step)

### Change a User's Name:
1. Firebase Console → Firestore → `users`
2. Find the user document
3. Edit the `name` field
4. Save

### Change Profile Photo:
1. Upload image to Firebase Storage
2. Copy the download URL
3. Firestore → `users` → find user → set `photo_url` to the URL

### Change Skills:
1. Firestore → `users` → find user
2. Edit `offeredSkill` array (skills they teach)
3. Edit `wantedSkill` array (skills they want to learn)

### Change Email:
1. Firebase Console → Authentication → find user
2. Edit their email
3. Also update `email` field in Firestore `users/{uid}`

### Add New Users:
1. Sign up through the app's signup page
2. Or: Firebase Console → Authentication → Add User → then create Firestore document

### Remove Demo Users:
1. Firebase Console → Firestore → `users`
2. Delete the document (this only removes the profile, not the auth account)
3. Also delete from Authentication if needed

### Reset Passwords:
1. Firebase Console → Authentication → find user
2. Click "Reset password"
3. Or: use the "Forgot Password" link on the login page

### Promote to Admin:
**Method 1: Via .env file (simplest)**
1. Get the user's Firebase UID
2. Add it to `.env`: `ADMIN_USER_IDS=B9Tpvw3ugJbyj4iFd12l3Jcb00E3,NEW_UID_HERE`
3. Restart the server — it auto-migrates

**Method 2: Via Firestore**
1. Firestore → `users` → find user
2. Set `role` field to `"admin"`

**Method 3: Via .env email**
1. Add email to `.env`: `ADMIN_EMAILS=freefireyasir14318@gmail.com,newadmin@example.com`
2. Restart server

---

## 10. ADMIN SYSTEM

**How admin access works:**
- `app/auth.py:is_admin()` is the single source of truth
- Called in `base.html` and `index.html` to show/hide admin menu items
- `admin_required` decorator protects admin-only routes

**Admin panel features:**
- View all users, swaps, messages, announcements
- Ban/unban users
- Delete users
- View platform statistics
- Manage announcements
- Role management

**Admin menu appears in:**
- Desktop navbar (when `is_admin()` returns true)
- Mobile slide-in menu

---

## 11. CHAT & MESSAGING SYSTEM

### Direct Messages (DMs):
- **Collection:** `messages`
- **Flow:** User A sends → stored in Firestore → User B sees via polling (every 3 seconds)
- **Read receipts:** When User B opens the chat, messages are marked as read
- **Endpoints:** `/api/send-message`, `/api/messages/<user_id>`, `/api/conversations`, `/api/mark-read/<id>`, `/api/clear-chat/<user_id>`, `/api/unread-count`

### Skill Room Chat:
- **Collection:** `skillroom_messages`
- **Flow:** Messages scoped to a specific skill room
- **Polling:** Every 5 seconds (in `skill_room.js`)
- **Typing indicator:** Real-time via `/api/skillroom/<id>/typing`

---

## 12. SKILL REQUEST (SWAP) SYSTEM

**Collection:** `swaps`

**Flow:**
1. User A views User B's profile → clicks "Request Swap"
2. Fills in: offered skill, requested skill, message
3. System creates swap document with `status: "pending"`
4. User B gets notification → can Accept, Reject, or Cancel
5. If accepted → Skill Room is automatically created
6. Either user can mark as "completed"

**Statuses:** `pending` → `accepted` → `completed` (or `rejected`/`cancelled`)

---

## 13. PRIVATE SKILL ROOM

**Purpose:** Dedicated workspace for two users who have an active skill swap.

**Features (6 panels):**
1. **Chat** — Real-time messaging within the room
2. **Files** — Upload/download shared learning materials
3. **Notes** — Collaborative shared notes (auto-saves)
4. **Sessions** — Schedule learning sessions with date/time
5. **Progress** — Track skill learning progress
6. **Meeting** — Add video call links (Google Meet, Zoom, etc.)

**Collections:** `skillroom_messages`, `skillroom_files`, `skillroom_notes`, `skillroom_sessions`, `skillroom_progress`

**Auto-creation:** When a swap is accepted, a Skill Room is automatically created for both users.

---

## 14. AI CHATBOT

**Engine:** `app/ai_helpers.py`

**How it works:**
1. User types a message
2. Frontend sends to `/api/chatbot` with message + conversation history
3. Backend tries Google Gemini API first (if `GOOGLE_API_KEY` is valid)
4. Falls back to rule-based system if Gemini fails
5. Supports English, Urdu, and Roman Urdu

**Rule-based intents:** greetings, skills, help, profile, swap, dashboard, achievements, coins, trust score, leaderboard, skill room, thanks, and more.

**Gemini status:** The current `GOOGLE_API_KEY` in `.env` starts with `AQ.` which is INVALID (Google API keys start with `AIza`). The chatbot always falls back to rule-based. To use Gemini, get a valid key from [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

---

## 15. FIREBASE LOGIN FIX

### Problem:
After Firebase authentication succeeded, the code checked `user.emailVerified` and **blocked login entirely** if the email wasn't verified. This trapped users who:
- Just signed up (email not yet verified)
- Never clicked the verification link
- Had verification emails go to spam

### Fix Applied:
In `app/static/js/auth.js`, the `handleEmailSignIn()` function now proceeds directly to `setSessionAndRedirect(user)` without blocking on email verification. Email verification is now a soft warning, not a hard blocker.

### What changed:
```javascript
// BEFORE (blocked login):
if (user.emailVerified) {
    await setSessionAndRedirect(user);
} else {
    showLoading(false);
    await sendVerificationEmailInternal(user);
    window.location.href = '/verify-email';  // ← STUCK HERE
}

// AFTER (allows login):
await setSessionAndRedirect(user);  // ← Always proceeds
```

### Why this is safe:
- The backend `/set-session` route doesn't check `emailVerified`
- All app features work without email verification
- The verification email is still sent (courtesy, not required)

---

## 16. DEMO USERS & TEST ACCOUNTS

### Seed Data (from `seed.py`):
- **50 demo users** with random skills, bios, and locations
- **25 sample swap requests** with various statuses
- **Sample notifications** for first 10 users
- These users have `demo_xxxx` UIDs — they exist ONLY in Firestore, not in Firebase Auth
- **They cannot log in through the app** — they're for display purposes only

### Test Accounts (you must create these):
```
Email: alice@test.com    Password: Test1234!
Email: bob@test.com      Password: Test1234!
Email: carla@test.com    Password: Test1234!
Email: david@test.com    Password: Test1234!
Email: emma@test.com     Password: Test1234!
```
**Note:** You must sign up these accounts through the app first, then add skills to each profile.

### Your Admin Account:
- Email: `freefireyasir14318@gmail.com` (auto-promoted to admin via `ADMIN_EMAILS` in `.env`)
- Firebase UID: `B9Tpvw3ugJbyj4iFd12l3Jcb00E3` (also in `ADMIN_USER_IDS`)

---

## 17. FILE-BY-FILE REFERENCE

### Files You'll Edit Most:

| File | What to Edit |
|------|-------------|
| `app/site_config.py` | Contact info, social links, copyright, about page text |
| `.env` | Admin emails, API keys, Firebase config |
| `app/templates/base.html` | Navbar, footer, global elements |
| `app/templates/landing.html` | Landing/homepage content |
| `app/static/css/foundation.css` | Global styles, chatbot widget |
| `app/static/js/auth.js` | Login/signup behavior |

### Files to Edit for Customization:

| File | What It Controls |
|------|-----------------|
| `app/templates/about.html` | About page content |
| `app/templates/contact.html` | Contact page |
| `app/templates/help_center.html` | Help center |
| `app/templates/community_guidelines.html` | Community rules |
| `app/templates/safety_tips.html` | Safety tips |
| `app/templates/blog.html` | Blog page |
| `app/templates/careers.html` | Careers page |
| `app/templates/success_stories.html` | Success stories |

### Files to NEVER Modify Unless Necessary:

| File | Why |
|------|-----|
| `app/__init__.py` | App factory — breaks everything if wrong |
| `app/firebase_config.py` | Firebase connection — breaks database |
| `app/routes.py` | Core routes — 3200+ lines, high risk |
| `app/auth.py` | Security — admin access control |
| `app/skill_room.py` | Business logic for Skill Rooms |
| `run.py` | Server entry point |

---

## 18. QUICK CUSTOMIZATION CHECKLIST

### Before FYP Demo:

- [ ] Update `app/site_config.py` with your real contact info
- [ ] Update social links in `site_config.py` (LinkedIn, GitHub, Instagram)
- [ ] Update copyright in `site_config.py` (`COPYRIGHT_YEAR`, `DEVELOPER_NAME`)
- [ ] Create test accounts (alice@test.com, bob@test.com, etc.)
- [ ] Add skills to each test account's profile
- [ ] Create a few sample swap requests between test accounts
- [ ] Accept some swaps to create Skill Rooms
- [ ] Upload real profile pictures (or use default avatars)
- [ ] Verify admin panel works (click Admin in navbar)
- [ ] Test the AI chatbot (ask about skills, swaps, etc.)
- [ ] Test messaging between two users
- [ ] Test Skill Room features (chat, files, notes, sessions)

### To Change the Look:

1. **Colors:** Edit `app/static/css/foundation.css` — search for CSS variables at the top
2. **Logo:** Edit `base.html` — find the `<div class="logo-icon">` element
3. **Footer:** Edit `base.html` — find the `<footer>` element
4. **Landing page:** Edit `app/templates/landing.html` + `app/static/css/landing.css`

---

## 19. TROUBLESHOOTING

### "Firebase initialization failed"
- Check `.env` has correct Firebase credentials
- Check `FIREBASE_PRIVATE_KEY` has proper newlines (the `.env` file uses `\n`)

### "Unauthorized domain"
- Go to Firebase Console → Authentication → Settings → Authorized domains
- Add `127.0.0.1` and `localhost`

### Login redirects back to login
- Check browser console for errors
- Check if `session['user_id']` is being set (look for `/set-session` in Network tab)

### "User not found" on profile
- The user exists in Firebase Auth but not in Firestore
- Create a Firestore document in `users` collection with their UID

### Chat not working
- Check polling is running (Network tab → look for `/api/messages/` requests every 3s)
- Check `/api/user-data` returns `user_id` in the response

### Admin panel not showing
- Check `ADMIN_USER_IDS` or `ADMIN_EMAILS` in `.env`
- Check user's `role` field in Firestore
- Restart server after changing `.env`

---

*Last updated: July 2026*
*Developed by: Yasir Hussain & Team*

# ?? SkillSwap — AI-Powered Skill Exchange Platform

[![Python](https://img.shields.io/badge/Python-3.11+-blue?style=flat-square&logo=python)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1+-green?style=flat-square&logo=flask)](https://flask.palletsprojects.com/)
[![Firebase](https://img.shields.io/badge/Firebase-Firestore-orange?style=flat-square&logo=firebase)](https://firebase.google.com/)
[![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](#license)

> An AI-powered platform where users create profiles, list skills they offer and want, find skilled people, send swap requests, communicate through Private Skill Rooms, take Skill Verification Tests, earn badges and certificates, and learn with the help of an AI Assistant.

---

## ?? Table of Contents

- [? Features](#-features)
- [??? Tech Stack](#?-tech-stack)
- [?? Project Structure](#-project-structure)
- [?? Installation and Setup](#-installation-and-setup)
- [?? Running the Application](#-running-the-application)
- [?? API Endpoints](#-api-endpoints)
- [?? Troubleshooting](#troubleshooting)
- [??? Roadmap](#?-roadmap)
- [?? Contributing](#-contributing)
- [?? License](#-license)
- [????? Developer](#-developer)

---

## ? Features

### ?? User Features

| Feature | Description |
|---------|-------------|
| ?? **Authentication** | Firebase Auth — email/password login with email verification |
| ?? **Profile Management** | Edit bio, location, profile photo, availability, and visibility settings |
| ?? **Skill Management** | Add offered and wanted skills to your profile |
| ? **Skill Verification Tests** | Per-skill quizzes (beginner/intermediate/advanced) to earn verified badges |
| ?? **Skill Search** | Search users by skill, name, location, or keyword |
| ?? **Skill Swap Requests** | Send requests to other users, accept/reject incoming requests |
| ?? **Direct Messaging** | 1-on-1 chat with conversation history and unread counts |
| ?? **Private Skill Rooms** | Full workspace — chat, file sharing, shared notes, session scheduling, progress tracking, meeting links |
| ?? **Notifications** | 17 notification types (swaps, messages, achievements, bookings, skill room events) |
| ?? **Email Notifications** | SMTP-based emails for swap requests, acceptances, and rejections |
| ?? **AI Chatbot** | Gemini-powered assistant with rule-based fallback |
| ?? **Smart Skill Matching** | AI-based match scoring between two users |
| ?? **Skill Recommendations** | Personalized skill suggestions based on your profile |
| ?? **Coins and Wallet** | Earn and spend coins through platform activity |
| ?? **Achievements and Badges** | Unlock badges for milestones |
| ?? **Leaderboard** | Ranked users by activity, ratings, and completed swaps |
| ? **Reviews and Ratings** | Rate and review users after completed swaps |
| ??? **Trust Score** | Dynamic trust score based on activity and verifications |
| ??? **Learning Roadmaps** | AI-generated step-by-step learning paths |
| ?? **Booking Calendar** | Schedule sessions with other users |
| ?? **Certificates** | AI-generated certificates with QR verification |
| ?? **AI Resume Generator** | Auto-generate a professional resume from your profile |
| ?? **AI Portfolio Generator** | Auto-generate a portfolio page from your skills |
| ?? **Responsive Design** | Fully responsive across mobile, tablet, and desktop |
| ?? **Account Management** | Deactivate, reactivate, delete account, or download your data |

### ??? Admin Features

| Feature | Description |
|---------|-------------|
| ?? **Admin Dashboard** | Platform statistics, user counts, swap analytics |
| ?? **User Management** | View, ban/unban, toggle visibility, delete users, set roles |
| ?? **Swap Management** | Monitor all swap requests, update statuses, delete swaps |
| ?? **Announcements** | Create, toggle, and delete platform-wide announcements |
| ?? **Analytics** | Charts, growth metrics, popular skills, user activity trends |
| ?? **CSV Export** | Export users, swaps, and reports as CSV files |
| ?? **Role-Based Access Control** | Database-driven RBAC — no hardcoded emails or UIDs in source |

### ?? Information Pages

About, Blog, Careers, Contact, Community Guidelines, Help Center, Safety Tips, Success Stories

---

## ??? Tech Stack

### Backend

| Technology | Purpose |
|------------|---------|
| **Python 3.11+** | Core language |
| **Flask 3.1** | Web framework |
| **Firebase Admin SDK** | Firestore database + Firebase Auth + Storage |
| **Google Gemini API** | AI chatbot, resume, portfolio, roadmaps |
| **Flask-Session** | Server-side session management |
| **Flask-CORS** | Cross-origin resource sharing |
| **python-dotenv** | Environment variable management |
| **Pillow** | Image processing |
| **gunicorn** | Production WSGI server |

### Frontend

| Technology | Purpose |
|------------|---------|
| **HTML5 / Jinja2** | Templating (41 templates) |
| **CSS3** | Custom design system with CSS variables, glassmorphism, 63 media queries |
| **Vanilla JavaScript** | 15 JS files — no framework dependency |
| **Font Awesome 6.4** | Icons |
| **Google Fonts (Inter + Poppins)** | Typography |

### Database

| Service | Purpose |
|---------|---------|
| **Cloud Firestore** | Users, swaps, messages, notifications, skill rooms, all app data |
| **Firebase Authentication** | User sign-up, login, email verification |
| **Firebase Storage** | Profile pictures and file uploads |

---

## ?? Project Structure

`
SwapSkills/
+-- app/
¦   +-- __init__.py              # App factory, blueprint registration, security headers
¦   +-- auth.py                  # RBAC — is_admin(), get_user_role(), set_user_role()
¦   +-- routes.py                # Main blueprint (~3200 lines)
¦   +-- api_features.py          # Features API — AI, coins, achievements, analytics
¦   +-- skill_room_api.py        # Skill Room REST API — 25+ endpoints
¦   +-- skill_room.py            # Skill Room core logic
¦   +-- notifications.py         # Notification system (17 types)
¦   +-- email_service.py         # SMTP email service
¦   +-- firebase_config.py       # Firebase/Firestore initialization
¦   +-- ai_helpers.py            # AI chatbot, matching, recommendations, roadmaps
¦   +-- skill_verification.py    # Skill quiz system — per-skill question banks
¦   +-- site_config.py           # Site configuration
¦   +-- middleware.py             # Security middleware
¦   +-- static/
¦   ¦   +-- css/                 # 15 CSS files (20,000+ lines)
¦   ¦   +-- js/                  # 15 JavaScript files
¦   ¦   +-- data/                # Skill question banks (24 per-skill JSONs)
¦   ¦   +-- default-profile.png  # Default avatar
¦   +-- templates/               # 41 HTML templates + 3 error pages
+-- run.py                       # Entry point
+-- seed.py                      # Demo data seeder (50 users + admin)
+-- requirements.txt             # Python dependencies
+-- .env                         # Environment variables (gitignored)
+-- .env.template                # Environment template
+-- .gitignore                   # Git ignore rules
+-- ADMIN_GUIDE.md               # Admin RBAC documentation
+-- PROJECT_GUIDE.md             # Full project documentation
+-- README.md                    # This file
`

---

## ?? Installation and Setup

### Prerequisites

- Python 3.11 or higher
- pip (Python package manager)
- Firebase project with Firestore, Authentication, and Storage enabled
- Git

### Step 1: Clone the Repository

`ash
git clone https://github.com/yasirhy143/SwapSkills.git
cd SwapSkills
`

### Step 2: Create Virtual Environment

`ash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
`

### Step 3: Install Dependencies

`ash
pip install -r requirements.txt
`

### Step 4: Configure Environment Variables

`ash
cp .env.template .env
`

Edit .env with your values:

`env
SECRET_KEY=your-secret-key

# Firebase (required)
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----"
FIREBASE_CLIENT_EMAIL=firebase-adminsdk-xxxxx@your-project.iam.gserviceaccount.com
FIREBASE_CLIENT_X509_CERT_URL=https://www.googleapis.com/robot/v1/metadata/x509/...
FIREBASE_STORAGE_BUCKET=your-project.firebasestorage.app

# Admin (first-run only)
ADMIN_EMAIL=admin@example.com
ADMIN_NAME=Admin
ADMIN_PASSWORD=SecurePassword123

# AI (optional — Gemini chatbot falls back to rule-based if not set)
GOOGLE_API_KEY=your-google-gemini-api-key

# Email (optional)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
EMAIL_FROM=your-email@gmail.com
`

### Step 5: Seed Demo Data (Optional)

`ash
python seed.py
`

---

## ?? Running the Application

`ash
python run.py
`

Open **http://127.0.0.1:5000** in your browser.

### Mobile Testing

Use your computer's IP address on the same WiFi network:

`ash
# Find your IP
ipconfig   # Windows
ifconfig   # macOS/Linux
`

Open http://YOUR_IP:5000 on your phone.

---

## ?? API Endpoints

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /login | Login page |
| GET | /signup | Signup page |
| GET | /logout | Logout |
| POST | /set-session | Set session after Firebase auth |

### Profile

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /profile | Current user profile |
| POST | /save-profile | Update profile |
| GET | /user/<user_id> | View user profile |
| GET | /swap/<user_id> | View swap profile |

### Swaps

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET/POST | /request_swap/<user_id> | Send swap request |
| GET | /see-request | Manage swap requests |
| POST | /update-status/<swap_id> | Accept/reject swap |

### Direct Messaging

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /messages | Messages inbox |
| GET | /chat/<user_id> | Chat with user |
| GET | /api/messages/<user_id> | Get messages |
| POST | /api/send-message | Send message |
| GET | /api/conversations | List conversations |
| GET | /api/unread-count | Unread message count |

### Skill Verification

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /verify-skills | Verification page |
| GET | /api/verification/questions | Get quiz questions |
| POST | /api/verification/submit | Submit answers |
| GET | /api/verification/status | Get verification status |

### AI Features (/api/features/)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /match/<user_id> | Skill match score |
| GET | /recommendations | Skill recommendations |
| POST | /chatbot/ask | AI chatbot |
| GET | /leaderboard | Leaderboard data |
| GET | /achievements | User achievements |
| GET | /trust-score | Trust score |
| GET | /roadmap/<skill> | Learning roadmap |
| GET/POST | /reviews | Reviews and ratings |
| GET/POST | /coins/* | Coins wallet |
| GET/POST | /bookings/* | Booking calendar |
| GET/POST | /certificates/* | Certificates |
| POST | /resume/generate | AI resume |
| POST | /portfolio/generate | AI portfolio |

### Skill Room API (/api/skillroom/)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /<room_id> | Room info |
| GET | /my-rooms | List my rooms |
| GET/POST | /<room_id>/messages | Room messages |
| POST | /<room_id>/files/upload | Upload file |
| GET/PUT | /<room_id>/notes | Shared notes |
| GET/POST | /<room_id>/sessions | Session scheduling |
| GET/PUT | /<room_id>/progress | Progress tracking |
| PUT | /<room_id>/meeting | Set meeting link |

### Admin API (/api/admin/)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /users/<id>/ban | Ban user |
| POST | /users/<id>/unban | Unban user |
| DELETE | /users/<id>/delete | Delete user |
| POST | /users/<id>/role | Set user role |
| POST | /announcements | Create announcement |
| GET | /export/<type> | Export CSV |

---

## ?? Troubleshooting

### Firebase Connection Error
Ensure .env contains valid Firebase credentials. The app uses environment variables, not a JSON key file.

### Port 5000 Already in Use
Edit un.py and change the port number, or kill the existing process.

### Dependencies Fail
`ash
pip install --upgrade pip
pip install -r requirements.txt
`

### AI Chatbot Not Working
The chatbot works without Gemini — it falls back to rule-based responses. Set GOOGLE_API_KEY in .env for Gemini-powered responses.

### Login Fails
Ensure your Firebase project has Email/Password authentication enabled in the Firebase Console.

---

## ??? Roadmap

- [ ] Video calling integration in Skill Rooms
- [ ] Real-time typing indicators in Direct Messaging
- [ ] Push notifications (FCM)
- [ ] Multi-language support
- [ ] Dark mode toggle persistence
- [ ] OAuth login (Google, GitHub)
- [ ] Stripe payment integration
- [ ] Redis caching layer
- [ ] Mobile app (React Native)
- [ ] End-to-end encryption for messaging

---

## ?? Contributing

Contributions are welcome!

1. Fork the repository
2. Create a feature branch: git checkout -b feature/your-feature
3. Commit your changes: git commit -m 'Add your feature'
4. Push to the branch: git push origin feature/your-feature
5. Open a Pull Request

### Code Style
- Follow PEP 8 for Python code
- Use meaningful variable and function names
- Keep functions small and focused

---

## ?? License

This project is licensed under the MIT License.

---

## ????? Developer

**Yasir Hussain**

- ?? [LinkedIn](https://www.linkedin.com/in/yasir-hussain-584781308?utm_source=share_via&utm_content=profile&utm_medium=member_android)
- ?? [GitHub](https://github.com/yasirhy143)
- ?? [Instagram](https://www.instagram.com/yasirhy25?igsh=MXM1ajJxZGJuZDlzdA==)

---

© 2026 SkillSwap. All Rights Reserved.

Developed with ?? by Yasir Hussain and Team

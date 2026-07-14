"""
SkillSwap Demo Seed Script
Run: python seed.py           — creates 50 demo users + sample swaps + admin account
Run: python seed.py --promote user@example.com  — promotes an existing user to admin
"""
import os
import sys
import random
import uuid
from datetime import datetime, timedelta
from dotenv import load_dotenv
from app.firebase_config import db
from firebase_admin import firestore

load_dotenv()

SKILLS_POOL = [
    "Python", "JavaScript", "React", "Node.js", "Django", "Flask",
    "HTML/CSS", "TypeScript", "Java", "C++", "Swift", "Kotlin",
    "Machine Learning", "Data Science", "SQL", "MongoDB",
    "Photoshop", "Figma", "UI/UX Design", "Graphic Design",
    "Digital Marketing", "SEO", "Content Writing", "Copywriting",
    "Video Editing", "Animation", "3D Modeling", "Blender",
    "Public Speaking", "Leadership", "Project Management", "Agile",
    "Guitar", "Piano", "Singing", "Music Production",
    "Cooking", "Photography", "Fitness Training", "Yoga",
    "French", "Spanish", "Japanese", "Mandarin",
    "Blockchain", "DevOps", "AWS", "Docker",
    "Excel", "Data Analysis", "Tableau", "Power BI",
]

DEMO_USERS = [
    {"name": "Alice Chen", "city": "San Francisco", "state": "CA", "bio": "Full-stack developer passionate about clean code and teaching."},
    {"name": "Bob Martinez", "city": "Austin", "state": "TX", "bio": "UX designer who loves turning complex problems into simple solutions."},
    {"name": "Carla Rossi", "city": "New York", "state": "NY", "bio": "Data scientist with a background in statistics and machine learning."},
    {"name": "David Kim", "city": "Seattle", "state": "WA", "bio": "Mobile developer specializing in React Native and Swift."},
    {"name": "Emma Wilson", "city": "Portland", "state": "OR", "bio": "Digital marketer and content creator. Love helping brands grow."},
    {"name": "Faisal Ahmed", "city": "Chicago", "state": "IL", "bio": "Backend engineer with expertise in distributed systems."},
    {"name": "Grace Liu", "city": "Boston", "state": "MA", "bio": "Frontend developer and accessibility advocate."},
    {"name": "Hiro Tanaka", "city": "Denver", "state": "CO", "bio": "Game developer and Unity enthusiast."},
    {"name": "Isabella Garcia", "city": "Miami", "state": "FL", "bio": "Graphic designer with a passion for branding and illustration."},
    {"name": "James O'Brien", "city": "San Diego", "state": "CA", "bio": "DevOps engineer. Automating all the things."},
    {"name": "Kira Petrov", "city": "Los Angeles", "state": "CA", "bio": "Professional photographer and photo editing wizard."},
    {"name": "Liam O'Connor", "city": "Dublin", "state": "CA", "bio": "iOS developer. Building beautiful, performant apps."},
    {"name": "Maya Patel", "city": "Atlanta", "state": "GA", "bio": "Data analyst who loves storytelling through numbers."},
    {"name": "Noah Schmidt", "city": "Minneapolis", "state": "MN", "bio": "Cloud architect and AWS certified solutions architect."},
    {"name": "Olivia Brown", "city": "Nashville", "state": "TN", "bio": "Music producer and audio engineer. Let's make some beats."},
    {"name": "Pedro Santos", "city": "Phoenix", "state": "AZ", "bio": "Blockchain developer exploring the future of decentralized apps."},
    {"name": "Quinn Taylor", "city": "Raleigh", "state": "NC", "bio": "Project manager with PMP certification. Agile evangelist."},
    {"name": "Rosa Hernandez", "city": "Houston", "state": "TX", "bio": "Spanish teacher and language enthusiast. Fluent in 4 languages."},
    {"name": "Sam Jackson", "city": "Detroit", "state": "MI", "bio": "3D modeler and game art specialist. Blender power user."},
    {"name": "Tara Singh", "city": "San Jose", "state": "CA", "bio": "Machine learning engineer. Making AI accessible to everyone."},
    {"name": "Uma Krishnan", "city": "Charlotte", "state": "NC", "bio": "Excel wizard and automation queen. VBA is my superpower."},
    {"name": "Victor Lee", "city": "Las Vegas", "state": "NV", "bio": "Web developer with a keen eye for performance optimization."},
    {"name": "Wendy Chang", "city": "Seattle", "state": "WA", "bio": "UI/UX designer creating intuitive digital experiences."},
    {"name": "Xavier Dupont", "city": "San Antonio", "state": "TX", "bio": "Java developer and Spring Boot enthusiast."},
    {"name": "Yuki Nakamura", "city": "Honolulu", "state": "HI", "bio": "Animation specialist. Bringing ideas to life through motion."},
    {"name": "Zara Mitchell", "city": "Orlando", "state": "FL", "bio": "Content writer and SEO specialist. Words are my craft."},
    {"name": "Aaron Brooks", "city": "Columbus", "state": "OH", "bio": "Fitness trainer and nutrition coach. Health is wealth."},
    {"name": "Bella Foster", "city": "Tampa", "state": "FL", "bio": "Graphic designer specializing in logo and brand identity."},
    {"name": "Carlos Rivera", "city": "Dallas", "state": "TX", "bio": "React and TypeScript developer. Building modern web apps."},
    {"name": "Diana Prince", "city": "Washington", "state": "DC", "bio": "Public speaking coach. Helping you find your voice."},
    {"name": "Ethan Hunt", "city": "Baltimore", "state": "MD", "bio": "Cybersecurity enthusiast. Protecting the digital world."},
    {"name": "Fiona Apple", "city": "Brooklyn", "state": "NY", "bio": "Singer-songwriter and music production hobbyist."},
    {"name": "George Lucas", "city": "San Rafael", "state": "CA", "bio": "Video editing pro. Cutting, splicing, and color grading."},
    {"name": "Hannah Montana", "city": "Nashville", "state": "TN", "bio": "Piano teacher with 10 years of experience."},
    {"name": "Ivan Drago", "city": "Moscow", "state": "ID", "bio": "C++ developer and competitive programming coach."},
    {"name": "Julia Roberts", "city": "Atlanta", "state": "GA", "bio": "Yoga instructor and mindfulness advocate."},
    {"name": "Kevin Hart", "city": "Philadelphia", "state": "PA", "bio": "Node.js developer and API design specialist."},
    {"name": "Luna Lovegood", "city": "Portland", "state": "OR", "bio": "Data visualization artist. Making data beautiful."},
    {"name": "Marco Polo", "city": "Venice", "state": "FL", "bio": "Travel photographer and storytelling through images."},
    {"name": "Nina Dobrev", "city": "Toronto", "state": "OH", "bio": "Frontend developer passionate about CSS animations."},
    {"name": "Oscar Isaac", "city": "Miami", "state": "FL", "bio": "Kotlin developer. Building Android apps with love."},
    {"name": "Priya Sharma", "city": "Austin", "state": "TX", "bio": "Tableau certified analyst and dashboard design expert."},
    {"name": "Raj Patel", "city": "San Francisco", "state": "CA", "bio": "Docker and Kubernetes specialist. Containerizing the world."},
    {"name": "Sofia Vergara", "city": "Los Angeles", "state": "CA", "bio": "Spanish language tutor. Making learning fun and cultural."},
    {"name": "Tom Hanks", "city": "Oakland", "state": "CA", "bio": "Project management professional. Delivering results on time."},
    {"name": "Uma Thurman", "city": "New York", "state": "NY", "bio": "Graphic designer with expertise in print and digital media."},
    {"name": "Will Smith", "city": "Philadelphia", "state": "PA", "bio": "Leadership coach and team building facilitator."},
    {"name": "Xena Warrior", "city": "San Diego", "state": "CA", "bio": "Power BI expert and business intelligence consultant."},
    {"name": "Yolanda Adams", "city": "Houston", "state": "TX", "bio": "Copywriter and brand storyteller. Words that convert."},
    {"name": "Zack Snyder", "city": "Pasadena", "state": "CA", "bio": "Animation and motion graphics specialist."},
]


def seed_users():
    """Create 50 demo user documents in Firestore."""
    print("Creating 50 demo users...")
    batch = db.batch()
    created = 0

    for i, user_info in enumerate(DEMO_USERS):
        uid = f"demo_{uuid.uuid4().hex[:16]}"
        offered = random.sample(SKILLS_POOL, k=random.randint(2, 5))
        wanted = random.sample([s for s in SKILLS_POOL if s not in offered], k=random.randint(1, 3))

        user_doc = {
            "uid": uid,
            "name": user_info["name"],
            "email": f"{user_info['name'].lower().replace(' ', '.')}@demo.swapskills.com",
            "username": user_info["name"].lower().replace(" ", "."),
            "bio": user_info["bio"],
            "city": user_info["city"],
            "state": user_info["state"],
            "location": f"{user_info['city']}, {user_info['state']}",
            "offeredSkill": offered,
            "wantedSkill": wanted,
            "skills": offered,
            "photo_url": "/static/default-profile.png",
            "swapCount": random.randint(0, 15),
            "completedSwapCount": random.randint(0, 10),
            "pendingSwapCount": 0,
            "activeSwapCount": 0,
            "rating": round(random.uniform(3.5, 5.0), 1),
            "reviewCount": random.randint(0, 20),
            "walletBalance": random.randint(0, 500),
            "coins": random.randint(0, 200),
            "createdAt": firestore.SERVER_TIMESTAMP,
            "updatedAt": firestore.SERVER_TIMESTAMP,
            "isDemo": True,
        }

        ref = db.collection("users").document(uid)
        batch.set(ref, user_doc)
        created += 1

        if created % 20 == 0:
            batch.commit()
            batch = db.batch()
            print(f"  Created {created} users...")

    batch.commit()
    print(f"  Total: {created} demo users created.")
    return created


def get_demo_user_ids():
    """Get IDs of demo users we just created."""
    docs = db.collection("users").where("isDemo", "==", True).limit(55).stream()
    return [doc.id for doc in docs]


def seed_swaps(user_ids):
    """Create sample swap requests between demo users."""
    if len(user_ids) < 10:
        print("  Not enough demo users to create swaps.")
        return

    print("Creating sample swap requests...")
    statuses = ["pending", "accepted", "completed", "rejected"]
    status_weights = [40, 25, 25, 10]
    created = 0

    for i in range(25):
        from_idx = random.randint(0, len(user_ids) - 1)
        to_idx = random.randint(0, len(user_ids) - 1)
        while to_idx == from_idx:
            to_idx = random.randint(0, len(user_ids) - 1)

        from_uid = user_ids[from_idx]
        to_uid = user_ids[to_idx]

        from_doc = db.collection("users").document(from_uid).get().to_dict() or {}
        to_doc = db.collection("users").document(to_uid).get().to_dict() or {}

        offered = random.choice(from_doc.get("offeredSkill", ["Python"]))
        requested = random.choice(to_doc.get("offeredSkill", ["JavaScript"]))
        status = random.choices(statuses, weights=status_weights, k=1)[0]

        swap_id = f"SWP{uuid.uuid4().hex[:8].upper()}"
        days_ago = random.randint(1, 30)
        created_at = datetime.utcnow() - timedelta(days=days_ago)

        messages = [
            "Hey! I'd love to exchange skills with you.",
            "Interested in a skill swap? Let me know!",
            "I can teach you this and would love to learn from you.",
            "Looking forward to collaborating!",
            "",
        ]

        swap_doc = {
            "swapId": swap_id,
            "fromUserId": from_uid,
            "toUserId": to_uid,
            "offeredSkill": offered,
            "requestedSkill": requested,
            "message": random.choice(messages),
            "status": status,
            "createdAt": created_at,
            "updatedAt": created_at,
            "metadata": {
                "fromUserName": from_doc.get("name", "User"),
                "fromUserPhoto": from_doc.get("photo_url", "/static/default-profile.png"),
                "toUserName": to_doc.get("name", "User"),
                "toUserPhoto": to_doc.get("photo_url", "/static/default-profile.png"),
            },
        }

        ref = db.collection("swaps").document()
        ref.set(swap_doc)
        created += 1

    print(f"  Created {created} sample swap requests.")


def seed_notifications(user_ids):
    """Create sample notifications for a few demo users."""
    if not user_ids:
        return

    print("Creating sample notifications...")
    notif_types = [
        ("swap_request", "New Swap Request", "You have a new skill swap invitation!"),
        ("swap_accepted", "Swap Accepted!", "Your swap request was accepted. Time to learn!"),
        ("achievement", "Achievement Unlocked!", "You earned the \"First Swap\" badge."),
        ("system", "Welcome to SkillSwap!", "Start by adding skills to your profile."),
    ]
    created = 0

    for uid in user_ids[:10]:
        for ntype, title, msg in random.sample(notif_types, k=random.randint(1, 3)):
            notif_id = str(uuid.uuid4())[:12].upper()
            db.collection("notifications").document(notif_id).set({
                "notificationId": notif_id,
                "userId": uid,
                "type": ntype,
                "title": title,
                "message": msg,
                "data": {},
                "read": random.choice([True, False]),
                "createdAt": firestore.SERVER_TIMESTAMP,
            })
            created += 1

    print(f"  Created {created} sample notifications.")


def seed_admin():
    """
    Create the initial admin account from .env placeholder values.
    Reads ADMIN_EMAIL, ADMIN_NAME, ADMIN_PASSWORD from .env.
    """
    from app.auth import create_admin_account

    email = os.environ.get('ADMIN_EMAIL', '').strip()
    name = os.environ.get('ADMIN_NAME', 'Admin').strip()
    password = os.environ.get('ADMIN_PASSWORD', '').strip()

    if not email or not password:
        print("  ADMIN_EMAIL or ADMIN_PASSWORD not set in .env — skipping admin creation.")
        return False

    print(f"Provisioning admin account for {email}...")
    success, uid_or_err = create_admin_account(name, email, password)
    if success:
        print(f"  Admin account ready: {email} (UID: {uid_or_err})")
    else:
        print(f"  Admin creation failed: {uid_or_err}")
    return success


def promote_user(email):
    """Promote an existing user to admin by email."""
    from app.auth import set_user_role

    email = email.strip().lower()
    docs = list(db.collection('users').where('email', '==', email).limit(1).stream())
    if not docs:
        print(f"  No user found with email: {email}")
        return False

    doc = docs[0]
    set_user_role(doc.id, 'admin')
    print(f"  Promoted {email} (UID: {doc.id}) to admin.")
    return True



if __name__ == "__main__":
    print("=" * 50)
    print("SkillSwap Seed Script")
    print("=" * 50)

    if len(sys.argv) > 2 and sys.argv[1] == '--promote':
        promote_user(sys.argv[2])
        print("=" * 50)
        sys.exit(0)

    seed_admin()
    user_count = seed_users()
    user_ids = get_demo_user_ids()
    seed_swaps(user_ids)
    seed_notifications(user_ids)

    print("=" * 50)
    print("Seeding complete!")
    print()
    print("ADMIN ACCOUNT:")
    print("-" * 50)
    admin_email = os.environ.get('ADMIN_EMAIL', 'admin@example.com')
    print(f"  Email:    {admin_email}")
    print(f"  Password: (from .env ADMIN_PASSWORD)")
    print(f"  Login at: http://127.0.0.1:5000/login")
    print()
    print("TEST ACCOUNTS (sign up with these emails in the app):")
    print("-" * 50)
    test_accounts = [
        {"email": "alice@test.com", "password": "Test1234!", "name": "Alice Chen"},
        {"email": "bob@test.com", "password": "Test1234!", "name": "Bob Martinez"},
        {"email": "carla@test.com", "password": "Test1234!", "name": "Carla Rossi"},
        {"email": "david@test.com", "password": "Test1234!", "name": "David Kim"},
        {"email": "emma@test.com", "password": "Test1234!", "name": "Emma Wilson"},
    ]
    for acc in test_accounts:
        print(f"  {acc['email']} / {acc['password']}  ({acc['name']})")
    print()
    print("PROMOTE ANY USER TO ADMIN:")
    print("-" * 50)
    print('  python seed.py --promote user@example.com')
    print()
    print("=" * 50)

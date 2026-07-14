# ai_helpers.py - AI/ML functions for SkillSwap features

import os
import re
import random
from datetime import datetime
from typing import List, Dict, Tuple

# ============= Skill Verification Helpers =============

def generate_ai_quiz_questions(skill_name: str, difficulty: str = 'intermediate') -> List[Dict]:
    """
    Generate AI quiz questions for a skill.
    In production, integrate with OpenAI API or similar.
    """
    quiz_db = {
        'Python': [
            {
                'question': 'What is the output of print(2 ** 3)?',
                'options': ['6', '8', '9', '5'],
                'correct': 1,
                'difficulty': 'beginner'
            },
            {
                'question': 'Which of these is a valid way to create a list in Python?',
                'options': ['list = []', 'list = ()', 'list = {}', 'list = ><'],
                'correct': 0,
                'difficulty': 'beginner'
            },
            {
                'question': 'What does the "self" parameter represent in Python classes?',
                'options': ['The class itself', 'The instance of the class', 'A static method', 'None'],
                'correct': 1,
                'difficulty': 'intermediate'
            },
        ],
        'JavaScript': [
            {
                'question': 'What is the correct way to declare a variable in modern JavaScript?',
                'options': ['var x = 5;', 'let x = 5;', 'const x = 5;', 'All of the above'],
                'correct': 3,
                'difficulty': 'beginner'
            },
            {
                'question': 'What will this return: typeof null?',
                'options': ['null', 'object', 'undefined', 'error'],
                'correct': 1,
                'difficulty': 'intermediate'
            },
        ],
        'React': [
            {
                'question': 'What is the purpose of the useEffect hook?',
                'options': ['State management', 'Side effects', 'Performance optimization', 'All of the above'],
                'correct': 3,
                'difficulty': 'intermediate'
            },
        ],
    }
    
    questions = quiz_db.get(skill_name, [
        {
            'question': f'Tell us about your experience with {skill_name}?',
            'type': 'open',
            'difficulty': 'intermediate'
        }
    ])
    
    # Filter by difficulty
    if difficulty == 'beginner':
        return [q for q in questions if q.get('difficulty') == 'beginner'][:3]
    elif difficulty == 'intermediate':
        return [q for q in questions if q.get('difficulty') in ['beginner', 'intermediate']][:5]
    else:
        return questions[:5]


def calculate_quiz_score(answers: List[int], correct_answers: List[int]) -> Tuple[float, str]:
    """
    Calculate quiz score and assign level.
    Returns: (score_percentage, level)
    """
    if not answers or not correct_answers:
        return 0.0, 'Beginner'
    
    correct = sum(1 for a, c in zip(answers, correct_answers) if a == c)
    percentage = (correct / len(correct_answers)) * 100
    
    if percentage >= 90:
        level = 'Expert'
    elif percentage >= 70:
        level = 'Intermediate'
    else:
        level = 'Beginner'
    
    return percentage, level


# ============= Skill Matching Helpers =============

def calculate_match_score(
    user_skills: Dict,
    target_skills: Dict,
    user_rating: float = 4.5,
    distance_km: float = 50,
    availability_match: bool = True
) -> Tuple[float, str]:
    """
    Calculate AI-based skill match score.
    Returns: (match_score, reason)
    """
    score = 0
    reasons = []
    
    # Skill match (40%)
    common_skills = set(user_skills.keys()) & set(target_skills.keys())
    skill_match = (len(common_skills) / max(len(user_skills), len(target_skills), 1)) * 40
    score += skill_match
    if len(common_skills) > 0:
        reasons.append(f"Shared skills: {', '.join(list(common_skills)[:2])}")
    
    # Rating match (20%)
    if user_rating >= 4.5:
        score += 20
        reasons.append("High user rating")
    elif user_rating >= 3.5:
        score += 15
        reasons.append("Good user rating")
    else:
        score += 5
    
    # Location/Availability (20%)
    if distance_km <= 50:
        score += 20
        reasons.append("Nearby location")
    elif distance_km <= 150:
        score += 10
        reasons.append("Reasonable distance")
    
    # Availability (10%)
    if availability_match:
        score += 10
        reasons.append("Matching availability")
    
    # Time zone bonus (10%)
    score += random.randint(0, 10)
    
    return min(score, 100), " | ".join(reasons)


def get_skill_recommendations(user_skills: List[str]) -> List[Dict]:
    """
    Get recommended skills to learn based on current skills.
    """
    skill_graph = {
        'HTML': ['CSS', 'JavaScript', 'React'],
        'CSS': ['JavaScript', 'React', 'Tailwind CSS'],
        'JavaScript': ['React', 'Node.js', 'TypeScript', 'Vue'],
        'React': ['Node.js', 'GraphQL', 'Redux', 'Next.js'],
        'Python': ['Django', 'Flask', 'Data Science', 'Machine Learning'],
        'Django': ['React', 'Docker', 'Kubernetes'],
        'Node.js': ['React', 'MongoDB', 'GraphQL'],
        'Docker': ['Kubernetes', 'AWS', 'CI/CD'],
    }
    
    recommendations = set()
    for skill in user_skills:
        recommendations.update(skill_graph.get(skill, []))
    
    # Remove skills user already has
    recommendations -= set(user_skills)
    
    return [{'skill': skill, 'reason': 'Natural progression from your current skills'} 
            for skill in list(recommendations)[:5]]


# ============= Skill Wallet / Coins =============

def calculate_coins_earned(
    swap_completed: bool = False,
    rating: float = 0,
    login_streak: int = 0,
    helped_others: int = 0
) -> int:
    """Calculate coins earned from various activities."""
    coins = 0
    
    # Completed swap
    if swap_completed:
        coins += 100
    
    # Rating
    coins += int(rating * 10)
    
    # Login streak bonus
    coins += login_streak * 5
    
    # Helping others
    coins += helped_others * 25
    
    return coins


def get_coins_level(coins: int) -> Dict:
    """Get user level based on coins."""
    if coins >= 10000:
        return {'level': 'Platinum', 'color': '#e5b800', 'benefits': ['Premium Matching', 'Profile Highlight', 'AI Mentor']}
    elif coins >= 5000:
        return {'level': 'Gold', 'color': '#ffd700', 'benefits': ['Premium Matching', 'Profile Highlight']}
    elif coins >= 2000:
        return {'level': 'Silver', 'color': '#c0c0c0', 'benefits': ['Premium Matching']}
    else:
        return {'level': 'Bronze', 'color': '#cd7f32', 'benefits': ['Basic Features']}


# ============= Achievement/Badge System =============

def check_achievements(user_data: Dict) -> List[Dict]:
    """
    Check and return earned badges/achievements.
    """
    achievements = []
    
    completed_swaps = user_data.get('completed_swaps', 0)
    avg_rating = user_data.get('avg_rating', 0)
    teaching_hours = user_data.get('teaching_hours', 0)
    
    # First Swap
    if completed_swaps >= 1:
        achievements.append({
            'id': 'first_swap',
            'name': 'First Swap',
            'icon': '🎯',
            'description': 'Completed your first skill swap'
        })
    
    # Multiple Swaps
    if completed_swaps >= 5:
        achievements.append({
            'id': '5_swaps',
            'name': 'Swap Master',
            'icon': '🌟',
            'description': 'Completed 5 skill swaps'
        })
    
    if completed_swaps >= 10:
        achievements.append({
            'id': '10_swaps',
            'name': 'Skill Guru',
            'icon': '👑',
            'description': 'Completed 10 skill swaps'
        })
    
    # Rating-based
    if avg_rating >= 4.8:
        achievements.append({
            'id': 'top_rated',
            'name': 'Top Rated',
            'icon': '⭐',
            'description': 'Maintained 4.8+ average rating'
        })
    
    # Teaching hours
    if teaching_hours >= 100:
        achievements.append({
            'id': '100_hours',
            'name': 'Teaching Master',
            'icon': '🎓',
            'description': '100+ hours of teaching'
        })
    
    if teaching_hours >= 500:
        achievements.append({
            'id': '500_hours',
            'name': 'Gold Mentor',
            'icon': '🏆',
            'description': '500+ hours of teaching'
        })
    
    return achievements


# ============= Trust Score =============

def calculate_trust_score(user_data: Dict) -> float:
    """
    Calculate trust score based on multiple factors.
    Score: 0-100
    """
    score = 50  # Base score
    
    # Verification (20 points max)
    verification_count = user_data.get('verified_skills', 0)
    score += min(verification_count * 5, 20)
    
    # Ratings (20 points max)
    avg_rating = user_data.get('avg_rating', 3)
    score += (avg_rating / 5) * 20
    
    # Completed swaps (20 points max)
    completed_swaps = user_data.get('completed_swaps', 0)
    score += min(completed_swaps * 2, 20)
    
    # Response time (15 points max)
    avg_response_time = user_data.get('avg_response_time_hours', 24)
    if avg_response_time <= 2:
        score += 15
    elif avg_response_time <= 6:
        score += 10
    elif avg_response_time <= 24:
        score += 5
    
    # Account age (5 points max)
    account_age_days = user_data.get('account_age_days', 0)
    score += min(account_age_days / 10, 5)
    
    return min(score, 100)


# ============= Leaderboard Ranking =============

def calculate_user_rank_score(user_data: Dict) -> int:
    """Calculate user rank score for leaderboard."""
    score = 0
    
    # Completed swaps (weight: 30)
    score += user_data.get('completed_swaps', 0) * 30
    
    # Average rating (weight: 25)
    score += user_data.get('avg_rating', 0) * 25
    
    # Teaching hours (weight: 25)
    score += user_data.get('teaching_hours', 0) * 0.1
    
    # Verified skills (weight: 20)
    score += user_data.get('verified_skills', 0) * 20
    
    return int(score)


# ============= Learning Roadmap =============

def generate_learning_roadmap(target_skill: str) -> List[Dict]:
    """Generate learning roadmap for a target skill."""
    roadmaps = {
        'Full Stack Developer': [
            {'step': 1, 'skill': 'HTML & CSS', 'duration_weeks': 4, 'projects': ['Build Portfolio', 'Responsive Design']},
            {'step': 2, 'skill': 'JavaScript', 'duration_weeks': 6, 'projects': ['Todo App', 'Weather App']},
            {'step': 3, 'skill': 'React', 'duration_weeks': 8, 'projects': ['E-commerce Frontend', 'Real-time Chat']},
            {'step': 4, 'skill': 'Node.js & Express', 'duration_weeks': 6, 'projects': ['REST API', 'Authentication']},
            {'step': 5, 'skill': 'MongoDB', 'duration_weeks': 4, 'projects': ['Database Design', 'Query Optimization']},
            {'step': 6, 'skill': 'Deployment', 'duration_weeks': 3, 'projects': ['Deploy to Heroku', 'Setup CI/CD']},
        ],
        'Python Developer': [
            {'step': 1, 'skill': 'Python Basics', 'duration_weeks': 4, 'projects': ['Console Games', 'CLI Tools']},
            {'step': 2, 'skill': 'OOP in Python', 'duration_weeks': 3, 'projects': ['Design Patterns', 'SOLID Principles']},
            {'step': 3, 'skill': 'Django', 'duration_weeks': 8, 'projects': ['Blog Platform', 'Social Network']},
            {'step': 4, 'skill': 'Data Science', 'duration_weeks': 8, 'projects': ['Data Analysis', 'ML Models']},
        ]
    }
    
    return roadmaps.get(target_skill, [
        {'step': 1, 'skill': target_skill, 'duration_weeks': 8, 'projects': ['Beginner Projects', 'Intermediate Projects']}
    ])


# ============= AI Chatbot Recommendations =============

# Roman Urdu / Urdu greetings and common phrases for multilingual support
_GREETINGS_EN = ['hello', 'hi', 'hey', 'good morning', 'good evening', 'howdy', 'sup', 'whats up', "what's up"]
_GREETINGS_URDU = ['salam', 'assalam', 'assalamu alaikum', 'kya haal', 'kaise ho', 'kia hal',
                    'adeeb', 'hello dost', 'hey dost', 'hy', 'aslamo alaikum', 'salam alaikum']
_ALL_GREETINGS = _GREETINGS_EN + _GREETINGS_URDU


def _words_in(text: str, words: list) -> bool:
    """Check if any word appears as a whole word in text (not as a substring of another word)."""
    for w in words:
        if re.search(r'\b' + re.escape(w) + r'\b', text):
            return True
    return False

# Expanded skill keyword map (60+ skills)
_SKILL_KEYWORDS = {
    'python': 'Python', 'javascript': 'JavaScript', 'java': 'Java', 'c++': 'C++', 'c#': 'C#',
    'react': 'React', 'node': 'Node.js', 'nodejs': 'Node.js', 'html': 'HTML', 'html5': 'HTML',
    'css': 'CSS', 'css3': 'CSS', 'django': 'Django', 'flask': 'Flask', 'sql': 'SQL',
    'machine learning': 'Machine Learning', 'ml': 'Machine Learning', 'ai': 'AI',
    'artificial intelligence': 'AI', 'deep learning': 'Deep Learning',
    'photoshop': 'Photoshop', 'figma': 'Figma', 'ui': 'UI/UX Design', 'ui/ux': 'UI/UX Design',
    'ux': 'UI/UX Design', 'design': 'UI/UX Design', 'graphic design': 'Graphic Design',
    'guitar': 'Guitar', 'piano': 'Piano', 'drums': 'Drums', 'singing': 'Singing',
    'english': 'English', 'spanish': 'Spanish', 'urdu': 'Urdu', 'arabic': 'Arabic',
    'french': 'French', 'german': 'German', 'chinese': 'Chinese', 'japanese': 'Japanese',
    'data science': 'Data Science', 'devops': 'DevOps', 'docker': 'Docker',
    'kubernetes': 'Kubernetes', 'aws': 'AWS', 'azure': 'Azure', 'gcp': 'GCP',
    'flutter': 'Flutter', 'dart': 'Dart', 'swift': 'Swift', 'kotlin': 'Kotlin',
    'typescript': 'TypeScript', 'vue': 'Vue.js', 'vuejs': 'Vue.js', 'angular': 'Angular',
    'nextjs': 'Next.js', 'next.js': 'Next.js', 'nuxt': 'Nuxt.js',
    'mongodb': 'MongoDB', 'postgresql': 'PostgreSQL', 'mysql': 'MySQL', 'redis': 'Redis',
    'git': 'Git', 'github': 'GitHub', 'linux': 'Linux', 'bash': 'Bash', 'shell': 'Bash',
    'video editing': 'Video Editing', 'photography': 'Photography', 'cinematography': 'Cinematography',
    'excel': 'Excel', 'powerpoint': 'PowerPoint', 'word': 'Microsoft Word',
    'marketing': 'Marketing', 'seo': 'SEO', 'copywriting': 'Copywriting',
    'content writing': 'Content Writing', 'blogging': 'Blogging',
    'blockchain': 'Blockchain', 'web3': 'Web3', 'crypto': 'Cryptocurrency',
    'cybersecurity': 'Cyber Security', 'ethical hacking': 'Ethical Hacking',
    'rust': 'Rust', 'go': 'Go', 'golang': 'Go', 'ruby': 'Ruby', 'php': 'PHP',
    'laravel': 'Laravel', 'tailwind': 'Tailwind CSS', 'tailwind css': 'Tailwind CSS',
    'sass': 'SASS', 'bootstrap': 'Bootstrap', 'jquery': 'jQuery',
    'three.js': 'Three.js', 'threejs': 'Three.js', 'webgl': 'WebGL',
    'blender': 'Blender', 'unity': 'Unity', 'unreal': 'Unreal Engine', 'godot': 'Godot',
    'excel advanced': 'Excel', 'power bi': 'Power BI', 'tableau': 'Tableau',
    'accounting': 'Accounting', 'finance': 'Finance', 'investing': 'Investing',
    'public speaking': 'Public Speaking', 'leadership': 'Leadership',
    'project management': 'Project Management', 'agile': 'Agile', 'scrum': 'Scrum',
}


def _detect_language(text: str) -> str:
    """Detect if text contains Roman Urdu/Urdu."""
    urdu_indicators = ['kya', 'hai', 'hain', 'kaise', 'karo', 'mujhe', 'batao',
                       'chahiye', 'ho', 'mera', 'tera', 'yah', 'woh', 'aur', 'yaar',
                       'sikha', 'seekh', 'aap', 'tum', 'mein', 'hum', 'apna',
                       'koi', 'nahi', 'haan', 'theek', 'accha', 'bura']
    words = text.lower().split()
    urdu_count = sum(1 for w in words if w in urdu_indicators)
    if urdu_count >= 2 or any(g in text.lower() for g in _GREETINGS_URDU):
        return 'urdu'
    return 'en'


def _gemini_chat(user_query: str, user_data: Dict, platform_users: List[Dict],
                 history: List[Dict] = None) -> str:
    """Call Google Gemini API for chatbot response with conversation history."""
    from google import genai
    from google.genai import types

    api_key = os.environ.get('GOOGLE_API_KEY', '')
    if not api_key:
        return ''

    try:
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=15000))
    except Exception:
        return ''

    user_name = user_data.get('name', 'User')
    my_offered = user_data.get('offeredSkill', [])
    my_requested = user_data.get('requestedSkill', [])

    # Build compact platform user list
    user_list_text = ''
    if platform_users:
        lines = []
        for u in platform_users[:30]:
            offered = ', '.join(u.get('offeredSkill', [])) or 'none'
            rating = u.get('rating', 0)
            rating_str = f" [rating: {rating}/5]" if rating else ""
            lines.append(f"- {u['name']}{rating_str} teaches: {offered}")
        user_list_text = '\n'.join(lines)

    # Detect language
    lang = _detect_language(user_query)
    lang_instruction = ""
    if lang == 'urdu':
        lang_instruction = "\nThe user is writing in Roman Urdu. You MUST reply in Roman Urdu as well. Keep it natural and conversational."

    system_prompt = f"""You are SwapSkills AI, a friendly, smart, and helpful assistant for the SkillSwap platform.
SkillSwap is a peer-to-peer skill swapping website where users offer skills they know and seek skills they want to learn. Users earn coins, achievements, trust scores, and can book sessions.
{lang_instruction}

PLATFORM FEATURES:
- Skill Swapping: Users request swaps with others to teach/learn skills
- Coins System: Earn coins by completing swaps, getting good ratings
- Achievements/Badges: Unlock badges for milestones (first swap, 5 swaps, 10 swaps, etc.)
- Trust Score: Based on ratings, completed swaps, response time
- Skill Verification: Users can verify skills via quiz
- Skill Room: Private workspace for each swap (chat, files, notes, sessions, progress tracking)
- Leaderboard: Top users ranked by activity
- Profile: Users list offered skills and seeking skills

About the current user:
- Name: {user_name}
- Skills they offer: {', '.join(my_offered) if my_offered else 'none yet'}
- Skills they want to learn: {', '.join(my_requested) if my_requested else 'not specified yet'}

Available users on the platform (who can teach):
{user_list_text if user_list_text else 'No other users registered yet.'}

RULES:
- Be helpful, friendly, and concise. Use simple language.
- When someone asks to learn a skill, recommend real users from the platform list who teach that skill. Include their name and skills.
- When recommending, format as: "- Name (teaches: Skill1, Skill2)"
- You can suggest learning roadmaps, explain how SkillSwap works, help with platform questions.
- You can explain coins, achievements, trust score, skill verification.
- Keep responses under 200 words unless the user asks for detail.
- Use simple formatting with line breaks. Do NOT use markdown headers (#). Use bullet points with dashes (-).
- If greeting in Roman Urdu, reply in Roman Urdu. If greeting in English, reply in English.
- Be conversational and warm, not robotic.
- If you don't know something about the platform, say so honestly.
"""

    # Build contents list with history for multi-turn chat
    contents = []

    # Add conversation history (last 10 messages for context)
    if history:
        for msg in history[-10:]:
            role = 'user' if msg.get('role') == 'user' else 'model'
            contents.append({'role': role, 'parts': [{'text': msg.get('content', '')}]})

    # Add current query
    contents.append({'role': 'user', 'parts': [{'text': f"{system_prompt}\n\nUser: {user_query}"}]})

    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=contents,
            config=types.GenerateContentConfig(
                max_output_tokens=600,
                temperature=0.7,
            )
        )
        text = response.text or ''
        # Clean up any markdown headers the AI might add
        text = text.replace('### ', '').replace('## ', '# ')
        return text.strip()
    except Exception:
        return ''


def _rule_based_chat(user_query: str, user_data: Dict, platform_users: List[Dict]) -> str:
    """Fallback chatbot using keyword matching + real Firestore users."""
    q = user_query.lower().strip()
    user_name = user_data.get('name', 'there')
    my_offered = user_data.get('offeredSkill', [])
    my_requested = user_data.get('requestedSkill', [])

    # Detect language
    lang = _detect_language(q)
    is_urdu = lang == 'urdu'

    # ---- GREETINGS ----
    if _words_in(q, _ALL_GREETINGS):
        if is_urdu:
            return (f"Wa Alaikum Assalam {user_name}! SkillSwap mein aapka welcome hai.\n\n"
                    "Main aapki madad kar sakta hoon:\n"
                    "- Kisi bhi skill ka teacher dhoondna\n"
                    "- Learning roadmap banana\n"
                    "- SkillSwap kaise kaam karta hai samajhna\n"
                    "- Agli skill kya seekhni hai decide karna\n\n"
                    "Aapko kya chahiye?")
        return (f"Hi {user_name}! Welcome to SwapSkills.\n\n"
                "I can help you:\n"
                "- Find a teacher for any skill\n"
                "- Get a learning roadmap\n"
                "- Understand how SkillSwap works\n"
                "- Know what skills to learn next\n\n"
                "What would you like to do?")

    # ---- COINS / REWARDS ----
    if any(w in q for w in ['coin', 'coins', 'reward', 'points', 'paise',
                            'coins kaise', 'reward kaise', 'kamao']):
        if is_urdu:
            return ("Coins yun kamao:\n"
                    "- Swap complete karo: 100 coins\n"
                    "- Acchi rating milti hai: coins bonus\n"
                    "- Daily login streak: 5 coins per din\n"
                    "- Doosron ki madad karo: 25 coins\n\n"
                    "Coins se kya hota hai:\n"
                    "- Bronze: Basic features\n"
                    "- Silver: Premium matching\n"
                    "- Gold: Premium matching + profile highlight\n"
                    "- Platinum: Sab kuch + AI mentor\n\n"
                    "Profile pe jaake apna coin balance dekho!")
        return ("How to earn coins:\n"
                "- Complete a swap: 100 coins\n"
                "- Get good ratings: bonus coins\n"
                "- Daily login streak: 5 coins per day\n"
                "- Help others: 25 coins\n\n"
                "Coin levels:\n"
                "- Bronze: Basic features\n"
                "- Silver: Premium matching\n"
                "- Gold: Premium matching + profile highlight\n"
                "- Platinum: Everything + AI mentor\n\n"
                "Check your coin balance on your profile page!")

    # ---- ACHIEVEMENTS / BADGES ----
    if any(w in q for w in ['achievement', 'badge', 'badges', 'unlock', 'milestone',
                            'trophy', 'level up']):
        return ("Achievements & Badges you can unlock:\n"
                "- First Swap: Complete your first swap\n"
                "- Swap Master: Complete 5 swaps\n"
                "- Skill Guru: Complete 10 swaps\n"
                "- Top Rated: Maintain 4.8+ rating\n"
                "- Teaching Master: 100+ hours teaching\n"
                "- Gold Mentor: 500+ hours teaching\n\n"
                "Badges appear on your profile and help build trust!\n"
                "Keep swapping to unlock more!")

    # ---- TRUST SCORE ----
    if any(w in q for w in ['trust', 'trust score', 'reputation', 'credibility',
                            'bharosa', 'trust kaise']):
        return ("Your Trust Score is calculated based on:\n"
                "- Verified skills (+5 per skill, max 20)\n"
                "- Average rating (up to 20 points)\n"
                "- Completed swaps (+2 per swap, max 20)\n"
                "- Response time (up to 15 points)\n"
                "- Account age (up to 5 points)\n\n"
                "A higher trust score means better matches and more visibility!\n"
                "Keep your response time low and complete swaps to boost it.")

    # ---- SKILL VERIFICATION ----
    if any(w in q for w in ['verify', 'verification', 'quiz', 'test my skill',
                            'prove', 'skill test']):
        return ("Skill Verification helps prove your expertise!\n\n"
                "How it works:\n"
                "- Go to your profile and click 'Verify Skill'\n"
                "- Take a short quiz on that skill\n"
                "- Pass the quiz to get verified\n"
                "- Verified skills boost your trust score\n\n"
                "Currently available for: Python, JavaScript, React\n"
                "More skills coming soon!")

    # ---- SKILL ROOM / WORKSPACE ----
    if any(w in q for w in ['skill room', 'workspace', 'private room',
                            'chat room', 'my room', 'skillroom']):
        return ("Skill Room is your private workspace for each swap!\n\n"
                "Features:\n"
                "- Real-time chat with your swap partner\n"
                "- File sharing (notes, code, resources)\n"
                "- Shared notes (collaborative)\n"
                "- Session scheduling\n"
                "- Progress tracking\n"
                "- Meeting links (Zoom, Google Meet)\n\n"
                "When a swap is accepted, a Skill Room is automatically created!\n"
                "Find it under 'Skill Rooms' in the navigation.")

    # ---- HOW DOES IT WORK ----
    if any(w in q for w in ['how does', 'how work', 'what is swapskill', 'what is this',
                            'how do i use', 'what can you do', 'kya karta hai',
                            'kaise kaam karta', 'kaise kare', 'samjho', 'explain']):
        if is_urdu:
            return ("SkillSwap ek peer-to-peer skill trading platform hai!\n\n"
                    "Yeh kaise kaam karta hai:\n"
                    "- Apni skills add karo (jo seekha sakte ho)\n"
                    "- Skills add karo jo seekhna chahte ho\n"
                    "- AI aapko sahi logon se match karta hai\n"
                    "- Swap request bhejo aur seekhna shuru karo!\n"
                    "- Coins, badges, aur trust score kamao\n\n"
                    "Tip: Pura profile bharo, better matches milenge!")
        return ("SkillSwap is a peer-to-peer skill trading platform!\n\n"
                "Here's how it works:\n"
                "- List skills you can teach (offered skills)\n"
                "- List skills you want to learn (seeking skills)\n"
                "- Our AI matches you with the right people\n"
                "- Request a swap and start learning!\n"
                "- Earn coins, badges, and trust score as you go\n\n"
                "Tip: The more complete your profile, the better matches you get!")

    # ---- FIND TEACHER / LEARN ----
    # Skill-specific teacher search (match longer keywords first to avoid false positives)
    found_skill = None
    sorted_keywords = sorted(_SKILL_KEYWORDS.items(), key=lambda x: len(x[0]), reverse=True)
    for kw, skill_name in sorted_keywords:
        if len(kw) <= 3:
            if re.search(r'\b' + re.escape(kw) + r'\b', q):
                found_skill = skill_name
                break
        else:
            if kw in q:
                found_skill = skill_name
                break

    wants_to_learn = any(w in q for w in ['learn', 'teach me', 'want to know', 'study',
                                           'help me with', 'find me', 'looking for', 'need a',
                                           'seekhna', 'sikhao', 'dhoondho', 'mujhe chahiye',
                                           'kahan milega', 'skill chahiye'])

    # Roadmap request (check before teacher search)
    if 'roadmap' in q or 'learning path' in q or 'learning plan' in q or 'roadmap banao' in q:
        if found_skill:
            roadmap = generate_learning_roadmap(found_skill + ' Developer')
            steps = '\n'.join([f"{s['step']}. {s['skill']} ({s['duration_weeks']} weeks)" for s in roadmap])
            return (f"Here's a {found_skill} learning roadmap:\n\n{steps}\n\n"
                    f"Total estimated time: {sum(s['duration_weeks'] for s in roadmap)} weeks.\n"
                    f"Want me to find teachers on SwapSkills for any of these steps?")
        if is_urdu:
            return ("Kis skill ka roadmap chahiye? Aise bolo:\n"
                    "- 'Python ka roadmap banao'\n"
                    "- 'JavaScript learning path dikhao'")
        return ("Which skill do you want a roadmap for? Tell me something like:\n"
                "- 'Give me a Python roadmap'\n"
                "- 'Show me a web development learning path'")

    if found_skill and wants_to_learn:
        matching_teachers = [u for u in platform_users if found_skill in u.get('offeredSkill', [])]
        if matching_teachers:
            teacher_lines = []
            for t in matching_teachers[:5]:
                rating = t.get('rating', 0)
                stars = f" ({rating}/5)" if rating else ""
                teacher_lines.append(f"- {t['name']}{stars}")
            teachers_text = '\n'.join(teacher_lines)
            if is_urdu:
                return (f"Zabardast! Yeh log {found_skill} sikhaate hain:\n\n"
                        f"{teachers_text}\n\n"
                        f"Inki profile pe jaake swap request bhejo!")
            return (f"Great choice! Here are users who teach {found_skill}:\n\n"
                    f"{teachers_text}\n\n"
                    f"Visit their profile and send a swap request to start learning!")
        if is_urdu:
            return (f"Abhi {found_skill} ke liye koi teacher nahi mila platform pe.\n\n"
                    f"Aap apni Seeking Skills mein {found_skill} add karo, hum batayenge jab koi aaye!")
        return (f"No teachers found for {found_skill} yet on the platform.\n\n"
                f"You can add {found_skill} to your 'Seeking Skills' and we'll notify you when someone joins who can teach it!")

    if found_skill and not wants_to_learn:
        matching_teachers = [u for u in platform_users if found_skill in u.get('offeredSkill', [])]
        if matching_teachers:
            names = ', '.join([t['name'] for t in matching_teachers[:3]])
            return (f"{found_skill} is available on SwapSkills! Users who teach it: {names}.\n\n"
                    f"Would you like me to help you request a swap?")
        return (f"{found_skill} is not yet available on the platform.\n\n"
                f"You could be the first to offer it! Add it to your offered skills in your profile.")

    # ---- RECOMMENDATIONS ----
    if any(w in q for w in ['what should i learn', 'recommend', 'what next', 'suggest',
                            'what to learn', 'aur kya', 'agla skill', 'kya sikhu']):
        if my_offered:
            related = {
                'Python': ['Django', 'Flask', 'Data Science', 'Machine Learning'],
                'JavaScript': ['React', 'Node.js', 'TypeScript', 'Vue.js'],
                'HTML': ['CSS', 'JavaScript', 'React'],
                'CSS': ['JavaScript', 'Tailwind CSS', 'React'],
                'React': ['Node.js', 'GraphQL', 'Next.js'],
                'Java': ['Spring Boot', 'Kotlin', 'Android Development'],
                'C++': ['Data Structures', 'Game Development', 'Rust'],
                'Node.js': ['React', 'MongoDB', 'GraphQL'],
                'Django': ['React', 'Docker', 'PostgreSQL'],
            }
            suggestions = []
            for skill in my_offered:
                suggestions.extend(related.get(skill, []))
            suggestions = list(dict.fromkeys(suggestions))
            if suggestions:
                sug_list = '\n'.join([f"- {s}" for s in suggestions[:5]])
                return (f"Based on your skills ({', '.join(my_offered)}), "
                        f"you might enjoy learning:\n\n{sug_list}\n\n"
                        f"Want me to find teachers for any of these?")
        if is_urdu:
            return ("Achhi recommendation dene ke liye pehle apni profile mein skills add karo!\n\n"
                    "Phir main suggest karunga natural next skills.")
        return ("To give you the best recommendation, first add skills you know to your profile!\n\n"
                "Then I can suggest natural next skills based on your experience.")

    # ---- POPULAR SKILLS ----
    if any(w in q for w in ['popular', 'trending', 'most common', 'top skills',
                            'sabse zyada', 'kaun si skill']):
        all_skills = {}
        for u in platform_users:
            for s in u.get('offeredSkill', []):
                all_skills[s] = all_skills.get(s, 0) + 1
        if all_skills:
            top = sorted(all_skills.items(), key=lambda x: x[1], reverse=True)[:8]
            skills_list = '\n'.join([f"- {s} ({c} teachers)" for s, c in top])
            return f"Most popular skills on SwapSkills:\n\n{skills_list}\n\nWant to learn any of these?"
        return "Not enough data yet to show popular skills. Check back later!"

    # ---- MY SKILLS / PROFILE ----
    if any(w in q for w in ['my skills', 'what do i offer', 'my profile', 'my offered',
                            'meri skill', 'mujhe kya aata', 'mere skills']):
        if my_offered:
            return (f"Your offered skills: {', '.join(my_offered)}\n"
                    f"Your seeking skills: {', '.join(my_requested) if my_requested else 'not set yet'}\n\n"
                    f"You can manage these from your profile page.")
        return "You haven't added any skills yet. Go to your profile and add skills you can teach!"

    # ---- LEADERBOARD ----
    if any(w in q for w in ['leaderboard', 'top users', 'rank', 'ranking',
                            'sabse acche', 'number one']):
        return ("The leaderboard ranks users based on:\n"
                "- Completed swaps (30% weight)\n"
                "- Average rating (25% weight)\n"
                "- Teaching hours (25% weight)\n"
                "- Verified skills (20% weight)\n\n"
                "Check the leaderboard page to see top users!\n"
                "Keep swapping and teaching to climb the ranks.")

    # ---- THANK YOU ----
    if any(w in q for w in ['thank', 'thanks', 'shukriya', 'thank you', 'bohot shukriya',
                            'meherbani']):
        if is_urdu:
            return ("Aapka shukriya! Agar koi aur sawal ho to zaroor poochho. 😊\n"
                    "Happy swapping!")
        return ("You're welcome! If you have any more questions, feel free to ask.\n"
                "Happy swapping!")

    # ---- DEFAULT ----
    if is_urdu:
        return (f"Hi {user_name}! Main yeh madad kar sakta hoon:\n\n"
                "- **Teacher dhoondo**: Bolo 'Mujhe Python teacher chahiye'\n"
                "- **Roadmap**: Bolo 'JavaScript ka roadmap banao'\n"
                "- **Recommendation**: Bolo 'Aur kya sikhu?'\n"
                "- **Popular skills**: Bolo 'Kaun si skill sabse zyada hai?'\n"
                "- **How it works**: Bolo 'SkillSwap kaise kaam karta hai?'\n\n"
                "Aapko kya jaanna hai?")
    return (f"Hi {user_name}! I can help you with:\n\n"
            "- Find teachers: Say 'Find me a Python teacher'\n"
            "- Learning roadmap: Say 'Give me a JavaScript roadmap'\n"
            "- Recommendations: Say 'What should I learn next?'\n"
            "- Popular skills: Say 'What are the popular skills?'\n"
            "- How it works: Say 'How does SkillSwap work?'\n"
            "- Coins: Say 'How do I earn coins?'\n"
            "- Trust score: Say 'How does trust score work?'\n\n"
            "What would you like to know?")


def get_chatbot_recommendation(user_query: str, user_data: Dict,
                               platform_users: List[Dict] = None,
                               history: List[Dict] = None) -> str:
    """Get AI chatbot response. Tries Gemini first, falls back to rule-based."""
    if platform_users is None:
        platform_users = []

    # Try Gemini API first (with conversation history)
    gemini_response = _gemini_chat(user_query, user_data, platform_users, history)
    if gemini_response:
        return gemini_response

    # Fallback to rule-based
    return _rule_based_chat(user_query, user_data, platform_users)


# ============= Analytics =============

def get_platform_stats() -> Dict:
    """Get platform-wide statistics for dashboard."""
    # In production, these would come from database aggregation
    return {
        'total_users': 0,
        'active_users_this_month': 0,
        'total_swaps': 0,
        'successful_swaps': 0,
        'success_rate': 0,
        'total_hours_taught': 0,
        'avg_rating': 0,
        'most_popular_skills': [],
        'user_growth_rate': 0,
    }

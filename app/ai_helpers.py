# ai_helpers.py - AI/ML functions for SkillSwap features

import os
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

def _gemini_chat(user_query: str, user_data: Dict, platform_users: List[Dict]) -> str:
    """Call Google Gemini API for chatbot response."""
    from google import genai
    from google.genai import types

    api_key = os.environ.get('GOOGLE_API_KEY', '')
    if not api_key:
        return ''

    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=10000))

    user_name = user_data.get('name', 'User')
    my_offered = user_data.get('offeredSkill', [])
    my_requested = user_data.get('requestedSkill', [])

    # Build a compact list of platform users with their skills
    user_list_text = ''
    if platform_users:
        lines = []
        for u in platform_users[:30]:
            offered = ', '.join(u.get('offeredSkill', [])) or 'none'
            lines.append(f"- {u['name']} (ID: {u['userId']}) teaches: {offered}")
        user_list_text = '\n'.join(lines)

    system_prompt = f"""You are SwapSkills AI, a friendly assistant for the SkillSwap platform.
SkillSwap is a peer-to-peer skill swapping website where users offer skills they know and seek skills they want to learn. Users earn coins, achievements, trust scores, and can book sessions.

About the current user:
- Name: {user_name}
- Skills they offer: {', '.join(my_offered) if my_offered else 'none yet'}
- Skills they want to learn: {', '.join(my_requested) if my_requested else 'not specified yet'}

Available users on the platform (who can teach):
{user_list_text if user_list_text else 'No other users registered yet.'}

Rules:
- Be helpful, friendly, and concise.
- When someone asks to learn a skill, recommend real users from the platform list above who teach that skill.
- When recommending, include their name and what they teach.
- You can suggest learning roadmaps, explain how SkillSwap works, and help with platform questions.
- Keep responses under 200 words unless the user asks for detail.
- Use simple formatting with line breaks for readability. Do NOT use markdown headers (#). Use bullet points with dashes.
"""

    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=f"{system_prompt}\n\nUser: {user_query}",
            config=types.GenerateContentConfig(
                max_output_tokens=500,
                temperature=0.7,
            )
        )
        return response.text
    except Exception:
        return ''


def _rule_based_chat(user_query: str, user_data: Dict, platform_users: List[Dict]) -> str:
    """Fallback chatbot using keyword matching + real Firestore users."""
    q = user_query.lower()
    user_name = user_data.get('name', 'there')
    my_offered = user_data.get('offeredSkill', [])
    my_requested = user_data.get('requestedSkill', [])

    # Greetings
    if any(w in q for w in ['hello', 'hi', 'hey', 'good morning', 'good evening', 'howdy']):
        return (f"Hi {user_name}! Welcome to SwapSkills.\n\n"
                "I can help you:\n"
                "- Find a teacher for any skill\n"
                "- Get a learning roadmap\n"
                "- Understand how SkillSwap works\n"
                "- Know what skills to learn next\n\n"
                "What would you like to do?")

    # How does skillswap work
    if any(w in q for w in ['how does', 'how work', 'what is swapskill', 'what is this', 'how do i use']):
        return ("SkillSwap is a peer-to-peer skill trading platform!\n\n"
                "Here's how it works:\n"
                "- List skills you can teach (offered skills)\n"
                "- List skills you want to learn (seeking skills)\n"
                "- Our AI matches you with the right people\n"
                "- Request a swap and start learning!\n"
                "- Earn coins, badges, and trust score as you go\n\n"
                "Tip: The more complete your profile, the better matches you get!")

    # Skill-specific teacher search
    skill_keywords = {
        'python': 'Python', 'javascript': 'JavaScript', 'java': 'Java', 'c++': 'C++',
        'react': 'React', 'node': 'Node.js', 'nodejs': 'Node.js', 'html': 'HTML',
        'css': 'CSS', 'django': 'Django', 'flask': 'Flask', 'sql': 'SQL',
        'machine learning': 'Machine Learning', 'ml': 'Machine Learning', 'ai': 'AI',
        'photoshop': 'Photoshop', 'figma': 'Figma', 'ui': 'UI/UX Design',
        'ux': 'UI/UX Design', 'design': 'UI/UX Design', 'guitar': 'Guitar',
        'piano': 'Piano', 'english': 'English', 'spanish': 'Spanish',
        'data science': 'Data Science', 'devops': 'DevOps', 'docker': 'Docker',
        'kubernetes': 'Kubernetes', 'aws': 'AWS', 'flutter': 'Flutter',
        'swift': 'Swift', 'kotlin': 'Kotlin', 'typescript': 'TypeScript',
        'vue': 'Vue.js', 'angular': 'Angular', 'nextjs': 'Next.js', 'next.js': 'Next.js',
        'mongodb': 'MongoDB', 'postgresql': 'PostgreSQL', 'mysql': 'MySQL',
        'git': 'Git', 'linux': 'Linux', 'bash': 'Bash',
        'video editing': 'Video Editing', 'photography': 'Photography',
        'excel': 'Excel', 'powerpoint': 'PowerPoint',
        'marketing': 'Marketing', 'seo': 'SEO', 'copywriting': 'Copywriting',
    }

    found_skill = None
    for kw, skill_name in skill_keywords.items():
        if kw in q:
            found_skill = skill_name
            break

    # Roadmap request (check before teacher search so "Python roadmap" works)
    if 'roadmap' in q or 'learning path' in q or 'learning plan' in q:
        if found_skill:
            roadmap = generate_learning_roadmap(found_skill + ' Developer')
            steps = '\n'.join([f"{s['step']}. {s['skill']} ({s['duration_weeks']} weeks)" for s in roadmap])
            return (f"Here's a {found_skill} learning roadmap:\n\n{steps}\n\n"
                    f"Total estimated time: {sum(s['duration_weeks'] for s in roadmap)} weeks.\n"
                    f"Want me to find teachers on SwapSkills for any of these steps?")
        return ("Which skill do you want a roadmap for? Tell me something like:\n"
                "- 'Give me a Python roadmap'\n"
                "- 'Show me a web development learning path'")

    # Detect if user wants to learn something
    wants_to_learn = any(w in q for w in ['learn', 'teach me', 'want to know', 'study', 'help me with', 'find me', 'looking for', 'need a'])

    found_skill = None
    for kw, skill_name in skill_keywords.items():
        if kw in q:
            found_skill = skill_name
            break

    if found_skill and wants_to_learn:
        # Search real platform users
        matching_teachers = [u for u in platform_users if found_skill in u.get('offeredSkill', [])]
        if matching_teachers:
            teacher_lines = []
            for t in matching_teachers[:5]:
                rating = t.get('rating', 0)
                stars = f" ({rating}/5)" if rating else ""
                teacher_lines.append(f"- {t['name']}{stars}")
            teachers_text = '\n'.join(teacher_lines)
            return (f"Great choice! Here are users who teach {found_skill}:\n\n"
                    f"{teachers_text}\n\n"
                    f"Visit their profile and send a swap request to start learning!")
        else:
            return (f"No teachers found for {found_skill} yet on the platform.\n\n"
                    f"You can add {found_skill} to your 'Seeking Skills' and we'll notify you when someone joins who can teach it!")

    if found_skill and not wants_to_learn:
        matching_teachers = [u for u in platform_users if found_skill in u.get('offeredSkill', [])]
        if matching_teachers:
            names = ', '.join([t['name'] for t in matching_teachers[:3]])
            return (f"{found_skill} is available on SwapSkills! Users who teach it: {names}.\n\n"
                    f"Would you like me to help you request a swap?")
        else:
            return (f"{found_skill} is not yet available on the platform.\n\n"
                    f"You could be the first to offer it! Add it to your offered skills in your profile.")

    # What should I learn next
    if any(w in q for w in ['what should i learn', 'recommend', 'what next', 'suggest', 'what to learn']):
        if my_offered:
            related = {
                'Python': ['Django', 'Flask', 'Data Science', 'Machine Learning'],
                'JavaScript': ['React', 'Node.js', 'TypeScript', 'Vue.js'],
                'HTML': ['CSS', 'JavaScript', 'React'],
                'CSS': ['JavaScript', 'Tailwind CSS', 'React'],
                'React': ['Node.js', 'GraphQL', 'Next.js'],
                'Java': ['Spring Boot', 'Kotlin', 'Android Development'],
                'C++': ['Data Structures', 'Game Development', 'Rust'],
            }
            suggestions = []
            for skill in my_offered:
                suggestions.extend(related.get(skill, []))
            suggestions = list(dict.fromkeys(suggestions))  # unique, preserve order
            if suggestions:
                sug_list = '\n'.join([f"- {s}" for s in suggestions[:5]])
                return (f"Based on your skills ({', '.join(my_offered)}), "
                        f"you might enjoy learning:\n\n{sug_list}\n\n"
                        f"Want me to find teachers for any of these?")
        return ("To give you the best recommendation, first add skills you know to your profile!\n\n"
                "Then I can suggest natural next skills based on your experience.")

    # Platform stats / popular skills
    if any(w in q for w in ['popular', 'trending', 'most common', 'top skills']):
        all_skills = {}
        for u in platform_users:
            for s in u.get('offeredSkill', []):
                all_skills[s] = all_skills.get(s, 0) + 1
        if all_skills:
            top = sorted(all_skills.items(), key=lambda x: x[1], reverse=True)[:8]
            skills_list = '\n'.join([f"- {s} ({c} teachers)" for s, c in top])
            return f"Most popular skills on SwapSkills:\n\n{skills_list}\n\nWant to learn any of these?"
        return "Not enough data yet to show popular skills. Check back later!"

    # My skills / profile help
    if any(w in q for w in ['my skills', 'what do i offer', 'my profile', 'my offered']):
        if my_offered:
            return (f"Your offered skills: {', '.join(my_offered)}\n"
                    f"Your seeking skills: {', '.join(my_requested) if my_requested else 'not set yet'}\n\n"
                    f"You can manage these from your profile page.")
        return "You haven't added any skills yet. Go to your profile and add skills you can teach!"

    # Default response
    return (f"Hi {user_name}! I can help you with:\n\n"
            "- **Find teachers**: Say 'Find me a Python teacher'\n"
            "- **Learning roadmap**: Say 'Give me a JavaScript roadmap'\n"
            "- **Recommendations**: Say 'What should I learn next?'\n"
            "- **Popular skills**: Say 'What are the popular skills?'\n"
            "- **How it works**: Say 'How does SkillSwap work?'\n\n"
            "What would you like to know?")


def get_chatbot_recommendation(user_query: str, user_data: Dict, platform_users: List[Dict] = None) -> str:
    """Get AI chatbot response. Tries Gemini first, falls back to rule-based."""
    if platform_users is None:
        platform_users = []

    # Try Gemini API first
    gemini_response = _gemini_chat(user_query, user_data, platform_users)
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

# utils.py - Utility functions for API responses, security, and helpers

from functools import wraps
from flask import session, jsonify, request
from datetime import datetime
import re
import json

# ============= API Response Utilities =============

def api_response(status='success', message='', data=None, code=200):
    """Standardized API response format."""
    response = {
        'status': status,
        'message': message,
        'timestamp': datetime.utcnow().isoformat(),
    }
    if data is not None:
        response['data'] = data
    return jsonify(response), code


def success_response(message='Success', data=None, code=200):
    """Success API response."""
    return api_response('success', message, data, code)


def error_response(message='Error occurred', code=400, data=None):
    """Error API response."""
    return api_response('error', message, data, code)


def validation_error(field='', message='Validation failed', code=422):
    """Validation error response."""
    return api_response('validation_error', message, {'field': field}, code)


# ============= Input Validation =============

def validate_email(email):
    """Validate email format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_password(password):
    """
    Validate password strength.
    - At least 8 characters
    - Contains uppercase and lowercase
    - Contains digit
    - Contains special character
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain uppercase letter"
    if not re.search(r'[a-z]', password):
        return False, "Password must contain lowercase letter"
    if not re.search(r'\d', password):
        return False, "Password must contain digit"
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain special character"
    return True, "Valid"


def validate_username(username):
    """Validate username format (alphanumeric and underscore, 3-20 chars)."""
    if len(username) < 3 or len(username) > 20:
        return False, "Username must be 3-20 characters"
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return False, "Username can only contain letters, numbers, and underscore"
    return True, "Valid"


def sanitize_input(text, max_length=500):
    """Sanitize user input to prevent XSS."""
    if not isinstance(text, str):
        return str(text)[:max_length]
    
    # Remove dangerous HTML tags
    dangerous_tags = ['<script', '<iframe', 'javascript:', 'onerror=', 'onclick=']
    text_lower = text.lower()
    for tag in dangerous_tags:
        if tag in text_lower:
            return ""
    
    return text[:max_length].strip()


# ============= Authentication Decorators =============

def login_required(f):
    """Decorator to require user login."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'status': 'error', 'message': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated_function


def require_json(f):
    """Decorator to require JSON content type."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json:
            return error_response('Content-Type must be application/json', 400)
        return f(*args, **kwargs)
    return decorated_function


# ============= Data Formatting =============

def format_timestamp(timestamp):
    """Format Firestore timestamp to readable string."""
    if isinstance(timestamp, str):
        return timestamp
    try:
        return timestamp.strftime('%Y-%m-%d %H:%M:%S')
    except:
        return str(timestamp)


def get_time_ago(timestamp):
    """Get 'time ago' format (e.g., '2 hours ago')."""
    if isinstance(timestamp, str):
        try:
            timestamp = datetime.fromisoformat(timestamp)
        except:
            return timestamp
    
    now = datetime.utcnow()
    diff = now - timestamp
    
    seconds = int(diff.total_seconds())
    
    if seconds < 60:
        return f"{seconds}s ago"
    elif seconds < 3600:
        return f"{seconds // 60}m ago"
    elif seconds < 86400:
        return f"{seconds // 3600}h ago"
    elif seconds < 604800:
        return f"{seconds // 86400}d ago"
    else:
        return f"{seconds // 604800}w ago"


# ============= String Utilities =============

def truncate(text, length=50, suffix='...'):
    """Truncate text to specified length."""
    if len(text) <= length:
        return text
    return text[:length-len(suffix)] + suffix


def slugify(text):
    """Convert text to URL-friendly slug."""
    text = text.lower()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[-\s]+', '-', text)
    return text.strip('-')


# ============= Pagination Utilities =============

def paginate(items, page=1, per_page=10):
    """Paginate a list of items."""
    page = max(1, int(page))
    per_page = max(1, int(per_page))
    
    total = len(items)
    total_pages = (total + per_page - 1) // per_page
    
    start = (page - 1) * per_page
    end = start + per_page
    
    return {
        'items': items[start:end],
        'page': page,
        'per_page': per_page,
        'total': total,
        'total_pages': total_pages,
        'has_next': page < total_pages,
        'has_prev': page > 1,
    }


# ============= JSON Utilities =============

def safe_json_dumps(obj, default_handler=None):
    """Safely convert object to JSON string."""
    def default(o):
        if isinstance(o, datetime):
            return o.isoformat()
        if default_handler:
            return default_handler(o)
        return str(o)
    
    return json.dumps(obj, default=default)


# ============= Rate Limiting =============

def check_rate_limit(client_id, max_requests=100, window_seconds=3600):
    """
    Check if client has exceeded rate limit.
    Note: This is a simple in-memory implementation.
    For production, use Redis or similar.
    """
    # This would be implemented with Redis in production
    # For now, just return True (no rate limiting)
    return True


# ============= Security Headers =============

def get_security_headers():
    """Get security headers for responses."""
    return {
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
        'X-XSS-Protection': '1; mode=block',
        'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
    }

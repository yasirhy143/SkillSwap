# middleware.py - Middleware for security, logging, and response handling

from flask import request, session, g
from functools import wraps
from datetime import datetime
import logging
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class RequestLogger:
    """Log all requests for debugging and analytics."""
    
    @staticmethod
    def log_request(method, path, user_id=None):
        """Log incoming request."""
        logger.info(f"Request: {method} {path} | User: {user_id}")
    
    @staticmethod
    def log_error(method, path, error, status_code=500, user_id=None):
        """Log errors."""
        logger.error(f"Error: {method} {path} | Status: {status_code} | Error: {error} | User: {user_id}")
    
    @staticmethod
    def log_action(action, user_id, details=''):
        """Log user actions."""
        logger.info(f"Action: {action} | User: {user_id} | Details: {details}")


class SecurityMiddleware:
    """Security checks and validations."""
    
    @staticmethod
    def check_rate_limit(identifier, max_requests=60, window_seconds=3600):
        """
        Simple in-memory rate limiting.
        In production, use Redis for distributed rate limiting.
        """
        # Placeholder - would use Redis in production
        return True
    
    @staticmethod
    def sanitize_request_data(data):
        """Sanitize request data to prevent XSS."""
        if isinstance(data, dict):
            return {k: SecurityMiddleware._sanitize_value(v) for k, v in data.items()}
        return SecurityMiddleware._sanitize_value(data)
    
    @staticmethod
    def _sanitize_value(value):
        """Sanitize individual values."""
        if isinstance(value, str):
            # Remove potential XSS vectors
            dangerous_patterns = ['<script', '<iframe', 'javascript:', 'onerror=', 'onclick=']
            value_lower = value.lower()
            for pattern in dangerous_patterns:
                if pattern in value_lower:
                    return ""
            return value.strip()
        return value
    
    @staticmethod
    def validate_json_content_type():
        """Validate that request has JSON content type."""
        if request.method in ['POST', 'PUT', 'PATCH']:
            if not request.is_json:
                return False, "Content-Type must be application/json"
        return True, "Valid"
    
    @staticmethod
    def validate_user_session():
        """Validate user session."""
        user_id = session.get('user_id')
        if not user_id:
            return False, "Not authenticated"
        return True, user_id
    
    @staticmethod
    def check_user_banned(user_id, db):
        """Check if user is banned."""
        try:
            user_doc = db.collection('users').document(user_id).get()
            if not user_doc.exists:
                return False
            return user_doc.to_dict().get('banned', False)
        except Exception as e:
            logger.error(f"Error checking banned status: {e}")
            return False


class ErrorHandler:
    """Standardized error responses."""
    
    @staticmethod
    def handle_auth_error(message="Authentication required"):
        """Handle authentication errors."""
        RequestLogger.log_error("N/A", "N/A", message, 401)
        return {
            'status': 'error',
            'message': message,
            'code': 'AUTH_ERROR',
            'timestamp': datetime.utcnow().isoformat()
        }, 401
    
    @staticmethod
    def handle_validation_error(field, message):
        """Handle validation errors."""
        return {
            'status': 'validation_error',
            'message': message,
            'field': field,
            'code': 'VALIDATION_ERROR',
            'timestamp': datetime.utcnow().isoformat()
        }, 422
    
    @staticmethod
    def handle_not_found(resource):
        """Handle not found errors."""
        return {
            'status': 'error',
            'message': f"{resource} not found",
            'code': 'NOT_FOUND',
            'timestamp': datetime.utcnow().isoformat()
        }, 404
    
    @staticmethod
    def handle_forbidden(message="Access denied"):
        """Handle forbidden errors."""
        return {
            'status': 'error',
            'message': message,
            'code': 'FORBIDDEN',
            'timestamp': datetime.utcnow().isoformat()
        }, 403
    
    @staticmethod
    def handle_server_error(error):
        """Handle server errors."""
        logger.error(f"Server error: {error}")
        return {
            'status': 'error',
            'message': 'Internal server error',
            'code': 'SERVER_ERROR',
            'timestamp': datetime.utcnow().isoformat()
        }, 500


class ResponseFormatter:
    """Format standard responses."""
    
    @staticmethod
    def success(message="Success", data=None, code=200):
        """Format success response."""
        response = {
            'status': 'success',
            'message': message,
            'timestamp': datetime.utcnow().isoformat(),
        }
        if data is not None:
            response['data'] = data
        return response, code
    
    @staticmethod
    def error(message="Error occurred", code=400, details=None):
        """Format error response."""
        response = {
            'status': 'error',
            'message': message,
            'code': code,
            'timestamp': datetime.utcnow().isoformat(),
        }
        if details:
            response['details'] = details
        return response, code
    
    @staticmethod
    def paginated(items, page, per_page, total, data_key='items'):
        """Format paginated response."""
        total_pages = (total + per_page - 1) // per_page
        return {
            'status': 'success',
            data_key: items,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'total_pages': total_pages,
                'has_next': page < total_pages,
                'has_prev': page > 1,
            },
            'timestamp': datetime.utcnow().isoformat(),
        }


def require_auth(f):
    """Decorator to require authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        is_valid, result = SecurityMiddleware.validate_user_session()
        if not is_valid:
            from flask import jsonify
            return jsonify(*ErrorHandler.handle_auth_error(result))
        g.user_id = result
        return f(*args, **kwargs)
    return decorated_function


def require_json_content(f):
    """Decorator to require JSON content type."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        is_valid, message = SecurityMiddleware.validate_json_content_type()
        if not is_valid:
            from flask import jsonify
            return jsonify(*ErrorHandler.handle_validation_error('content-type', message))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator to require admin role."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        is_valid, user_id = SecurityMiddleware.validate_user_session()
        if not is_valid:
            from flask import jsonify
            return jsonify(*ErrorHandler.handle_auth_error(user_id))
        
        admin_ids = os.environ.get('ADMIN_USER_IDS', '').split(',')
        admin_ids = [uid.strip() for uid in admin_ids if uid.strip()]
        
        if user_id not in admin_ids:
            from flask import jsonify
            return jsonify(*ErrorHandler.handle_forbidden("Admin access required"))
        
        g.user_id = user_id
        return f(*args, **kwargs)
    return decorated_function


def log_action(action_name):
    """Decorator to log user actions."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_id = session.get('user_id', 'anonymous')
            RequestLogger.log_action(action_name, user_id)
            return f(*args, **kwargs)
        return decorated_function
    return decorator

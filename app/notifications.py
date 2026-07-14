"""
Centralized notification system for SkillSwap.
Single source of truth for all in-app and email notifications.
"""
import uuid
from .firebase_config import db
from firebase_admin import firestore

# Lazy import to avoid circular imports at module level
_email_service = None


def _get_email_service():
    global _email_service
    if _email_service is None:
        from . import email_service
        _email_service = email_service
    return _email_service


def create_notification(user_id, notif_type, title, message, data=None):
    """
    Create a notification document in Firestore.
    Returns the notification ID or None on error.
    """
    try:
        notif_id = str(uuid.uuid4())[:12].upper()
        doc = {
            'notificationId': notif_id,
            'userId': user_id,
            'type': notif_type,
            'title': title,
            'message': message,
            'data': data or {},
            'read': False,
            'createdAt': firestore.SERVER_TIMESTAMP,
        }
        db.collection('notifications').document(notif_id).set(doc)
        return notif_id
    except Exception as e:
        print(f"[Notification] create_notification error: {e}")
        return None


def _get_user_email(user_id):
    """Fetch a user's email from Firestore. Returns None on failure."""
    try:
        doc = db.collection('users').document(user_id).get()
        if doc.exists:
            return doc.to_dict().get('email')
    except Exception:
        pass
    return None


def _get_user_name(user_id):
    """Fetch a user's display name from Firestore."""
    try:
        doc = db.collection('users').document(user_id).get()
        if doc.exists:
            return doc.to_dict().get('name', 'User')
    except Exception:
        pass
    return 'User'


# ------------------------------------------------------------------
#  SWAP REQUEST NOTIFICATIONS
# ------------------------------------------------------------------

def notify_swap_request_sent(sender_id, receiver_id, swap_id, offered_skill, requested_skill):
    """
    Called when User A sends a swap request to User B.
    1. In-app notification to receiver (User B).
    2. In-app confirmation notification to sender (User A).
    3. Email to receiver if configured.
    4. Email confirmation to sender if configured.
    """
    from_name = _get_user_name(sender_id)
    to_name = _get_user_name(receiver_id)
    email = _get_email_service()

    # 1. Notification to receiver
    create_notification(
        receiver_id,
        'swap_request',
        'New Swap Request',
        f'{from_name} wants to swap {offered_skill} for {requested_skill}',
        {
            'swapId': swap_id,
            'fromUserId': sender_id,
            'fromUserName': from_name,
            'link': '/see-request'
        }
    )

    # 2. Confirmation to sender
    create_notification(
        sender_id,
        'swap_sent',
        'Request Sent',
        f'Your swap request has been sent to {to_name}',
        {
            'swapId': swap_id,
            'toUserId': receiver_id,
            'toUserName': to_name,
            'link': '/see-request'
        }
    )

    # 3. Email to receiver
    receiver_email = _get_user_email(receiver_id)
    if receiver_email and email:
        email.send_swap_request_email(receiver_email, from_name, offered_skill, requested_skill)

    # 4. Email confirmation to sender
    sender_email = _get_user_email(sender_id)
    if sender_email and email:
        email.send_sender_confirmation_email(sender_email, to_name, offered_skill, requested_skill)


def notify_swap_accepted(swap_data, receiver_id):
    """
    Called when User B accepts a swap request.
    Notifies User A (the original sender).
    """
    from_name = swap_data.get('metadata', {}).get('fromUserName', 'User')
    receiver_name = swap_data.get('metadata', {}).get('toUserName', 'User')
    sender_id = swap_data.get('fromUserId')
    swap_id = swap_data.get('swapId', '')
    offered_skill = swap_data.get('offeredSkill', '')
    requested_skill = swap_data.get('requestedSkill', '')
    email = _get_email_service()

    create_notification(
        sender_id,
        'swap_accepted',
        'Swap Accepted!',
        f'{receiver_name} accepted your swap request ({offered_skill} <-> {requested_skill})',
        {
            'swapId': swap_id,
            'status': 'accepted',
            'toUserId': receiver_id,
            'link': '/see-request'
        }
    )

    sender_email = _get_user_email(sender_id)
    if sender_email and email:
        email.send_swap_accepted_email(sender_email, receiver_name, offered_skill, requested_skill)


def notify_swap_rejected(swap_data):
    """
    Called when User B rejects a swap request.
    Notifies User A (the original sender).
    """
    receiver_name = swap_data.get('metadata', {}).get('toUserName', 'User')
    sender_id = swap_data.get('fromUserId')
    swap_id = swap_data.get('swapId', '')
    email = _get_email_service()

    create_notification(
        sender_id,
        'swap_rejected',
        'Swap Declined',
        f'{receiver_name} declined your swap request',
        {
            'swapId': swap_id,
            'status': 'rejected',
            'link': '/see-request'
        }
    )

    sender_email = _get_user_email(sender_id)
    if sender_email and email:
        email.send_swap_rejected_email(sender_email, receiver_name)


def notify_swap_cancelled(swap_data, canceller_id):
    """
    Called when a user cancels a pending swap.
    Notifies the OTHER party.
    """
    sender_name = swap_data.get('metadata', {}).get('fromUserName', 'User')
    receiver_id = swap_data.get('toUserId')
    swap_id = swap_data.get('swapId', '')

    if canceller_id == receiver_id:
        notify_user_id = swap_data.get('fromUserId')
        canceller_name = swap_data.get('metadata', {}).get('toUserName', 'User')
    else:
        notify_user_id = receiver_id
        canceller_name = sender_name

    create_notification(
        notify_user_id,
        'swap_cancelled',
        'Swap Cancelled',
        f'{canceller_name} cancelled the swap request',
        {
            'swapId': swap_id,
            'status': 'cancelled',
            'link': '/see-request'
        }
    )


def notify_swap_completed(swap_data):
    """
    Called when a swap is marked as completed.
    Notifies BOTH parties.
    """
    sender_id = swap_data.get('fromUserId')
    receiver_id = swap_data.get('toUserId')
    sender_name = swap_data.get('metadata', {}).get('fromUserName', 'User')
    receiver_name = swap_data.get('metadata', {}).get('toUserName', 'User')
    swap_id = swap_data.get('swapId', '')

    create_notification(
        sender_id,
        'swap_completed',
        'Swap Completed!',
        f'Your swap with {receiver_name} has been marked as completed.',
        {
            'swapId': swap_id,
            'status': 'completed',
            'link': '/see-request'
        }
    )

    create_notification(
        receiver_id,
        'swap_completed',
        'Swap Completed!',
        f'Your swap with {sender_name} has been marked as completed.',
        {
            'swapId': swap_id,
            'status': 'completed',
            'link': '/see-request'
        }
    )


# ------------------------------------------------------------------
#  MESSAGE NOTIFICATIONS
# ------------------------------------------------------------------

def notify_new_message(sender_id, receiver_id, chat_id):
    """Notify a user that they received a new message."""
    from_name = _get_user_name(sender_id)

    create_notification(
        receiver_id,
        'message',
        'New Message',
        f'{from_name} sent you a message',
        {
            'chatId': chat_id,
            'fromUserId': sender_id,
            'fromUserName': from_name,
            'link': f'/chat/{chat_id}'
        }
    )


# ------------------------------------------------------------------
#  SYSTEM NOTIFICATIONS
# ------------------------------------------------------------------

def notify_verification(user_id, status, skill_name=''):
    """Notify user about skill verification result."""
    if status == 'approved':
        create_notification(
            user_id,
            'verification',
            'Skill Verified',
            f'Your skill "{skill_name}" has been verified.',
            {'skill': skill_name, 'link': '/profile'}
        )
    elif status == 'rejected':
        create_notification(
            user_id,
            'verification',
            'Verification Failed',
            f'Your verification for "{skill_name}" did not pass. Please try again.',
            {'skill': skill_name, 'link': '/profile'}
        )


def notify_achievement(user_id, title, message):
    """Notify user about earning an achievement."""
    create_notification(
        user_id,
        'achievement',
        title,
        message,
        {'link': '/achievements'}
    )


def notify_system(user_id, title, message, link=None):
    """Send a system-wide notification."""
    create_notification(
        user_id,
        'system',
        title,
        message,
        {'link': link or '/'}
    )


# ------------------------------------------------------------------
#  SKILL ROOM NOTIFICATIONS
# ------------------------------------------------------------------

def notify_skillroom_created(user_id, partner_name, room_id):
    """Notify user when a skill room is created for them."""
    create_notification(
        user_id,
        'skillroom_created',
        'Skill Room Created',
        f'Your skill room with {partner_name} is ready! Start learning together.',
        {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
    )


def notify_skillroom_message(user_id, sender_name, room_id):
    """Notify user of a new message in their skill room."""
    create_notification(
        user_id,
        'skillroom_message',
        'New Message in Skill Room',
        f'{sender_name} sent you a message',
        {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
    )


def notify_skillroom_file(user_id, sender_name, filename, room_id):
    """Notify user when a file is shared in their skill room."""
    create_notification(
        user_id,
        'skillroom_file',
        'File Shared in Skill Room',
        f'{sender_name} shared a file: {filename}',
        {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
    )


def notify_skillroom_session(user_id, sender_name, title, room_id):
    """Notify user when a session is scheduled."""
    create_notification(
        user_id,
        'skillroom_session',
        'Session Scheduled',
        f'{sender_name} scheduled a session: {title}',
        {'roomId': room_id, 'link': f'/skill-room/{room_id}'}
    )


def notify_skillroom_completed(user_id, room_id):
    """Notify user when a skill room is completed."""
    create_notification(
        user_id,
        'skillroom_completed',
        'Skill Room Completed!',
        'Your skill room has been marked as completed. Great work!',
        {'roomId': room_id, 'link': '/see-request'}
    )

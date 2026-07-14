"""
Email notification service for SkillSwap.
Uses Python smtplib (stdlib) — no new dependencies required.
Falls back gracefully when SMTP is not configured.
"""
import os
import smtplib
import ssl
import html as html_mod
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime


def _smtp_configured():
    """Check if SMTP environment variables are configured."""
    return bool(
        os.environ.get('SMTP_SERVER')
        and os.environ.get('SMTP_PORT')
        and os.environ.get('SMTP_USER')
        and os.environ.get('SMTP_PASS')
    )


def _get_smtp_connection():
    """Create and return an SMTP connection. Returns None if not configured."""
    if not _smtp_configured():
        return None

    server_host = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
    server_port = int(os.environ.get('SMTP_PORT', 587))
    username = os.environ.get('SMTP_USER')
    password = os.environ.get('SMTP_PASS')

    try:
        context = ssl.create_default_context()
        server = smtplib.SMTP(server_host, server_port, timeout=10)
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(username, password)
        return server
    except Exception:
        return None


def _build_base_template(title, body_html):
    """Wrap body content in a consistent email template."""
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;font-family:'Segoe UI',Tahoma,Geneva,Verdana,sans-serif;background:#f4f6f9;">
  <div style="max-width:560px;margin:30px auto;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 2px 12px rgba(0,0,0,0.08);">
    <div style="background:linear-gradient(135deg,#6366f1,#4f46e5);padding:28px 32px;text-align:center;">
      <h1 style="margin:0;color:#ffffff;font-size:22px;font-weight:700;">SwapSkills</h1>
    </div>
    <div style="padding:32px;">
      <h2 style="margin:0 0 16px;color:#1f2937;font-size:20px;">{title}</h2>
      {body_html}
      <hr style="border:none;border-top:1px solid #e5e7eb;margin:28px 0;">
      <p style="margin:0;color:#9ca3af;font-size:12px;text-align:center;">
        This is an automated notification from SwapSkills.<br>
        &copy; {datetime.now().year} SkillSwap. All Rights Reserved.
      </p>
    </div>
  </div>
</body>
</html>"""


def send_email(to_email, subject, body_html):
    """
    Send an email notification.
    Returns True on success, False if SMTP is not configured or sending fails.
    """
    if not _smtp_configured() or not to_email:
        return False

    server = _get_smtp_connection()
    if not server:
        return False

    try:
        from_addr = os.environ.get('SMTP_USER')

        msg = MIMEMultipart('alternative')
        msg['From'] = from_addr
        msg['To'] = to_email
        msg['Subject'] = subject

        plain_text = f"SwapSkills Notification: {subject}\n\nVisit https://swapskills.web.app to view details."
        msg.attach(MIMEText(plain_text, 'plain'))
        msg.attach(MIMEText(body_html, 'html'))

        server.sendmail(from_addr, to_email, msg.as_string())
        return True
    except Exception:
        return False
    finally:
        try:
            server.quit()
        except Exception:
            pass


def send_swap_request_email(to_email, from_name, offered_skill, requested_skill):
    """Send email when a swap request is received."""
    title = "New Skill Swap Request"
    safe_name = html_mod.escape(str(from_name))
    safe_offered = html_mod.escape(str(offered_skill))
    safe_requested = html_mod.escape(str(requested_skill))
    body = f"""
      <p style="color:#374151;font-size:15px;line-height:1.7;">
        <strong>{safe_name}</strong> wants to swap skills with you!
      </p>
      <div style="background:#f9fafb;border-radius:8px;padding:16px;margin:16px 0;">
        <p style="margin:0 0 6px;color:#6b7280;font-size:13px;">Swap Details:</p>
        <p style="margin:0;color:#1f2937;font-size:14px;">
          <span style="color:#6366f1;font-weight:600;">Offers:</span> {safe_offered}<br>
          <span style="color:#6366f1;font-weight:600;">Wants:</span> {safe_requested}
        </p>
      </div>
      <p style="color:#374151;font-size:14px;line-height:1.6;">
        Log in to accept or decline this request.
      </p>
      <a href="https://swapskills.web.app/see-request"
         style="display:inline-block;padding:12px 28px;background:linear-gradient(135deg,#6366f1,#4f46e5);color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;font-size:14px;">
        View Request
      </a>"""
    html = _build_base_template(title, body)
    return send_email(to_email, f"SwapSkills: {title}", html)


def send_swap_accepted_email(to_email, receiver_name, offered_skill, requested_skill):
    """Send email when a swap request is accepted."""
    title = "Your Swap Request Was Accepted!"
    safe_name = html_mod.escape(str(receiver_name))
    safe_offered = html_mod.escape(str(offered_skill))
    safe_requested = html_mod.escape(str(requested_skill))
    body = f"""
      <p style="color:#374151;font-size:15px;line-height:1.7;">
        Great news! <strong>{safe_name}</strong> has accepted your skill swap request.
      </p>
      <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:16px;margin:16px 0;">
        <p style="margin:0;color:#166534;font-size:14px;">
          <span style="font-weight:600;">Swap:</span> {safe_offered} &harr; {safe_requested}
        </p>
      </div>
      <p style="color:#374151;font-size:14px;line-height:1.6;">
        You can now start learning together! Head to your messages to coordinate.
      </p>
      <a href="https://swapskills.web.app/see-request"
         style="display:inline-block;padding:12px 28px;background:linear-gradient(135deg,#10b981,#059669);color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;font-size:14px;">
        View Swap
      </a>"""
    html = _build_base_template(title, body)
    return send_email(to_email, f"SwapSkills: {title}", html)


def send_swap_rejected_email(to_email, receiver_name):
    """Send email when a swap request is rejected."""
    title = "Swap Request Declined"
    safe_name = html_mod.escape(str(receiver_name))
    body = f"""
      <p style="color:#374151;font-size:15px;line-height:1.7;">
        Unfortunately, <strong>{safe_name}</strong> has declined your skill swap request.
      </p>
      <p style="color:#6b7280;font-size:14px;line-height:1.6;">
        Don't worry, there are many other skilled users on SwapSkills. Keep exploring!
      </p>
      <a href="https://swapskills.web.app/app"
         style="display:inline-block;padding:12px 28px;background:linear-gradient(135deg,#6366f1,#4f46e5);color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;font-size:14px;">
        Browse Skills
      </a>"""
    html = _build_base_template(title, body)
    return send_email(to_email, f"SwapSkills: {title}", html)


def send_sender_confirmation_email(to_email, target_name, offered_skill, requested_skill):
    """Send confirmation to the person who sent a swap request."""
    title = "Swap Request Sent!"
    safe_name = html_mod.escape(str(target_name))
    safe_offered = html_mod.escape(str(offered_skill))
    safe_requested = html_mod.escape(str(requested_skill))
    body = f"""
      <p style="color:#374151;font-size:15px;line-height:1.7;">
        Your skill swap request has been sent to <strong>{safe_name}</strong>.
      </p>
      <div style="background:#f9fafb;border-radius:8px;padding:16px;margin:16px 0;">
        <p style="margin:0;color:#1f2937;font-size:14px;">
          <span style="color:#6366f1;font-weight:600;">You offered:</span> {safe_offered}<br>
          <span style="color:#6366f1;font-weight:600;">You requested:</span> {safe_requested}
        </p>
      </div>
      <p style="color:#6b7280;font-size:14px;line-height:1.6;">
        You'll be notified when they respond.
      </p>"""
    html = _build_base_template(title, body)
    return send_email(to_email, f"SwapSkills: {title}", html)

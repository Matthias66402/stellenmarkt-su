"""Minimaler E-Mail-Versand über SMTP (bisher nur für die Warnung vor der
Löschung inaktiver Konten, services/retention.py).

Konfiguration über die .env:
  SMTP_HOST, SMTP_PORT (Standard 587), SMTP_USER, SMTP_PASSWORD,
  SMTP_FROM (Absender), SMTP_STARTTLS (Standard 1; 0 bei Port 465 = SSL).
Ohne SMTP_HOST/SMTP_FROM ist der Versand aus (configured() == False).
"""
import os
import smtplib
from email.message import EmailMessage


def configured():
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))


def send_mail(to, subject, body):
    """Schickt eine reine Text-Mail. Wirft bei Fehlern (smtplib/OSError)."""
    if not configured():
        raise RuntimeError("SMTP ist nicht konfiguriert (SMTP_HOST/SMTP_FROM).")
    msg = EmailMessage()
    msg["From"] = os.environ["SMTP_FROM"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    if port == 465:
        smtp = smtplib.SMTP_SSL(host, port, timeout=30)
    else:
        smtp = smtplib.SMTP(host, port, timeout=30)
    with smtp:
        if port != 465 and os.environ.get("SMTP_STARTTLS", "1") == "1":
            smtp.starttls()
        if user:
            smtp.login(user, password or "")
        smtp.send_message(msg)

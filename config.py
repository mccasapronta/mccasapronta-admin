# -*- coding: utf-8 -*-
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///cleaning_crm.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Marca/Estilo
    COMPANY_NAME = os.getenv("COMPANY_NAME", "MC CasaPronta")
    COMPANY_LOGO_URL = os.getenv("COMPANY_LOGO_URL", "https://placehold.co/200x60?text=LOGO")
    BACKGROUND_CHOICE = os.getenv("BACKGROUND_CHOICE", "claro")  # claro | escuro | imagem
    BACKGROUND_IMAGE_URL = os.getenv("BACKGROUND_IMAGE_URL", "")

    # E-mail (SMTP)
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASS = os.getenv("SMTP_PASS", "")
    FROM_EMAIL = os.getenv("FROM_EMAIL", os.getenv("SMTP_USER", ""))

    # SMS (Twilio)
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "")

    # Timezone
    TIMEZONE = os.getenv("TIMEZONE", "Europe/Lisbon")

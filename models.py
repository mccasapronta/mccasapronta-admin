# -*- coding: utf-8 -*-
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import validates

db = SQLAlchemy()

CLEAN_TYPES = ["Geral", "Profunda", "Especial"]
SUPPLIES = [
    "Detergentes do Cliente",
    "Detergentes da Empresa",
    "Equipamentos da Empresa",
    "Detergentes e Equipamentos da Empresa",
]
STATUS = ["Pendente", "Confirmado", "Anulado", "Concluído"]
SHIFTS = ["Manhã", "Tarde"]

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40), nullable=False)
    email = db.Column(db.String(120))
    address = db.Column(db.String(255), nullable=False)
    postal_code = db.Column(db.String(20), nullable=False)
    service_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", backref="customer", lazy=True)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)

    # Pedido inicial (janela de preferência)
    preferred_weekday = db.Column(db.String(20))  # "Segunda", "Terça", ...
    preferred_shift = db.Column(db.String(10))    # "Manhã" | "Tarde"

    # Agendamento definitivo
    scheduled_at = db.Column(db.DateTime)  # data/hora confirmada
    duration_hours = db.Column(db.Float, nullable=False, default=2.0) 

    cleaning_type = db.Column(db.String(20), nullable=False)
    supplies_option = db.Column(db.String(60), nullable=False)
    cost_eur = db.Column(db.Float, nullable=False, default=0.0)

    status = db.Column(db.String(20), nullable=False, default="Pendente")
    duration_hours = db.Column(db.Float, nullable=False, default=2.0)  # duração em horas


    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @validates("cleaning_type")
    def validate_clean(self, key, value):
        assert value in CLEAN_TYPES
        return value

    @validates("supplies_option")
    def validate_supplies(self, key, value):
        assert value in SUPPLIES
        return value

    @validates("status")
    def validate_status(self, key, value):
        assert value in STATUS
        return value

class Settings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    background_choice = db.Column(db.String(20), default="claro")
    background_image_url = db.Column(db.String(255), default="")
    company_logo_url = db.Column(db.String(255), default="")

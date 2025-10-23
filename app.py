# -*- coding: utf-8 -*-
import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, Response
from datetime import datetime, timedelta, time
import pytz
from sqlalchemy import func
from config import Config
from models import db, Customer, Booking, Settings, CLEAN_TYPES, SUPPLIES, STATUS, SHIFTS

# -------------------------
#  Autenticação (Basic Auth)
# -------------------------
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "troca_me")

def _check_auth(auth):
    return auth and auth.username == ADMIN_USER and auth.password == ADMIN_PASS

def _auth_required():
    return Response(
        "Acesso restrito",
        401,
        {"WWW-Authenticate": 'Basic realm="Admin"'}
    )

# Se quiseres proteger rotas específicas, usa @requires_auth em cima delas.
def requires_auth(f):
    @wraps(f)
    def _wrap(*args, **kwargs):
        auth = request.authorization
        if not _check_auth(auth):
            return _auth_required()
        return f(*args, **kwargs)
    return _wrap

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

with app.app_context():
    db.create_all()
    # seed settings if empty
    if not Settings.query.first():
        s = Settings(
            background_choice=Config.BACKGROUND_CHOICE,
            background_image_url=Config.BACKGROUND_IMAGE_URL,
            company_logo_url=Config.COMPANY_LOGO_URL,
        )
        db.session.add(s)
        db.session.commit()

# -------------------------
#  Proteger TODA a app
#  (excepto static e healthcheck)
# -------------------------
_EXEMPT_ENDPOINTS = {"static", "healthcheck"}

@app.before_request
def _protect_everything():
    if request.endpoint in _EXEMPT_ENDPOINTS:
        return
    auth = request.authorization
    if not _check_auth(auth):
        return _auth_required()

# Útil para o Render fazer checks sem credenciais
@app.get("/healthz")
def healthcheck():
    return "ok", 200

@app.template_filter("dt_local")
def dt_local(value):
    if not value:
        return "—"
    tz = pytz.timezone(Config.TIMEZONE)
    # se vier sem tz, assume o fuso da empresa
    if value.tzinfo is None:
        value = tz.localize(value)
    return value.astimezone(tz).strftime("%d/%m/%Y %H:%M")

@app.template_filter("dt_for_input")
def dt_for_input(value):
    if not value:
        return ""
    tz = pytz.timezone(Config.TIMEZONE)
    if value.tzinfo is None:
        value = tz.localize(value)
    return value.astimezone(tz).strftime("%Y-%m-%dT%H:%M")

@app.route("/")
def index():
    settings = Settings.query.first()
    total_customers = Customer.query.count()
    total_bookings = Booking.query.count()
    confirmed = Booking.query.filter_by(status="Confirmado").count()
    concluded = Booking.query.filter_by(status="Concluído").count()
    return render_template(
        "index.html",
        settings=settings,
        totals={
            "customers": total_customers,
            "bookings": total_bookings,
            "confirmed": confirmed,
            "concluded": concluded,
        },
    )

# -------- Clientes --------
@app.route("/clientes")
def customers_list():
    settings = Settings.query.first()
    q = request.args.get("q", "").strip()
    query = Customer.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Customer.name.ilike(like))
            | (Customer.phone.ilike(like))
            | (Customer.email.ilike(like))
            | (Customer.address.ilike(like))
            | (Customer.postal_code.ilike(like))
        )
    customers = query.order_by(Customer.created_at.desc()).all()
    return render_template("customers.html", settings=settings, customers=customers, q=q)

@app.route("/clientes/novo", methods=["GET", "POST"])
def customer_new():
    settings = Settings.query.first()
    if request.method == "POST":
        c = Customer(
            name=request.form["name"],
            phone=request.form["phone"],
            email=request.form.get("email") or None,
            address=request.form["address"],
            postal_code=request.form["postal_code"],
        )
        db.session.add(c)
        db.session.commit()
        flash("Cliente criado com sucesso!", "success")
        return redirect(url_for("customers_list"))
    return render_template("customer_form.html", settings=settings, customer=None)

@app.route("/clientes/<int:cid>/editar", methods=["GET", "POST"])
def customer_edit(cid):
    settings = Settings.query.first()
    c = Customer.query.get_or_404(cid)
    if request.method == "POST":
        c.name = request.form["name"]
        c.phone = request.form["phone"]
        c.email = request.form.get("email") or None
        c.address = request.form["address"]
        c.postal_code = request.form["postal_code"]
        db.session.commit()
        flash("Cliente atualizado!", "success")
        return redirect(url_for("customers_list"))
    return render_template("customer_form.html", settings=settings, customer=c)

# -------- Pedidos/Marcações --------
@app.route("/pedidos")
def bookings_list():
    settings = Settings.query.first()
    status = request.args.get("status")
    q = request.args.get("q", "")
    query = Booking.query
    if status:
        query = query.filter_by(status=status)
    if q:
        like = f"%{q}%"
        query = query.join(Customer).filter(
            (Customer.name.ilike(like)) | (Customer.phone.ilike(like))
        )
    bookings = query.order_by(Booking.created_at.desc()).all()
    return render_template(
        "bookings.html",
        settings=settings,
        bookings=bookings,
        STATUS=STATUS,
        q=q,
        status=status,
    )

@app.route("/pedidos/novo", methods=["GET", "POST"])
def booking_new():
    settings = Settings.query.first()
    customers = Customer.query.order_by(Customer.name.asc()).all()

    if request.method == "POST":
        # Data/hora vem sem timezone do <input type="datetime-local">
        scheduled_at = request.form.get("scheduled_at")
        if scheduled_at:
            tz = pytz.timezone(Config.TIMEZONE)
            naive = datetime.fromisoformat(scheduled_at)  # ex: "2025-10-22T14:30"
            scheduled_dt = tz.localize(naive)            # adiciona tz da empresa
        else:
            scheduled_dt = None

        b = Booking(
            customer_id=int(request.form["customer_id"]),
            preferred_weekday=request.form.get("preferred_weekday") or None,
            preferred_shift=request.form.get("preferred_shift") or None,
            cleaning_type=request.form["cleaning_type"],
            supplies_option=request.form["supplies_option"],
            cost_eur=float(request.form.get("cost_eur") or 0),
            status=request.form["status"],
            duration_hours=float(request.form.get("duration_hours") or 2),
            scheduled_at=scheduled_dt,
            notes=request.form.get("notes") or None,
        )
        db.session.add(b)
        db.session.commit()
        _maybe_increment_service_count(b)
        flash("Pedido criado!", "success")
        return redirect(url_for("bookings_list"))

    # GET: devolve SEMPRE o template
    return render_template(
        "booking_form.html",
        settings=settings,
        customers=customers,
        CLEAN_TYPES=CLEAN_TYPES,
        SUPPLIES=SUPPLIES,
        STATUS=STATUS,
        SHIFTS=SHIFTS,
    )

@app.route("/pedidos/<int:bid>/editar", methods=["GET", "POST"])
def booking_edit(bid):
    settings = Settings.query.first()
    b = Booking.query.get_or_404(bid)
    customers = Customer.query.order_by(Customer.name.asc()).all()
    if request.method == "POST":
        prev_status = b.status
        prev_customer_id = b.customer_id
        b.customer_id = int(request.form["customer_id"])
        b.preferred_weekday = request.form.get("preferred_weekday") or None
        b.preferred_shift = request.form.get("preferred_shift") or None
        b.cleaning_type = request.form["cleaning_type"]
        b.supplies_option = request.form["supplies_option"]
        b.cost_eur = float(request.form.get("cost_eur") or 0)
        b.duration_hours = float(request.form.get("duration_hours") or 2)  # <— AQUI
        b.status = request.form["status"]
        scheduled_at = request.form.get("scheduled_at")
        if scheduled_at:
            tz = pytz.timezone(Config.TIMEZONE)
            naive = datetime.fromisoformat(scheduled_at)
            b.scheduled_at = tz.localize(naive)
        else:
            b.scheduled_at = None

        b.notes = request.form.get("notes") or None
        db.session.commit()
        _maybe_increment_service_count(
            b, prev_status=prev_status, prev_customer_id=prev_customer_id
        )
        flash("Pedido atualizado!", "success")
        return redirect(url_for("bookings_list"))
    return render_template(
        "booking_form.html",
        settings=settings,
        customers=customers,
        booking=b,
        CLEAN_TYPES=CLEAN_TYPES,
        SUPPLIES=SUPPLIES,
        STATUS=STATUS,
        SHIFTS=SHIFTS,
    )

@app.route("/horario")
def schedule_view():
    settings = Settings.query.first()

    # Ler ?data=YYYY-MM-DD ou usar hoje
    date_str = request.args.get("data")
    today = datetime.today().date()
    base_date = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else today

    # Semana Segunda–Sábado (6 dias)
    week_start = base_date - timedelta(days=base_date.weekday())
    days = [week_start + timedelta(days=i) for i in range(6)]

    # Grelha de 30 min 08:00–18:00 (NAIVE, sem tz)
    def make_slots(day):
        start = datetime.combine(day, time(8, 0))
        end = datetime.combine(day, time(18, 0))
        slots = []
        cur = start
        while cur < end:
            slots.append(cur)
            cur += timedelta(minutes=30)
        return slots

    week = [make_slots(d) for d in days]

    # Recolher bookings confirmados por DIA (ignorando timezone) e
    # preparar pares start/end **naives** já prontos para o template
    bookings_by_day = []
    for d in days:
        day_str = d.strftime("%Y-%m-%d")
        day_bookings = (
            Booking.query
            .filter(Booking.status.in_(["Confirmado", "Pendente"]))
            .filter(Booking.scheduled_at != None)  # noqa: E711
            .filter(func.date(Booking.scheduled_at) == day_str)
            .all()
        )

        normalized = []
        for b in day_bookings:
            start = b.scheduled_at
            # Se tiver tz, traz para “naive” local (simples: remove tzinfo assumindo que já está na hora certa)
            if getattr(start, "tzinfo", None) is not None:
                start = start.replace(tzinfo=None)
            dur = getattr(b, "duration_hours", None) or 2.0
            end = start + timedelta(hours=dur)
            normalized.append({"start": start, "end": end, "booking": b})

        bookings_by_day.append(normalized)

    # Navegação
    prev_week = (days[0] - timedelta(days=7)).strftime("%Y-%m-%d")
    next_week = (days[0] + timedelta(days=7)).strftime("%Y-%m-%d")

    return render_template(
        "horario.html",
        settings=settings,
        days=days,
        week=week,
        bookings_by_day=bookings_by_day,
        prev_week=prev_week,
        next_week=next_week,
    )

@app.route("/definicoes", methods=["GET", "POST"])
def settings_view():
    s = Settings.query.first()
    if request.method == "POST":
        s.background_choice = request.form.get("background_choice", s.background_choice)
        s.background_image_url = request.form.get(
            "background_image_url", s.background_image_url
        )
        s.company_logo_url = request.form.get("company_logo_url", s.company_logo_url)
        db.session.commit()
        flash("Definições guardadas!", "success")
        return redirect(url_for("settings_view"))
    return render_template("settings.html", settings=s)

# --- Helpers ---
def _maybe_increment_service_count(
    booking: Booking, prev_status: str | None = None, prev_customer_id: int | None = None
):
    """Quando um pedido passa a Concluído, soma +1 ao cliente. Evita duplicar em reedições."""
    if booking.status == "Concluído":
        if prev_status != "Concluído":
            c = Customer.query.get(booking.customer_id)
            c.service_count = (c.service_count or 0) + 1
            db.session.commit()
    else:
        pass

if __name__ == "__main__":
    # Render usa $PORT; localmente podes correr "python app.py"
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)

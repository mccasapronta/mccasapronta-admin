# FILE: reminder_worker.py
return True


def send_sms(to_number: str, body: str):
if not (Config.TWILIO_ACCOUNT_SID and Config.TWILIO_AUTH_TOKEN and Config.TWILIO_FROM_NUMBER and to_number):
return False
client = TwilioClient(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN)
client.messages.create(from_=Config.TWILIO_FROM_NUMBER, to=to_number, body=body)
return True


def run_reminders():
tz = pytz.timezone(Config.TIMEZONE)
now = datetime.now(tz)
# janela entre 24h e 24h15 para tolerância; corra a cada 15 minutos
start = now + timedelta(hours=24)
end = now + timedelta(hours=24, minutes=15)
with app.app_context():
q = (
Booking.query.filter(Booking.status == "Confirmado")
.filter(Booking.scheduled_at != None) # noqa: E711
.filter(Booking.scheduled_at >= start)
.filter(Booking.scheduled_at < end)
.all()
)
for b in q:
c = Customer.query.get(b.customer_id)
when = b.scheduled_at.astimezone(tz).strftime("%d/%m/%Y %H:%M")
subj = f"Lembrete de Limpeza – {Config.COMPANY_NAME}"
text = (
f"Olá {c.name},\n\n"
f"Lembramos a limpeza agendada para {when}.\n"
f"Tipo: {b.cleaning_type}\nCusto: €{b.cost_eur:.2f}\n\n"
f"Se precisar reagendar, responda a este email/SMS.\n"
f"Obrigado, {Config.COMPANY_NAME}"
)
# enviar email (cliente e opcionalmente empresa)
if c.email:
send_email(c.email, subj, text)
# enviar SMS
if c.phone:
send_sms(c.phone, text)
# notificação interna para empresa (opcional):
company_email = Config.FROM_EMAIL
if company_email:
send_email(company_email, f"[Cliente: {c.name}] {subj}", text)


if __name__ == "__main__":
# Execução única. Sugestão de cron: */15 * * * * python reminder_worker.py
with app.app_context():
run_reminders()
# app.py
import os
from flask import Flask, render_template, request, redirect, url_for, jsonify, make_response
from models import db, Lead, Message
from ai_module import generate_personalized_message, segment_lead
from dotenv import load_dotenv
import pandas as pd
import smtplib
from email.message import EmailMessage
from io import StringIO
from datetime import datetime
from celery_worker import celery

load_dotenv()

# Config values
SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT") or 587)
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")
FROM_NAME = os.getenv("FROM_NAME") or "NoName"
FROM_EMAIL = os.getenv("FROM_EMAIL") or SMTP_USER
APP_MODE = os.getenv("APP_MODE", "production")  # 'mock' to disable external calls

DB_PATH = os.getenv("DATABASE_URL") or "sqlite:///leads.db"

def create_app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = DB_PATH
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    return app

app = create_app()

with app.app_context():
    db.create_all()

# ---------- Helper: send email ----------
def send_email(to_email, subject, html_body, plain_text=None):
    """
    Send an email via SMTP. If APP_MODE=mock or SMTP config missing, skip sending and return a mocked result.
    """
    if APP_MODE == "mock" or not (SMTP_HOST and SMTP_USER and SMTP_PASS):
        print("[MOCK EMAIL] To:", to_email, "Subject:", subject)
        return {"ok": True, "mock": True}

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f"{FROM_NAME} <{FROM_EMAIL}>"
    msg['To'] = to_email
    if plain_text:
        msg.set_content(plain_text)
        msg.add_alternative(html_body, subtype='html')
    else:
        msg.set_content(html_body, subtype='html')

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASS)
            smtp.send_message(msg)
        return {"ok": True, "mock": False}
    except Exception as e:
        print("SMTP send error:", e)
        return {"ok": False, "error": str(e)}

# ---------- Routes ----------
@app.route('/')
def index():
    leads = Lead.query.order_by(Lead.id.desc()).all()
    return render_template('index.html', leads=leads)

@app.route('/upload', methods=['POST'])
def upload():
    f = request.files.get('file')
    if not f:
        return redirect(url_for('index'))
    try:
        df = pd.read_csv(f, engine='python')
    except Exception as e:
        print("CSV Read Error:", e)
        return "Invalid CSV format. Make sure it has: name,email,phone,notes", 400

    for _, row in df.iterrows():
        lead = Lead(
            name=row.get('name'),
            email=row.get('email'),
            phone=row.get('phone'),
            notes=row.get('notes')
        )
        db.session.add(lead)
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/generate/<int:lead_id>', methods=['POST'])
def generate(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    segment = segment_lead(lead)
    message = generate_personalized_message(lead, segment)

    # Save message to history (as 'draft' unsent)
    msg = Message(lead_id=lead.id, content=message, channel='email')
    db.session.add(msg)

    lead.last_message = message
    lead.segment = segment
    db.session.commit()
    return jsonify({'message': message, 'segment': segment, 'message_id': msg.id})

@app.route('/send/<int:lead_id>', methods=['POST'])
def send(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    if not lead.email:
        return jsonify({'ok': False, 'error': 'No email for lead'}), 400

    # Use the last message if exists, else generate
    msg = Message.query.filter_by(lead_id=lead.id).order_by(Message.id.desc()).first()
    if not msg:
        seg = segment_lead(lead)
        content = generate_personalized_message(lead, seg)
        msg = Message(lead_id=lead.id, content=content, channel='email')
        db.session.add(msg)
        db.session.commit()

    subject = "Quick chat? — quick 15-min call"
    # Build tracked booking link that records clicks
    tracked_link = url_for('track_click', lead_id=lead.id, message_id=msg.id, _external=True)
    html_body = f"<p>{msg.content}</p><p><a href='{tracked_link}'>Book a 15-min call</a></p>"
    # Add tracking pixel to count opens
    pixel_url = url_for('track_open', lead_id=lead.id, message_id=msg.id, _external=True)
    html_body += f"<img src='{pixel_url}' alt='' style='display:none' />"

    result = send_email(lead.email, subject, html_body, plain_text=msg.content)

    if not result.get("ok"):
        return jsonify({'ok': False, 'error': result.get('error')}), 500

    # mark message as sent + update lead
    msg.sent_at = datetime.utcnow()
    lead.status = 'contacted'
    lead.last_contacted_at = datetime.utcnow()
    lead.booking_link = f'https://calendly.mock/book/{lead.id}'
    db.session.commit()

    return jsonify({'ok': True, 'booking_link': lead.booking_link})

@app.route('/track/open/<int:lead_id>/<int:message_id>.png')
def track_open(lead_id, message_id):
    """
    1x1 transparent PNG response to track opens.
    Increments message.opened and lead.total_opens.
    """
    lead = Lead.query.get(lead_id)
    msg = Message.query.get(message_id)
    if lead:
        lead.total_opens = (lead.total_opens or 0) + 1
    if msg:
        msg.opened = (msg.opened or 0) + 1
    db.session.commit()

    # return a 1x1 transparent PNG
    pixel = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01' \
            b'\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4' \
            b'\x89\x00\x00\x00\nIDATx\xdacd\xf8\x0f\x00\x01\x01' \
            b'\x01\x00\x18\xdd\x03\x1d\x00\x00\x00\x00IEND\xaeB`\x82'
    response = make_response(pixel)
    response.headers.set('Content-Type', 'image/png')
    response.headers.set('Cache-Control', 'no-cache, no-store, must-revalidate')
    return response

@app.route('/track/click/<int:lead_id>/<int:message_id>')
def track_click(lead_id, message_id):
    """
    Track click and redirect to the booking page (or Calendly link).
    """
    lead = Lead.query.get(lead_id)
    msg = Message.query.get(message_id)
    if lead:
        lead.total_clicks = (lead.total_clicks or 0) + 1
    if msg:
        msg.clicked = (msg.clicked or 0) + 1
    db.session.commit()

    # For prototype we redirect to internal booking page that pre-fills lead info
    booking_url = url_for('booking_page', lead_id=lead_id, _external=True)
    return redirect(booking_url)

from flask import redirect

@app.route('/booking/<int:lead_id>')
def booking_page(lead_id):
    """
    Simple booking page that pre-fills Calendly-like link (mock).
    In prod, you would call Calendly with prefilled invitee params or create event via API.
    """
    lead = Lead.query.get_or_404(lead_id)
    # example of a pre-filled Calendly-like link (mock)
    prefill = {
        'name': lead.name or '',
        'email': lead.email or '',
        'phone': lead.phone or ''
    }
    # Pre-filled Calendly (mock) url with query params
    calendly_url = f"https://calendly.mock/schedule?name={prefill['name']}&email={prefill['email']}&phone={prefill['phone']}"
    return render_template('booking.html', lead=lead, calendly_url=calendly_url)

@app.route('/enqueue_followups', methods=['POST'])
def enqueue_followups():
    """
    Enqueue follow-up tasks for all leads with status='contacted' but not 'interested'
    Returns number enqueued.
    """
    leads = Lead.query.filter(Lead.status == 'contacted').all()
    enqueued = 0
    for lead in leads:
        # import here to avoid circular import
        from tasks import send_followup_task
        send_followup_task.delay(lead.id, 'email')
        enqueued += 1
    return jsonify({'enqueued': enqueued, 'target': len(leads)})

@app.route('/dashboard')
def dashboard():
    """
    Simple JSON stats and a page that consumes them. We'll embed Chart.js to visualize.
    """
    total = Lead.query.count()
    contacted = Lead.query.filter(Lead.status == 'contacted').count()
    interested = Lead.query.filter(Lead.status == 'interested').count()
    converted = Lead.query.filter(Lead.status == 'converted').count()
    total_opens = db.session.query(db.func.sum(Lead.total_opens)).scalar() or 0
    total_clicks = db.session.query(db.func.sum(Lead.total_clicks)).scalar() or 0

    stats = {
        'total': total,
        'contacted': contacted,
        'interested': interested,
        'converted': converted,
        'opens': int(total_opens),
        'clicks': int(total_clicks)
    }
    return render_template('dashboard.html', stats=stats)

@app.route('/lead_history/<int:lead_id>')
def lead_history(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    messages = Message.query.filter_by(lead_id=lead.id).order_by(Message.created_at.desc()).all()
    out = []
    for m in messages:
        out.append({
            'id': m.id,
            'content': m.content,
            'channel': m.channel,
            'sent_at': m.sent_at.isoformat() if m.sent_at else None,
            'opened': m.opened,
            'clicked': m.clicked,
            'created_at': m.created_at.isoformat()
        })
    return jsonify({'ok': True, 'history': out})


@app.route('/export')
def export():
    leads = Lead.query.order_by(Lead.id).all()
    si = StringIO()
    si.write("id,name,email,phone,segment,status,booking_link,created_at,total_opens,total_clicks\n")
    for L in leads:
        si.write(f'{L.id},"{(L.name or "").replace("\"","\'")}",{(L.email or "")},{(L.phone or "")},{(L.segment or "")},{(L.status or "")},{(L.booking_link or "")},{L.created_at.isoformat()},{L.total_opens},{L.total_clicks}\n')
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=leads_export.csv"
    output.headers["Content-type"] = "text/csv"
    return output

if __name__ == '__main__':
    app.run(debug=True)

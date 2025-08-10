# models.py
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Lead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200))
    email = db.Column(db.String(200))
    phone = db.Column(db.String(50))
    notes = db.Column(db.String(1000))
    segment = db.Column(db.String(100))
    last_message = db.Column(db.Text)
    booking_link = db.Column(db.String(500))
    status = db.Column(db.String(50), default='cold')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # tracking fields
    last_contacted_at = db.Column(db.DateTime, nullable=True)
    last_followup_at = db.Column(db.DateTime, nullable=True)
    total_opens = db.Column(db.Integer, default=0)   # counts of open (pixel)
    total_clicks = db.Column(db.Integer, default=0)  # counts of clicks

    # relationship to messages
    messages = db.relationship('Message', backref='lead', lazy=True, cascade="all, delete-orphan")


class Message(db.Model):
    """
    Stores message history for each lead. Each generated or sent message is saved here.
    """
    id = db.Column(db.Integer, primary_key=True)
    lead_id = db.Column(db.Integer, db.ForeignKey('lead.id'), nullable=False)
    content = db.Column(db.Text)            # the message body (text or html)
    channel = db.Column(db.String(50))     # 'email' / 'whatsapp' / 'sms'
    sent_at = db.Column(db.DateTime, nullable=True)
    opened = db.Column(db.Integer, default=0)   # open count (via pixel)
    clicked = db.Column(db.Integer, default=0)  # click count (via tracked link)
    extra_metadata = db.Column(db.String(1000)) # renamed from 'metadata'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

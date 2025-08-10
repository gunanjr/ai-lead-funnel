# tasks.py
from celery_worker import celery
from dotenv import load_dotenv
load_dotenv()

# Import app context helpers from app.py
from app import create_app, db, send_email, segment_lead, generate_personalized_message
from models import Lead, Message
from datetime import datetime
import time

flask_app = create_app()  # create Flask app factory (we'll modify app.py to add it)
app_context = flask_app.app_context()

@celery.task(bind=True, max_retries=3, default_retry_delay=60)
def send_followup_task(self, lead_id, channel='email'):
    """
    Celery task to send a single follow-up message to a lead.
    Retries on exception.
    """
    try:
        with app_context:
            lead = Lead.query.get(lead_id)
            if not lead:
                return {"ok": False, "reason": "lead not found"}

            seg = segment_lead(lead)
            msg_text = generate_personalized_message(lead, seg)

            # Save message history (not necessarily 'sent' until send_email returns ok)
            message = Message(
                lead_id=lead.id,
                content=msg_text,
                channel=channel,
                created_at=datetime.utcnow()
            )
            db.session.add(message)
            db.session.commit()

            # Use the app's send_email helper (it will mock if APP_MODE=mock)
            subject = "Following up — quick 15-min chat"
            html_body = f"<p>{msg_text}</p><p><a href='https://yourapp.mock/track/click/{lead.id}/{message.id}'>Book a 15-min call</a></p>"
            result = send_email(lead.email, subject, html_body, plain_text=msg_text)

            if result.get("ok"):
                message.sent_at = datetime.utcnow()
                lead.last_followup_at = datetime.utcnow()
                db.session.commit()
                return {"ok": True}
            else:
                # mark as unsent (could retry)
                return {"ok": False, "error": result.get("error")}
    except Exception as exc:
        try:
            # retry with exponential backoff
            raise self.retry(exc=exc)
        except Exception as e:
            return {"ok": False, "error": str(e)}

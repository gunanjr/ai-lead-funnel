# ai_module.py
"""
AI module for lead segmentation & personalized message generation.
Compatible with openai>=1.0.0 — uses new OpenAI client API.
Falls back to mocked templates if APP_MODE=mock or API call fails.
"""

import os
import random
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

OPENAI_KEY = os.getenv("OPENAI_API_KEY")
APP_MODE = os.getenv("APP_MODE", "production")  # set to 'mock' to skip external calls

client = None
if OPENAI_KEY and APP_MODE != "mock":
    try:
        client = OpenAI(api_key=OPENAI_KEY)
    except Exception as e:
        print("OpenAI client init error:", e)
        client = None


def segment_lead(lead):
    text = ' '.join([str(lead.name or ''), str(lead.email or ''), str(lead.notes or '')]).lower()
    if 'data' in text or 'ml' in text or 'engineer' in text or 'spark' in text:
        return 'data-engineering'
    if 'frontend' in text or 'react' in text or 'js' in text:
        return 'frontend'
    if 'product' in text or 'pm' in text:
        return 'product'
    if 'career' in text or 'interview' in text or 'resume' in text:
        return 'career'
    return random.choice(['ml', 'career', 'product', 'frontend'])


def generate_personalized_message(lead, segment):
    """
    Generate a personalized outreach message.
    Uses gpt-4o-mini via new OpenAI client API if available.
    """
    name = lead.name or ''
    email = lead.email or ''
    notes = (lead.notes or '')[:400]
    segment = segment or 'career'

    if client and APP_MODE != "mock":
        try:
            system_prompt = (
                "You are a friendly outreach assistant. "
                "Craft a short, personal message (1-3 sentences) to re-engage the lead "
                "and encourage booking a 15-minute career/consultation/bootcamp call. "
                "Mention a relevant offering based on the segment. "
                "Keep it under 60 words and include a clear call-to-action."
            )
            user_prompt = (
                f"Lead info:\n"
                f"Name: {name}\n"
                f"Email: {email}\n"
                f"Notes: {notes}\n"
                f"Segment: {segment}\n"
            )
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=80,
                temperature=0.7
            )
            text = resp.choices[0].message.content.strip()
            if text:
                return text
        except Exception as e:
            print("OpenAI call error:", e)

    # Fallback templates if API fails or is in mock mode
    templates = {
        'data-engineering': "Hi {name}, I saw you were interested in data engineering. We're running a practical masterclass on pipelines & Spark — would you like me to reserve a seat or book a quick 15-min call?",
        'frontend': "Hi {name}, we have a project-based React course starting soon that might match your goals. Want early access or shall I book a 15-min call to discuss?",
        'product': "Hi {name}, our product track helps engineers transition to PM roles with mentoring and live projects. Can I schedule a short 15-min chat to see if it fits?",
        'career': "Hi {name}, we help candidates prepare for SWE roles with mentoring & mock interviews. Can I book a quick 15-min call to discuss next steps?",
        'ml': "Hi {name}, we're running a hands-on ML bootcamp with real datasets and projects. Interested in a seat or a short 15-min call to learn more?"
    }
    tpl = templates.get(segment, templates['career'])
    return tpl.format(name=name or 'there')

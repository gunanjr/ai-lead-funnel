# AI Lead Re-Engagement Funnel — Prototype

# Overview
This is a minimal, runnable prototype for an AI-led lead re-engagement funnel. It demonstrates:
- Uploading a CSV of cold leads
- AI-based segmentation & personalized message generation (via ai_module.py)
- Triggering an outreach preview (email/WhatsApp can be hooked in)
- Simple chatbot-like conversation simulation for engaged leads
- Calendar booking link generation (mocked) and status tracking

# Goals for this prototype
1. Make the system run locally with mocked AI responses (no external API keys required)
2. Provide clear code and extension points for integrating OpenAI, Twilio, SMTP, Calendly
3. Give you an admin UI to review leads, inspect generated messages, and simulate conversions

# How to run (local, mocked mode)
1. Create virtualenv and install:
   python -m venv venv
   source venv/bin/activate   # mac/linux
   venv\Scripts\activate    # windows
   pip install -r requirements.txt

2. Run the app:
   export FLASK_APP=app.py
   export FLASK_ENV=development
   flask run

3. Open http://127.0.0.1:5000 in your browser.

# How to switch to real APIs (high level)
- Set OPENAI_API_KEY in env and update ai_module.py to call OpenAI's API.
- Configure SMTP/Twilio credentials in .env and wire sending functions in app.py.
- Add real Calendly/Calendar API calls where indicated.
# Integration notes (Email / WhatsApp / Calendly)

1) Email (SMTP)
- Use Python's smtplib or a transactional provider (SendGrid, Mailgun). Store credentials in .env.
- Implement send_email(to, subject, html_body) and call from /send route.

2) WhatsApp (Twilio)
- Use Twilio's WhatsApp API to send templated messages. You'll need phone numbers verified in Twilio sandbox for testing.
- In production, use templates and track delivery status via webhooks.

3) Calendly or Calendar booking
- For a lightweight approach, use Calendly share links with pre-filled invitee info.
- For deeper integration (create events), use Google Calendar API or Calendly's API to programmatically create events after lead clicks availabilities.

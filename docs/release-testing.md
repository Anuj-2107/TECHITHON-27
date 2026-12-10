# Release checks — TESTING professional upgrade

Source: uploaded TESTING.zip, unchanged. The database migration was checked twice against a temporary copy of the uploaded SQLite database. Existing account, password hash, role, registrations, scores and assignments were unchanged. Foreign-key and integrity checks passed. The distributed archive excludes private database content and `.env` files.

Passed: new email OTP signup, resend cooldown, expiry, one-use codes, rejected wrong codes, simulated SMTP failure, candidate-only signup, administrator promotion, multiple council members per event, event-specific role enforcement, volunteer registration for an unrelated event, registration status changes, attendance checks, announcements, revocation and logout. The official-source assistant test checked approved public event evidence and absence of private participant records. Original catalogue HTTP tests, SEO routes, login/logout tests, source retrieval fixtures, old schema migration, JavaScript templates, chess checkmate and 240 maze / typing-level tests passed.

Not verified: live SMTP or Gemini delivery, actual university site access, Flask runtime, browser rendering and live gameplay. Browser local navigation failed with ERR_BLOCKED_BY_ADMINISTRATOR. Use the README local startup and browser checks before deployment.

# Acceptance checklist — use test accounts first

- [ ] Real PostgreSQL test suite and migration report passed, with source backup retained.
- [ ] Flask production WSGI and Render-origin tests passed; Linux Gunicorn starts with assigned PORT.
- [ ] Render HTTPS home, event pages, static assets and /api/health work; mobile/desktop browser console clean.
- [ ] Admin login/logout and wrong-password rejection; existing administrator preserved or new one provisioned securely.
- [ ] Candidate signup with phone and matching passwords; login works with email disabled; duplicate emails rejected.
- [ ] Create a published event, upload a poster, register candidate, check deadlines/capacity/counts.
- [ ] Email provider authorization passes from Render. Send authorized test email and confirm actual inbox receipt.
- [ ] Invite volunteer for specific event; no privileged access while pending. Email contains OTP and canonical HTTPS address.
- [ ] Manually open website on phone, enter correct OTP and confirm; log in; assigned participants visible, unrelated participants denied.
- [ ] Test wrong email, wrong/expired code, five attempts, resend, old code/link replay and cancellation. Test separate invitation via link.
- [ ] Accepted coordinator appears publicly; participant contact details remain private. Attendance and announcements work. Revoke and retest existing session.
- [ ] Test chatbot live model and fallback, greetings, follow-up, public data only. Test games and digital passport.
- [ ] Restart/redeploy; accounts, assignments, registrations and posters persist. Verify backups and rollback plan.
- [ ] No critical unresolved failures. Record actual evidence for each test before opening public registration.

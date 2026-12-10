# Invitation workflow and admin guide

## Administrator
Open Admin dashboard → Volunteers. The directory has two views: Invitations (pending acceptance, accepted, failed, expired, cancelled) and Active access (approved volunteers and individual event grants). Use the Invite volunteer button to open a compact form, check event boxes and send. Existing candidates remain candidates until they accept. Existing volunteers keep previously accepted access; additional events require a new invitation. Registered accounts are in a collapsed section for enable/disable controls. The old direct promotion and bulk event assignment interfaces and their grant endpoints are disabled.

## Recipient
The exact approved mailbox receives a branded HTML email plus a plain-text version. Open the secure link, review the assigned events, enter the existing account password if already verified or choose a new password otherwise, check the acceptance box and submit. If the link cannot be opened, use the email's one-time code at **Accept using the email code** instead; the code expires after 10 minutes and is single-use. Sign in afterward. Invitations expire in 24 hours; resend invalidates the previous link and code. Cancelling invalidates both immediately. The link is a bearer secret and the code is private: do not forward or share either. Mail delivery is acknowledged by the email provider, not guaranteed inbox placement. Check spam if needed.

## Security and migration
Invitations are separate from accounts and event assignments. Pending or failed invitations create no volunteer role or grants. Only an accepted invitation bound to the exact user and event can back an active grant. Legacy direct-promotion grants are revoked during first migration and must be re-invited; account records, registration records and scores are retained. The supplied database contains only an administrator and no existing volunteer assignments. Revoking access also cancels outstanding invitations that could restore the revoked event. The final revocation demotes the volunteer to candidate and invalidates their old session. Disabling an account blocks access and cancels outstanding invitations. Invitation tokens are stored as digests, while one-time codes use salted digests; neither secret is returned to the admin UI. A failed email submission is recorded and does not activate access. No manual invite acceptance bypass is provided, including in local test mode. Demo launcher supplies only local admin/candidate fixtures.

## Common problems
- **Email not configured:** create `.env`, add SMTP credentials, restart, retry. Do not share an app password.
- **Delivery failed:** verify the host, port, credentials and provider settings, then use Resend in the invitation directory. A delivery failure grants no access.
- **Link works only on the administrator computer:** on Render, the application uses `RENDER_EXTERNAL_URL` automatically. Set `TECH_PUBLIC_URL` only to override that canonical HTTPS origin, then resend. Local development may use an optional Cloudflare Tunnel; `preview.py` is local-only.
- **Existing candidate forgot password:** use the normal reset-password process, then return to the invitation and accept it before expiry.
- **Changes not visible:** stop the old server, start from the new extracted project, and hard-refresh the browser.

The included test suite verifies backend behavior with simulated SMTP, not actual delivery or a full security audit. Test real email, browser UI, and deployment before inviting students. The project database contains private administrator data; keep the archive private.

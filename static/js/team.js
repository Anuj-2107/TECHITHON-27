/* Staff-only communication. All permissions are checked by the Python API. */
'use strict';
async function teamCommunication(host) {
    if (!host || !['admin', 'council'].includes(me.user?.role)) return;
    let panel = $('[data-team-panel]', host);
    if (!panel) {
        panel = document.createElement('section');
        panel.className = 'card staff-admin';
        panel.dataset.teamPanel = 'true';
        host.append(panel);
    }
    panel.innerHTML = '<h3>Event communication centre</h3><p>Loading event updates…</p>';
    try {
        const d = await api('team/messages');
        if (!panel.isConnected) return;
        const eventName = id => data.events.find(e => e.id === id)?.name || id;
        const item = a => `<article class="update-item"><span class="tag">${esc(eventName(a.event_id))}</span><h4>${esc(a.title)}</h4><p style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(a.message)}</p><small>${esc(a.sender || 'Event announcement')} · ${esc(a.created)} UTC${a.audience ? ' · '+esc(a.audience === 'team' ? 'Event team' : 'Organiser only') : ''}</small></article>`;
        panel.innerHTML = `<div class="eyebrow">STAFF / COMMUNICATIONS</div><h3>Event communication centre</h3>
            <p>Read event-wide announcements. Participant lists remain restricted to your assigned events.</p>
            <button type="button" data-team-refresh>Refresh updates</button>
            ${d.events.length ? `<form data-team-form><div class="form-grid"><label>Event<select name="event_id">${eventOptions(d.events)}</select></label>
            <label>Send to<select name="audience"><option value="organiser">Organiser / administrator</option><option value="team">Assigned event team and administrator</option></select></label></div>
            <label>Subject<input name="title" required maxlength="120"></label><label>Message<textarea name="message" required maxlength="2000"></textarea></label>
            <button type="submit" class="gold">Send message</button><p class="error" aria-live="polite"></p></form>` : '<p class="muted">No event assignments yet. You can read general announcements.</p>'}
            <h3>Event team messages</h3>${d.messages.map(item).join('') || '<p class="muted">No staff messages yet.</p>'}
            <h3>All event announcements</h3>${d.announcements.map(item).join('') || '<p class="muted">No announcements yet.</p>'}`;
        $('[data-team-refresh]', panel).onclick = () => teamCommunication(host);
        const form = $('[data-team-form]', panel);
        if (form) form.onsubmit = async e => {
            e.preventDefault();
            if (!confirm('Send this message to the selected audience?')) return;
            const btn = e.submitter; btn.disabled = true;
            try {
                const r = await api('team/send', Object.fromEntries(new FormData(form)));
                toast(r.message); await teamCommunication(host);
            } catch (err) { $('.error',form).textContent = err.message; }
            finally { btn.disabled = false; }
        };
    } catch (e) {
        panel.textContent = e.message;
        const retry = document.createElement('button'); retry.textContent = 'Retry'; retry.onclick = () => teamCommunication(host); panel.append(retry);
    }
}

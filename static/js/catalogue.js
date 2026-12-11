/* Event catalogue UI. All dates and availability originate in the backend.
 * Keep these helpers separate from the game, account and animation modules. */
const STATUS_LABELS = {
    open: 'Registration open', closed: 'Registration closed', upcoming: 'Opening soon',
    unverified: 'Awaiting official verification', unknown: 'Deadline not published',
    unavailable: 'Registration unavailable', archived: 'Archived'
};
const eventDate = (e) => {
    const format = value => value ? new Date(value + 'T00:00:00+05:30').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' }) : 'Date not announced';
    return format(e.date) + (e.end_date && e.end_date !== e.date ? ' – ' + format(e.end_date) : '');
};
const eventTime = e => e.time ? `${e.time} IST` : 'Time not announced';
const deadlineText = value => value ? new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata' }) + ' IST' : 'Not announced';
const statusMarkup = e => `<span class="event-status status-${esc(e.registration_status || 'unknown')}" data-event-status="${esc(e.id)}">${esc(STATUS_LABELS[e.registration_status] || 'Registration unavailable')}</span>${e.source_check?.pending_review ? '<small class="source-review-note">Source change needs review</small>' : ''}`;
function externalEventLink(url, text, cls = 'outline') {
    if (!url || !/^https:\/\//i.test(url))
        return '';
    return `<a class="btn ${cls}" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>`;
}
// Volunteer membership is separate from personal participation. The server repeats this check.
function managesEvent(id) { return me.user?.role === 'council' && (me.assigned_events || []).includes(id); }
function eventActions(e) {
    if (managesEvent(e.id)) return link('#staff', 'Assigned event · Manage');
    if (isRegistered(e.id))
        return link('#passport', 'Already registered · View pass', 'gold');
    if (e.registration_status === 'open') {
        if (e.registration_mode === 'external')
            return externalEventLink(e.registration_url, 'Organiser registration', 'gold');
        if (e.registration_mode === 'internal')
            return link('#register/' + encodeURIComponent(e.id), 'Register now ↗', 'gold');
    }
    if (e.registration_status === 'closed' && e.registration_mode === 'external')
        return `<span class="muted">${esc(STATUS_LABELS[e.registration_status] || 'Registration unavailable')}</span><br>${externalEventLink(e.registration_url, 'View official event details')}`;
    return `<span class="muted">${esc(STATUS_LABELS[e.registration_status] || 'Registration unavailable')}</span>${e.source_check?.pending_review ? '<small class="source-review-note">Source change needs review</small>' : ''}`;
}
function eventSource(e) {
    return `<div class="event-provenance"><strong>${esc(e.source_label || 'Source not supplied')}</strong><small>Last reviewed: ${esc(e.source_reviewed_at || 'Not reviewed')}</small>${e.source_url ? externalEventLink(e.source_url, 'View original source') : ''}${e.source_check?.status ? `<small>Source monitor: ${esc(e.source_check.status)} · ${esc(e.source_check.checked_at || '')}</small>` : ''}</div>`;
}
function catalogueCard(e) {
    const artwork = e.art || 'ai-expo';
    const poster = /^(https:\/\/|\/media\/poster\/)/i.test(e.poster_url || '') ? e.poster_url : '/static/images/events/' + encodeURIComponent(artwork) + '.svg';
    return `<article class="card event-card" data-cat="${esc(e.category)}" data-name="${esc((e.name + ' ' + e.description).toLowerCase())}" data-verification="${esc(e.verification)}"><div class="event-art"><img src="${esc(poster)}" alt="${esc(e.poster_url ? e.name + ' event poster' : '')}" loading="lazy" width="640" height="300" onerror="this.onerror=null;this.src='/static/images/events/ai-expo.svg'"><span aria-hidden="true">${esc(e.icon || '✦')}</span></div><div class="event-labels"><span class="tag">${esc(e.category)}</span>${statusMarkup(e)}</div><h3>${esc(e.name)}</h3><p>${esc(e.description)}</p><p class="muted">${esc(eventDate(e))} · ${esc(eventTime(e))}<br>${esc(e.venue)}</p>${e.volunteer_contacts?.length ? contactMarkup(e) : ""}<div class="card-foot"><a href="#event/${esc(e.id)}">Details ↗</a><a href="/events/${esc(e.id)}">Share page ↗</a></div><div class="event-action" data-event-action="${esc(e.id)}">${eventActions(e)}</div></article>`;
}
function catalogueDetail(id) {
    const e = data.events.find(x => x.id === id);
    if (!e)
        return page('Event not found', 'It may have been archived.', link('#events', 'All events'));
    const facts = [
        ['Date', eventDate(e)],
        ['Time', e.time ? eventTime(e) : 'To be announced'],
        ['Venue', e.venue],
        ['Organiser', e.organiser],
        ['Format', e.duration],
        ['Team size', e.team_size],
        ['Eligibility', e.eligibility],
        ['Registration', STATUS_LABELS[e.registration_status] || 'Registration unavailable'],
        ['Registration deadline', e.registration_end ? deadlineText(e.registration_end) : ''],
        ['Entry fee', e.fee],
        ['Prize', e.prize]
    ].filter(([, value]) => value && value !== 'Not published');
    const sections = [
        ['Event overview', e.details || e.description],
        ['Objective', e.objective],
        ['Eligibility', e.eligibility && e.eligibility !== 'Not published' ? e.eligibility : ''],
        ['Rules & guidelines', e.rules?.length ? listMarkup(e.rules) : ''],
        ['Event schedule', e.rounds?.length ? listMarkup(e.rounds) : ''],
        ['Judging criteria', e.judging?.length ? listMarkup(e.judging) : '']
    ].filter(([, content]) => content);
    const content = sections.map(([title, body]) => `<section class="event-detail-section"><h3>${esc(title)}</h3>${title === 'Rules & guidelines' || title === 'Event schedule' || title === 'Judging criteria' ? body : `<p>${esc(body)}</p>`}</section>`).join('');
    return page(esc(e.name), esc(e.description), `${notice}<div class="detail"><article class="card"><div class="event-labels"><span class="tag">${esc(e.category)}</span>${statusMarkup(e)}</div>${e.poster_url && /^(https:\/\/|\/media\/poster\/)/i.test(e.poster_url) ? `<figure class="public-event-poster"><img src="${esc(e.poster_url)}" alt="${esc(e.name)} event poster" loading="lazy" onerror="this.hidden=true"></figure>` : ''}${content}<section class="event-detail-section"><h3>Source and verification</h3>${eventSource(e)}${e.listing_status ? `<p class="notice">${esc(e.listing_status)}</p>` : ''}</section></article><aside class="card"><h3>Event information</h3><dl class="event-facts">${facts.map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join('')}</dl>${e.deadline_note ? `<p class="muted">${esc(e.deadline_note)}</p>` : ''}${contactMarkup(e)}<div data-event-action="${esc(e.id)}">${eventActions(e)}</div></aside></div><div class="actions">${link('#events', '← All events')}${link('#campus/' + encodeURIComponent(e.id), 'Locate venue →')}</div>`);
}
function catalogueSchedule() {
    const groups = new Map();
    for (const e of data.events) {
        const key = e.date || '';
        if (!groups.has(key))
            groups.set(key, []);
        groups.get(key).push(e);
    }
    const cards = [...groups.values()].map(group => `<div class="schedule-group"><h3>${esc(eventDate(group[0]).split(' – ')[0])}</h3><div class="schedule-list">${group.map(e => `<article class="card schedule-card" data-schedule-cat="${esc(e.category)}"><div class="schedule-time"><strong>${esc(e.time || 'TBA')}</strong><small>${e.time ? 'IST' : 'Time pending'}</small></div><div class="schedule-main"><div class="event-labels"><span class="tag">${esc(e.category)}</span>${statusMarkup(e)}</div><h3>${esc(e.name)}</h3><p>${esc(e.description)}</p><div class="schedule-meta"><span>Date · ${esc(eventDate(e))}</span><span>Venue · ${esc(e.venue)}</span><span>Organiser · ${esc(e.organiser || 'Not published')}</span></div></div><div class="schedule-actions">${link('#event/' + e.id, 'Event details')}<div data-event-action="${esc(e.id)}">${eventActions(e)}</div></div></article>`).join('')}</div></div>`).join('');
    return `<div class="schedule-head card"><div><div class="eyebrow">ATHARVA / UPCOMING EVENTS</div><h2>Event calendar</h2><p>All times are Indian Standard Time. Unverified listings remain unpublished until an administrator reviews the original announcement.</p></div></div><div class="schedule-tools"><label>Category<select id="scheduleFilter"><option>All</option>${[...new Set(data.events.map(e => e.category))].map(c => `<option>${esc(c)}</option>`).join('')}</select></label></div>${cards || '<p>No upcoming events have been published.</p>'}`;
}
function catalogueRegistration(id) {
    const e = data.events.find(x => x.id === id);
    const eligible = data.events.filter(x => x.registration_status === 'open' && x.registration_mode === 'internal' && !isRegistered(x.id) && !managesEvent(x.id));
    if (e && managesEvent(e.id)) return page('Assigned event', 'Volunteers cannot enter competitions they manage.', link('#staff', 'Manage event') + link('#events', 'Explore other events'));
    if (e && (e.registration_mode !== 'internal' || e.registration_status !== 'open'))
        return page('Registration information', esc(e.name), `<article class="card form-card">${statusMarkup(e)}<h3>${esc(e.name)}</h3><p>${esc(eventDate(e))} · ${esc(eventTime(e))}</p><div data-event-action="${esc(e.id)}">${eventActions(e)}</div>${eventSource(e)}${link('#events', 'All events')}</article>`);
    if (!eligible.length)
        return page('Event registrations', 'Use the organiser’s official registration form for externally managed events.', `<div class="grid">${data.events.map(catalogueCard).join('')}</div>${link('#passport', 'My registrations')}`);
    return null; // Continue to the existing multi-step local registration form.
}
// Refresh only the event UI, not account forms or game state. The server enforces the deadline independently.
let catalogueRefreshBusy = false;
async function refreshCatalogue() {
    const view = location.hash.split('/')[0] || '#home';
    if (catalogueRefreshBusy || !['#home', '#events', '#event', '#schedule', '#register', '#campus'].includes(view) || document.hidden)
        return;
    catalogueRefreshBusy = true;
    try {
        const latest = await api('data');
        if ((location.hash.split('/')[0] || '#home') !== view)
            return;
        const signature = d => JSON.stringify(d.events.map(({ registration_status, ...e }) => e));
        const changed = signature(latest) !== signature(data);
        data = latest;
        if (changed && ['#home', '#event', '#schedule', '#campus'].includes(view)) {
            await route();
            return;
        }
        // Keep search/filter inputs and registration form contents intact.
        if (changed && view === '#events') {
            const query = $('#eventSearch')?.value || '';
            const category = $('#eventFilters .active')?.dataset.filter || 'All';
            await route();
            if ($('#eventSearch')) {
                $('#eventSearch').value = query;
                const button = $$('[data-filter]').find(b => b.dataset.filter === category);
                if (button)
                    button.click();
                else
                    $('#eventSearch').oninput();
            }
            return;
        }
        for (const node of $$('[data-event-status]')) {
            const e = latest.events.find(x => x.id === node.dataset.eventStatus);
            if (e) {
                node.textContent = STATUS_LABELS[e.registration_status] || 'Registration unavailable';
                node.className = 'event-status status-' + e.registration_status;
            }
        }
        for (const node of $$('[data-event-action]')) {
            const e = latest.events.find(x => x.id === node.dataset.eventAction);
            if (e)
                node.innerHTML = eventActions(e);
            else
                node.textContent = 'Event no longer published';
        }
        const form = $('#registrationForm');
        if (form) {
            const e = latest.events.find(x => x.id === $('#regEvent')?.value);
            if (!e || e.registration_status !== 'open' || e.registration_mode !== 'internal') {
                for (const b of $$('button', form))
                    b.disabled = true;
                $('.error', form).textContent = 'Registration is no longer open. Return to Events.';
            }
        }
    }
    catch (err) {
        console.warn('Catalogue refresh unavailable:', err.message);
    }
    finally {
        catalogueRefreshBusy = false;
    }
}
window.addEventListener('DOMContentLoaded', () => setInterval(refreshCatalogue, 30000));
// Admin review controls are separate from the existing event details editor.
function mountCatalogueEditor(host) {
    if (!host || me.user?.role !== 'admin')
        return;
    const panel = document.createElement('section');
    panel.className = 'card';
    panel.innerHTML = '<div class="eyebrow">ADMIN / SOURCE VERIFICATION</div><h3>Event dates & registration</h3><p>Review the original announcement before publishing. Use ISO timestamps with an offset, e.g. 2026-12-09T23:59:59+05:30.</p><label class="checkline"><input type="checkbox" data-show-archived> Include drafts and archived events</label><label>Event<select data-catalogue-select></select></label><form data-catalogue-form></form><div data-source-checks></div>';
    host.append(panel);
    const select = $('[data-catalogue-select]', panel), form = $('[data-catalogue-form]', panel), showArchived = $('[data-show-archived]', panel);
    let records = [];
    function fill() {
        const e = records.find(x => x.id === select.value);
        if (!e) {
            form.innerHTML = '<p class="muted">No events available. Include drafts and archived events to view archived records.</p>';
            return;
        }
        const fields = [['date', 'Event start date', 'date'], ['end_date', 'Event end date', 'date'], ['time', 'Start time (IST)', 'time'], ['registration_start', 'Registration opens (ISO + timezone)', 'text'], ['registration_end', 'Registration closes (ISO + timezone)', 'text'], ['source_url', 'Original source URL', 'url'], ['registration_url', 'Official registration URL', 'url'], ['poster_url', 'Official HTTPS poster URL or stored poster path (optional)', 'text'], ['capacity', 'Registration capacity (blank = unlimited)', 'number'], ['source_label', 'Source description', 'text'], ['organiser', 'Organiser', 'text']];
        form.innerHTML = `<div class="form-grid">${fields.map(([key, label, type]) => `<label>${label}<input type="${type}" name="${key}" value="${esc(e[key] || '')}"></label>`).join('')}<label>Verification<select name="verification">${['unverified', 'confirmed'].map(v => `<option ${e.verification === v ? 'selected' : ''}>${v}</option>`).join('')}</select></label><label>Registration mode<select name="registration_mode">${['none', 'external', 'internal'].map(v => `<option ${e.registration_mode === v ? 'selected' : ''}>${v}</option>`).join('')}</select></label></div><label>Upload poster (PNG/JPEG/WebP, max 1 MB)<input type="file" accept="image/png,image/jpeg,image/webp" data-poster-file></label><button type="button" data-poster-upload>Upload poster</button><p data-poster-status role="status"></p><label class="checkline"><input type="checkbox" name="archived" ${e.archived ? 'checked' : ''}> Archive from public listings (keep existing records)</label>${eventSource(e)}<p class="error" role="status"></p><button class="gold" type="submit">Save publication settings</button>`;
        $('[data-poster-upload]',form).onclick=async()=>{const file=$('[data-poster-file]',form).files[0],out=$('[data-poster-status]',form);if(!file||file.size>1048576){out.textContent='Choose an image under 1 MB.';return;}try{const content=await new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).split(',')[1]);r.onerror=reject;r.readAsDataURL(file);});const result=await api('admin/poster',{event_id:e.id,image:content});form.elements.poster_url.value=result.poster_url;out.textContent=result.message;}catch(err){out.textContent=err.message||'Upload failed.';}};
    }
    function updateOptions() {
        const selected = window.newEventDraft || select.value;
        if(window.newEventDraft) showArchived.checked=true;
        const visibleRecords = records.filter(event => showArchived.checked || (!event.archived && event.verification==='confirmed'));
        select.innerHTML = visibleRecords.map(e => `<option value="${esc(e.id)}">${esc(e.name)}${e.archived ? ' (draft / archived)' : e.verification!=='confirmed' ? ' (needs review)' : ''}</option>`).join('');
        if (visibleRecords.some(event => event.id === selected))
            select.value = selected;
        if(window.newEventDraft){window.newEventDraft=null;panel.scrollIntoView({block:'start'});}
        fill();
    }
    async function load() { const d = await api('admin/catalogue', {}); if (!panel.isConnected)
        return; records = d.events; const review = $('[data-source-checks]', panel); review.innerHTML = '<h4>Source monitor</h4>' + ((d.source_checks || []).map(x => `<p><strong>${esc(x.status)}</strong> · ${esc(x.url)}<br><small>${esc(x.checked_at)} · ${esc(x.note)}</small></p>`).join('') || '<p>Run python -m scripts.check_event_sources to check original pages.</p>'); updateOptions(); }
    select.onchange = fill;
    showArchived.onchange = updateOptions;
    form.onsubmit = async (ev) => { ev.preventDefault(); if (!confirm('Save these publication and registration settings?'))
        return; const btn = $('button[type=submit]', form); btn.disabled = true; try {
        const values = Object.fromEntries(new FormData(form));
        await api('admin/catalogue', { action: 'save', id: select.value, ...values, archived: form.elements.archived.checked });
        data = await api('data');
        await load();
        toast('Catalogue updated.');
    }
    catch (e) {
        $('.error', form).textContent = e.message;
    }
    finally {
        btn.disabled = false;
    } };
    load().catch(e => form.textContent = e.message);
}

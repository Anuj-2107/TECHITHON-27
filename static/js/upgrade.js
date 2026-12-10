/* Academic, notification, FAQ, council and schedule helpers. */
'use strict';
// Loaded after the existing application and games. Existing routes and scores remain compatible.
let academic = null;
const external = (url, label) => `<a class="btn outline" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
const eventOptions = events => events.map(e => `<option value="${esc(e.id)}">${esc(e.name)}</option>`).join('');
const listMarkup = items => `<ul class="info-list">${(items || []).map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
const isRegistered = id => me.registrations.some(r => r.event_id === id);
function contactMarkup(e) {
    const contacts=e.volunteer_contacts || [];
    const item=c=>`<div class="contact-block"><strong>${esc(c.name)}</strong><div><a href="tel:${esc(c.phone)}">${esc(c.phone)}</a></div><div><a href="mailto:${esc(c.email)}">${esc(c.email)}</a></div></div>`;
    if(contacts.length) return '<h4>Event coordinators</h4>'+contacts.map(item).join('');
    return `<div class="contact-block"><strong>${esc(e.coordinator || 'Organiser enquiries')}</strong>${e.contact_sample ? '<span class="tag">Sample contact · not dialable</span>' : ''}<div>Phone: ${e.phone ? (e.contact_sample ? esc(e.phone) : `<a href="tel:${esc(e.phone)}">${esc(e.phone)}</a>`) : 'Not listed'}</div><div>Email: ${e.email ? (e.contact_sample ? esc(e.email) : `<a href="mailto:${esc(e.email)}">${esc(e.email)}</a>`) : 'Not listed'}</div></div>`;
}
function realMap() { const rooms = data.campus_rooms || []; return `<section class="card indoor-guide"><div class="eyebrow">INDOOR CAMPUS DIRECTORY</div><h2>Find your floor</h2><p>Locations from published Atharva records. Confirm current access with staff; this directory is not a scale floor plan or a confirmed event-room allocation.</p><label>Find a room or facility<input data-campus-search placeholder="Search lab, auditorium, library…"></label><label>Building / phase<select data-campus-phase><option value="All">All buildings</option>${[...new Set(rooms.map(r => r.phase))].map(p => `<option value="${esc(p)}">${esc(p)}</option>`).join('')}</select></label><div class="floor-filter" role="group" aria-label="Filter by floor">${['All', 1, 2, 3, 4, 5].map(f => `<button data-floor="${f}" aria-pressed="${f === 'All'}">${f === 'All' ? 'All floors' : 'Floor ' + f}</button>`).join('')}</div><div class="floor-stack">${[5, 4, 3, 2, 1].map(f => `<div class="floor-row" data-floor-row="${f}"><div class="floor-number"><strong>${f}</strong><small>FLOOR</small></div><div class="floor-rooms">${rooms.filter(r => r.floor === f).map(r => `<details class="room-tile" data-phase="${esc(r.phase)}" data-room="${esc((r.name + ' ' + r.room + ' ' + r.phase).toLowerCase())}"><summary><strong>${esc(r.name)}</strong><span>${esc(r.phase)} · ${esc(r.room)}</span></summary><p class="room-location"><strong>Floor ${r.floor}</strong> · ${esc(r.phase)} · ${esc(r.room)}</p><button type="button" class="room-source-toggle" data-room-source aria-expanded="false">View location record</button><div class="room-source-panel" hidden><strong>Published record</strong><p>${esc(r.year)} · Atharva College of Engineering.</p><p>The existing directory records ${esc(r.name)} at ${esc(r.phase)}, floor ${r.floor}, ${esc(r.room)}. This is a historical reference, not a current room allocation. Confirm with campus staff before visiting.</p></div></details>`).join('')}</div></div>`).join('')}</div><p data-no-rooms hidden>No matching facility found. Ask the event desk for other room locations.</p><div class="notice"><strong>Other documented facilities</strong><p>Robotics training centre, innovation lab, iMac lab and other campus amenities are published by Atharva; floor and room numbers were not verified. Ask the event desk for directions.</p><div class="actions">${link('#academics', 'University facilities and academic information')}</div></div><div class="campus-tour-note"><h3>Campus orientation</h3><p>Use the searchable directory above to locate known floors. The university also provides an online virtual tour; it is an optional external resource and requires an internet connection.</p>${external('https://atharvauniversity.org/virtual-campus-tour', 'Open official 360° tour')}</div></section>`; }
function bindCampus() {
    document.querySelectorAll('.indoor-guide').forEach(host => {
        let floor = 'All';
        host.querySelectorAll('[data-room-source]').forEach(b => b.onclick = () => { const panel = b.nextElementSibling; panel.hidden = !panel.hidden; b.setAttribute('aria-expanded', String(!panel.hidden)); b.textContent = panel.hidden ? 'View location record' : 'Hide location record'; });
        const input = host.querySelector('[data-campus-search]');
        function filter() {
            let count = 0;
            host.querySelectorAll('[data-floor-row]').forEach(row => {
                let n = 0;
                row.querySelectorAll('[data-room]').forEach(tile => {
                    tile.hidden = !(tile.dataset.room.includes(input.value.trim().toLowerCase()) && (floor === 'All' || floor === row.dataset.floorRow) && (host.querySelector('[data-campus-phase]').value === 'All' || tile.dataset.phase === host.querySelector('[data-campus-phase]').value));
                    if (!tile.hidden)
                        n++;
                });
                row.hidden = !n;
                count += n;
            });
            host.querySelector('[data-no-rooms]').hidden = !!count;
        }
        input.oninput = filter;
        host.querySelector('[data-campus-phase]').onchange = filter;
        host.querySelectorAll('[data-floor]').forEach(b => b.onclick = () => { floor = b.dataset.floor; host.querySelectorAll('[data-floor]').forEach(x => x.setAttribute('aria-pressed', String(x === b))); filter(); });
    });
}
const faqItems = [['When and where is TECHITHON’27?', 'The complete TECHITHON festival schedule has not been officially verified. Individual events are listed with their published dates, venues and registration status. The website development presentation is on 11 December 2026 according to the committee notice. LogiTHON is a separate organiser event. Consult each original source before travelling.'], ['How do I register for an event?', 'Choose an event on the Events page. Open events with an external form must be registered through the organiser’s site. For a verified event accepting local registration, sign in, review requirements and complete the form; your pass appears in the Digital Passport. Closed and unverified events cannot accept local registration.'], ['How do I find my event venue?', 'Open Campus to browse the indoor floor directory, with documented labs, auditorium and library locations. The campus photograph gallery helps you explore university spaces. The event page lists its published venue and source. Confirm exact rooms with the event council because indoor floor plans are not yet verified.'], ['How will I receive changes to my event?', 'Sign in and open Updates to see announcements for competitions you have registered for. Council members can publish messages to their assigned participants, including reporting-time changes or instructions. You can also opt in to email or WhatsApp from your contact settings. External deliveries require the organisers to configure the relevant delivery services.'], ['How can I contact the event council?', 'Every competition includes a council desk in its information panel. Sample contacts are clearly marked and are not callable. The administrator can replace them with approved names, numbers and emails, which the site and TECH GUIDE share. For general university enquiries use info@atharvauniversity.org or 022 4029 4949. Snigdha Raut is listed in the supplied notice specifically for the website development competition.'], ['Are the online games part of the official competition?', 'The Gaming Arena is an optional recreational experience inside this website. You can practise typing, solve mazes, answer questions and play local board games. Signing in allows you to save personal bests and unlock achievements in your passport. These scores are not official on-campus event results.'], ['Where can I find academic information?', 'Open University & Academics to explore undergraduate schools, postgraduate offerings, facilities and admissions information. Each school includes an overview and links to official curriculum resources where available. The university publishes programme-specific eligibility and semester details; always use those resources for academic decisions. TECH GUIDE can help navigate this information.']];
function historyPage() { return page('The journey of TECHITHON.', 'Two decades of student innovation, technical learning and collaborative problem-solving.', `<div class="card history-intro"><div class="eyebrow">THE FESTIVAL / EST. 2004-5</div><h2>From ideas to impact.</h2><p>TECHITHON originated as an intercollegiate technical festival at Atharva College of Engineering, giving engineering students opportunities to present projects, develop practical knowledge and exchange ideas. The festival has evolved through student-led activities and IEEE-linked editions, bringing technical learning beyond the classroom.</p><p>Its purpose is to cultivate logical reasoning, engineering judgement, creative problem-solving and collaboration. From hands-on competitions to project exhibitions, the festival encourages participants to connect technology with real needs.</p></div><div class="history-track">${(academic?.history || []).map(([year, txt]) => `<article class="card history-item"><div class="history-date"><span>YEAR / EDITION</span><strong>${esc(year === '2027 edition' ? '2027' : year)}</strong>${year === '2027 edition' ? '<small>Edition name</small>' : ''}</div><div class="history-copy"><h3>${esc(year === '2027 edition' ? 'The next chapter' : 'Festival milestone')}</h3><p>${esc(txt)}</p></div></article>`).join('')}</div><div class="actions">${external('https://atharvauniversity.org/ieee-techithon-2026', 'University festival reference')}${external('https://events.vtools.ieee.org/m/375167', 'IEEE 2023 record')}${link('#events', 'Explore competitions', 'gold')}</div>`, 'FESTIVAL / HISTORY'); }
function academicPage() {
    if (!academic)
        return page('University & academics', 'Academic information is loading.', link('#home', 'Home'));
    return page('University & academics.', 'Explore programmes, curriculum resources, admission guidance and real campus facilities.', `<div class="card"><h2>Atharva University Mumbai</h2><p>${esc(academic.overview)}</p><h3>Vision & leadership</h3><p>Hon. Shri Sunil Rane, Founder & Chancellor, is acknowledged for his contribution to the institution’s development. The university emphasises innovation-oriented learning, research and industry engagement.</p></div><h2 class="block-title">Schools and programmes</h2><input id="schoolSearch" placeholder="Search B.Tech, design, law, MBA, syllabus…" aria-label="Search academic programmes"><div class="grid academic-grid">${academic.schools.map(s => `<article class="card school-card" data-search="${esc((s.name + ' ' + s.programmes.join(' ')).toLowerCase())}"><h3>${esc(s.name)}</h3><p>${esc(s.focus)}</p>${listMarkup(s.programmes)}<details><summary>Official curriculum resources</summary>${(s.curricula || []).map(([n, u]) => `<p>${external(u, n)}</p>`).join('')}<p>For exact semester subjects, credits and eligibility, consult the university's course catalogue.</p>${external(s.url || 'https://atharvauniversity.org/undergraduate-programs', 'Programme details')}</details></article>`).join('')}</div><div class="split full-split"><article class="card"><h2>Admissions</h2><p>${esc(academic.admissions)}</p>${external('https://atharvauniversity.org/admission-contact-us', 'Admissions enquiry')}${external('https://atharvauniversity.org/postgraduate-programs', 'Postgraduate programmes')}</article><article class="card"><h2>Facilities & student life</h2><p>${esc(academic.facilities)}</p>${external('https://atharvauniversity.org/central-facilities', 'Facilities')}${external('https://atharvauniversity.org/library', 'Library')}${link('#campus', 'View campus facilities')}</article></div><div class="card"><h3>Official information directory</h3><p>Programme lists are based on the university’s published catalogue. Exact semester tables are linked where available, rather than guessed.</p><div class="actions">${academic.links.map(([n, u]) => external(u, n)).join('')}</div></div>`, 'ATHARVA / ACADEMICS');
}
function scheduleMarkup() { return catalogueSchedule(); }
function notifications() { return page('Your event updates.', 'Announcements and contact preferences for your registered competitions.', me.user ? `<div class="split full-split"><div class="card"><h3>Notification inbox</h3><button id="readUpdates">Mark all as read</button><div id="inboxItems" class="update-list">Loading…</div></div><div class="card"><h3>Contact preferences</h3><form id="prefsForm"><label>Mobile number (international format)<input name="phone" type="tel" value="${esc(me.user.phone || '')}" placeholder="+91…"></label><label class="checkline"><input type="checkbox" name="email_opt" ${me.user.email_opt ? 'checked' : ''}> Receive email updates</label><label class="checkline"><input type="checkbox" name="wa_opt" ${me.user.wa_opt ? 'checked' : ''}> Receive WhatsApp updates</label><p class="muted">In-app notifications are always available. External channels require consent and configured provider credentials.</p><button class="gold">Save preferences</button></form></div></div>` : `<div class="card form-card">${link('#login', 'Sign in', 'gold')}</div>`, 'PASSPORT / UPDATES'); }
function staffPage() { return page('Council workspace.', 'Manage participants and publish announcements for your assigned competitions.', me.user?.role === 'council' ? `<div id="staffContent" class="card">Loading your assignments…</div><button id="logout" class="outline">Sign out</button>` : `<div class="card form-card"><h3>Authorised staff only</h3><p>The administrator sends email invitations. Accept your invitation before signing in as a volunteer. Sign in with your existing credentials. Participant accounts cannot access registration lists.</p>${link('#login', 'Staff sign in', 'gold')}${link('#admin', 'Administrator console')}</div>`, 'COUNCIL / WORKSPACE'); }
async function loadStaff() {
    const host = $('#staffContent');
    if (!host)
        return;
    try {
        const d = await api('council/dashboard');
        if (!host.isConnected)
            return;
        if (!d.events.length) {
            host.innerHTML = `<div class="stats"><div class="stat"><strong>0</strong><span>Assigned events</span></div><div class="stat"><strong>0</strong><span>Registrations</span></div></div><h3>No events assigned</h3><p class="muted">You are signed in as a Council Member (${esc(me.user.email)}), but no events are currently assigned to your account. Contact the Administrator to assign events to you.</p><div class="actions"><a class="btn gold" href="#passport">My registrations &amp; passes</a><a class="btn outline" href="#events">Join other events</a></div>`;
            teamCommunication(host);
            return;
        }
        host.innerHTML = `<div class="stats"><div class="stat"><strong>${d.events.length}</strong><span>Assigned events</span></div><div class="stat"><strong>${d.registrations.length}</strong><span>Registrations</span></div><div class="stat"><strong>${d.registrations.filter(r => r.checked_in).length}</strong><span>Checked in</span></div></div><div class="actions"><a class="btn gold" href="#passport">My registrations &amp; passes</a><a class="btn outline" href="#events">Join other events</a></div><h3>Your assigned events</h3><div class="grid">${d.events.map(e => { const cnt = d.registrations.filter(r => r.event_id === e.id).length; return `<article class="card"><span class="tag">${esc(e.category)}</span><h4>${esc(e.name)}</h4><p>${esc(e.time)} IST · ${esc(e.duration)} · ${esc(e.venue)}</p><p><strong>${cnt}</strong> registration(s)</p></article>`; }).join('')}</div><h3 style="margin-top:24px">Participant records</h3><div class="form-grid"><label>Search<input id="staffSearch" placeholder="Search participant, college, event…"></label><label>Filter by event<select id="staffEventFilter"><option value="all">All assigned events</option>${eventOptions(d.events)}</select></label></div>${d.registrations.length ? `<div class="table-scroll"><table><thead><tr>${['Name', 'Email', 'Phone', 'College', 'Event', 'Team', 'Members', 'Pass', 'Status', 'Check-in'].map(x => `<th>${x}</th>`).join('')}</tr></thead><tbody>${d.registrations.map(r => `<tr data-event-id="${esc(r.event_id)}">${['name', 'email', 'phone', 'college', 'event_id', 'team', 'members', 'id'].map(k => `<td>${esc(r[k] || '—')}</td>`).join('')}<td><select aria-label="Registration status" data-council-status="${esc(r.id)}">${['confirmed', 'pending', 'rejected'].map(x => `<option ${x === r.registration_status ? 'selected' : ''}>${x}</option>`).join('')}</select></td><td><button data-staff-check="${esc(r.id)}" data-state="${r.checked_in}">${r.checked_in ? 'Undo' : 'Check in'}</button></td></tr>`).join('')}</tbody></table></div>` : '<p class="muted">No participants registered for your assigned events yet.</p>'}<h3>Publish event update</h3><form id="staffAnnounce"><label>Event<select name="event_id">${eventOptions(d.events)}</select></label><label>Title<input name="title" maxlength="120" required></label><label>Message<textarea name="message" maxlength="2000" required></textarea></label><button class="gold">Publish to registered participants</button></form><h3>Recent updates</h3>${d.announcements.map(a => `<article class="update-item"><strong>${esc(a.title)}</strong><p>${esc(a.message)}</p><small>${esc(a.created)} UTC · ${esc(a.event_id)}</small></article>`).join('') || '<p class="muted">No updates published yet.</p>'}`;
        if (typeof bindStatuses === 'function')
            bindStatuses(host, 'council');
        teamCommunication(host);

        const filterRows = () => { const q = ($('#staffSearch')?.value || '').toLowerCase(), ev = $('#staffEventFilter')?.value || 'all'; $$('tbody tr', host).forEach(r => r.hidden = (ev !== 'all' && r.dataset.eventId !== ev) || !r.textContent.toLowerCase().includes(q)); };
        if ($('#staffSearch'))
            $('#staffSearch').oninput = filterRows;
        if ($('#staffEventFilter'))
            $('#staffEventFilter').onchange = filterRows;
        $$('[data-staff-check]', host).forEach(b => b.onclick = async () => {
            b.disabled = true;
            try {
                await api('council/checkin', { id: b.dataset.staffCheck, checked_in: b.dataset.state === '0' });
                loadStaff();
            }
            catch (e) {
                toast(e.message);
                b.disabled = false;
            }
        });
        const f = $('#staffAnnounce');
        if (f)
            f.onsubmit = async (e) => {
                e.preventDefault();
                const b = $('button', f);
                b.disabled = true;
                try {
                    toast((await api('announce', Object.fromEntries(new FormData(f)))).message);
                    loadStaff();
                }
                catch (e) {
                    toast(e.message);
                }
                finally {
                    b.disabled = false;
                }
            };
    }
    catch (e) {
        host.textContent = e.message;
    }
}
async function loadInbox() {
    const host = $('#inboxItems');
    if (!host)
        return;
    try {
        const d = await api('inbox');
        if (!host.isConnected)
            return;
        host.innerHTML = d.items.map(a => `<article class="update-item ${a.seen ? '' : 'unread'}"><span class="tag">${a.seen ? 'Read' : 'New update'}</span><h3>${esc(a.title)}</h3><p>${esc(a.message)}</p><small>${esc(a.created)} UTC · ${esc(data.events.find(e => e.id === a.event_id)?.name || a.event_id)}</small></article>`).join('') || '<p>No updates yet. Register for a competition to receive announcements.</p>';
    }
    catch (e) {
        host.textContent = e.message;
    }
}
function bindUpgrade(p) {
    if (p === 'staff' || $('#staffContent'))
        loadStaff();
    if (p === 'updates') {
        loadInbox();
        const b = $('#readUpdates');
        if (b)
            b.onclick = async () => {
                try {
                    await api('inbox/read', {});
                    loadInbox();
                }
                catch (e) {
                    toast(e.message);
                }
            };
        const f = $('#prefsForm');
        if (f)
            f.onsubmit = async (e) => {
                e.preventDefault();
                try {
                    toast((await api('preferences', { phone: f.elements.phone.value, email_opt: f.elements.email_opt.checked, wa_opt: f.elements.wa_opt.checked })).message);
                    me = await api('me');
                }
                catch (e) {
                    toast(e.message);
                }
            };
    }
    const sf = $('#scheduleFilter');
    if (sf)
        sf.onchange = () => $$('[data-schedule-cat]').forEach(el => el.hidden = sf.value !== 'All' && el.dataset.scheduleCat !== sf.value);
    const ss = $('#schoolSearch');
    if (ss)
        ss.oninput = () => $$('.school-card').forEach(el => el.hidden = !el.dataset.search.includes(ss.value.toLowerCase()));
}
function councilAdmin(host, key) {
    // Invitation-only controls are mounted by access360.js; never render legacy assignment forms.
    host.innerHTML='<p>Loading administrator communications…</p>';
}
function renderChatAnswer(el, answer) {
    el.textContent = '';
    for (const line of String(answer).split(/\n+/)) {
        if (!line.trim())
            continue;
        const p = document.createElement('span');
        p.className = 'chat-paragraph';
        const chunks = line.split(/(https:\/\/[^\s]+)/g);
        for (const chunk of chunks) {
            if (chunk.startsWith('https://')) {
                try {
                    const u = new URL(chunk);
                    const a = document.createElement('a');
                    a.href = u.href;
                    a.target = '_blank';
                    a.rel = 'noopener noreferrer';
                    a.textContent = u.hostname + u.pathname;
                    p.append(a);
                }
                catch {
                    p.append(chunk);
                }
            }
            else
                p.append(chunk.replace(/^[-*]\s/, '• '));
        }
        el.append(p);
    }
}

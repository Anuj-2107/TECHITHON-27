/* Main client router, session state, page renderers and shared interactions. Event facts are delegated to catalogue.js. */
'use strict';
const $ = (s, root = document) => root.querySelector(s), $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const main = $('#main');
let data = { events: [], venues: [] }, me = { user: null, registrations: [], scores: [] }, cleanup = () => { }, renderId = 0;
let toastTimer;
async function api(path, body, externalSignal) {
    if (location.protocol === 'file:')
        throw Error('Do not open index.html directly. Start START_WINDOWS.bat and open the Python server URL.');
    let r;
    const controller = new AbortController();
    const stopRequest = () => controller.abort();
    const timeout = setTimeout(() => controller.abort(), 30000);
    if (externalSignal) {
        if (externalSignal.aborted)
            controller.abort();
        else
            externalSignal.addEventListener('abort', stopRequest, { once: true });
    }
    try {
        r = await fetch('/api/' + path, { ...(body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }), credentials: 'same-origin', cache: 'no-store', signal: controller.signal });
        let d;
        try {
            d = await r.json();
        }
        catch {
            throw Error('Unexpected server response (HTTP ' + r.status + '). Open the URL printed by your TECHITHON launcher, not VS Code Live Server.');
        }
        if (!r.ok)
            throw Error(d.error || 'Request failed (HTTP ' + r.status + ')');
        return d;
    }
    catch (e) {
        if (externalSignal?.aborted)
            throw Error('Generation stopped.');
        if (e.name === 'AbortError')
            throw Error('The Python server did not respond in time. Check its terminal and retry.');
        if (e instanceof TypeError)
            throw Error('Cannot reach the Python server. Keep its terminal open, use the exact URL printed by your TECHITHON launcher and retry.');
        throw e;
    }
    finally {
        clearTimeout(timeout);
        externalSignal?.removeEventListener('abort', stopRequest);
    }
}
function toast(t) { const el = $('#toast'); el.textContent = t; el.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => el.hidden = true, 4200); }
const link = (url, text, cls = 'outline') => `<a class="btn ${cls}" href="${url}">${text}</a>`;
const notice = `<div class="notice programme-note"><strong>Event information:</strong> Only reviewed organiser announcements are published. Unverified listings remain in administrator review. Registration status follows the published deadlines (IST). No payments are collected here.</div>`;
const heading = (label, title, desc) => `<div class="page-head"><div class="wrap"><div class="eyebrow">${label}</div><h1>${title}</h1><p>${desc}</p></div></div>`;
const section = (label, title, body, desc = '') => `<section class="section"><div class="wrap reveal"><div class="section-head"><div><div class="eyebrow">${label}</div><h2>${title}</h2></div>${desc ? `<p>${desc}</p>` : ''}</div>${body}</div></section>`;
const eventCard = e => catalogueCard(e);
const scheduleRows = () => scheduleMarkup();
const mapMarkup = () => realMap();
const university = `<div class="uni-panel"><div class="eyebrow">Atharva University · Mumbai</div><h2>Built for the curious.</h2><figure class="campus-photo"><img src="https://atharvauniversity.org/wp-content/uploads/2026/08/20220825150239_IMG_9475-1-scaled.jpg" alt="Atharva University Mumbai campus" loading="lazy" width="640" height="360" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><div class="photo-fallback" hidden>ATHARVA / MUMBAI<br><a href="#campus">View campus facilities →</a></div><figcaption>Official campus photograph: <a href="https://atharvauniversity.org/" target="_blank" rel="noopener">Atharva University website</a>.</figcaption></figure><p>Atharva University brings multiple academic schools, laboratories, research and student services together in its connected vertical campus in Malad. Its approach emphasises practical learning, interdisciplinary collaboration and industry engagement.</p><p>Explore engineering, business, computing, design, architecture, law, hospitality, film, humanities and performing arts, plus postgraduate study and research.</p><div class="actions">${link('#academics', 'Explore courses & syllabus →', 'gold')}</div><div class="founder"><div class="eyebrow">Vision &amp; leadership</div><h3>Hon. Shri Sunil Rane</h3><p>Founder &amp; Chancellor, Atharva University Mumbai. We acknowledge his leadership in creating an environment for student innovation, technology and education.</p><a href="https://atharvauniversity.org/leadership" target="_blank" rel="noopener">University leadership ↗</a></div><p>Malad-Marve Road, Charkop Naka, Malad West, Mumbai 400095.</p><div class="actions"><a class="btn outline" href="https://atharvauniversity.org/" target="_blank" rel="noopener">University website ↗</a><a class="btn outline" href="#history">Festival history ↗</a></div><p class="muted">If the university website is unavailable: <a href="mailto:info@atharvauniversity.org">info@atharvauniversity.org</a> · <a href="tel:+912240294949">022 4029 4949</a></p></div>`;
const aboutCopy = `<p>TECHITHON began in 2004-5 as an intercollegiate technical festival at Atharva College of Engineering. It gives students a platform to practise technical skills, share projects, challenge their thinking and collaborate beyond the classroom.</p><p>Its emphasis on rational thinking, innovation and practical problem-solving connects academic knowledge with real-world needs. Past IEEE-linked editions have featured student innovation, project displays and technical learning.</p><h3>What to experience</h3><p>Explore source-backed competitions, read their published requirements and follow the appropriate organiser registration links. Browser games are recreational and separate from official events. Your digital passport keeps your entries and achievements in one place.</p><h3>A continuing tradition</h3><p>From the festival’s early years to online editions and recent project exhibitions, TECHITHON has encouraged students to develop ideas and demonstrate their work. Discover the milestones in our dedicated history page.</p><a class="btn outline" href="#history">Explore Festival History ↗</a>`;
function home() {
    return `<section class="hero"><div class="wrap hero-grid"><div class="hero-copy"><div class="eyebrow">Atharva University · Mumbai presents</div><h1>TECHITHON<span>’27.</span></h1><h2>Make tomorrow happen.</h2><p>A festival for the builders, thinkers and curious minds. Discover competitions, challenge yourself in the arena and explore a world of innovation.</p><div class="actions">${me.registrations.length ? link('#passport', 'Your passes ↗', 'gold') : link('#register', 'Register now ↗', 'gold')}${link('#events', 'Explore events →')}</div><div class="hero-note">UPCOMING UNIVERSITY EVENTS · MUMBAI</div><div id="countdown" class="countdown" aria-label="Next confirmed event"></div><a class="subtle-link" href="#presentation">Explore the experience ↗</a></div><div class="core-wrap"><canvas id="energy" aria-label="Interactive rotating three-dimensional energy core"></canvas><span class="hero-index">01 / INTERACTIVE CORE</span><button class="core-caption secret-trigger" data-secret="core" title="Discover the energy core">MOVE YOUR POINTER · EXPLORE THE CORE ✧</button></div></div></section><div class="ticker"><span>${('✳ INNOVATE &nbsp; / &nbsp; BUILD &nbsp; / &nbsp; COMPETE &nbsp; / &nbsp; PLAY &nbsp; / &nbsp; EXPLORE &nbsp; / &nbsp; ATHARVA UNIVERSITY &nbsp; / &nbsp; ').repeat(4)}</span></div>
${section('01 / The festival', 'Where ideas meet action.', `<div class="split"><div>${aboutCopy}</div><div class="card"><div class="eyebrow">A history of innovation</div><h2 style="color:var(--gold)">2004-5 <button class="secret-trigger" data-secret="history" aria-label="Discover history achievement">✧</button></h2><p>TECHITHON traces its roots to the 2004-5 academic year, according to Atharva College of Engineering.</p>${link('#about', 'Discover the story →')}</div></div>`)}
${section('02 / Experience at a glance', 'Your next challenge.', `<div class="stats">${[[data.events.filter(e => e.verification === 'confirmed').length, 'Confirmed events'], [6, 'Playable browser games'], [new Set(data.events.map(e => e.category)).size, 'Event categories'], [1, 'Digital passport']].map(([n, l]) => `<div class="stat"><strong>${n}</strong><span>${l}</span></div>`).join('')}</div>`)}
${section('03 / Competitions', 'Choose your arena.', `<div class="grid">${data.events.filter(e => e.verification === 'confirmed').slice(0, 3).map(eventCard).join('')}</div><div class="actions">${link('#events', 'View all competitions →')}</div>`, 'From lines of code to real-world machines, find a challenge that matches your ambition.')}
${section('04 / Gaming', 'Take a break. Level up.', `<div class="feature-panel"><div class="eyebrow">TECH ARENA / PLAY NOW</div><h2>Six games.<br>One leaderboard.</h2><p>Test your reflexes, navigate a robot, play chess, aim for carrom pockets and earn XP.</p>${link('#arena', 'Enter the arena ↗', 'gold')}</div>`)}
${section('05 / Campus discovery', 'Explore our campus.', `<div class="campus-home-stack"><div class="campus-home-directory">${campusExplorer(true)}</div><div class="card campus-home-cta"><div><h3>Discover more campus photographs</h3><p>Explore real photographs of laboratories, classrooms, library and auditorium.</p></div>${link('#campus', 'Explore campus →')}</div></div>`)}
${section('06 / Festival programme', 'A day of discovery.', `${scheduleRows()}<div class="actions">${link('#schedule', 'View full schedule →')}</div>`, 'Individual event dates · All times IST')}
${section('07 / Our university', 'The home of possibility.', university)}
${section('08 / Your identity', 'Unlock your passport.', `<div class="split"><div><h3>Register. Play. Achieve.</h3><p>Get a unique registration ID, keep track of your events and build your XP through the arena.</p>${link('#passport', 'Open digital passport ↗', 'gold')}</div><div class="card passport"><span class="tag">Participant passport</span><h2>TECH / 027</h2><p>Explorer level · Your progress starts here.</p><div class="xp"><i style="width:35%"></i></div><div class="badge-row"><span>Explorer</span><span>Competitor</span><span>Gamer</span></div></div></div>`)}
<section class="cta"><div class="eyebrow" style="justify-content:center">09 / Join the experience</div><h2>Ready to make your mark?</h2><p>Choose your challenge and reserve your place.</p><div class="actions">${link('#register', 'Get your festival pass ↗', 'gold')}${link('#about', 'More about TECHITHON')}</div></section>`;
}
function page(title, desc, body, label = 'TECHITHON / 27') { return heading(label, title, desc) + `<div class="wrap page-content">${body}</div>`; }
function eventList() { return page('Find your challenge.', 'Discover the competition lineup. Search by event name or category.', `${notice}<input id="eventSearch" placeholder="Search competitions…" aria-label="Search competitions"><div class="filters" id="eventFilters">${['All', ...new Set(data.events.map(e => e.category))].map(c => `<button class="${c === 'All' ? 'active' : ''}" data-filter="${esc(c)}">${esc(c)}</button>`).join('')}</div><div id="eventGrid"><h2 class="catalogue-group-title">Confirmed announcements</h2><div class="grid">${data.events.filter(e => e.verification === 'confirmed').map(eventCard).join('') || '<p>No confirmed events published.</p>'}</div><h2 class="catalogue-group-title">Third-party listings · awaiting official verification</h2><div class="grid">${data.events.filter(e => e.verification !== 'confirmed').map(eventCard).join('') || '<p>No pending listings.</p>'}</div></div><p id="emptyEvents" hidden>No matching events.</p>`); }
function eventDetail(id) { return catalogueDetail(id); }
// A single credential form serves every role. The server decides the workspace.
function auth(mode = 'login') {
    const signup = mode === 'signup';
    return `<section class="wrap auth-layout">
        <aside class="auth-story">
            <div class="eyebrow">ATHARVA / DIGITAL WORKSPACE</div>
            <div class="auth-emblem" aria-hidden="true">✳</div>
            <h1>${signup ? 'Your next chapter starts here.' : 'Welcome back.'}</h1>
            <p>One account. A connected university experience. Discover events, manage your participation and access your assigned workspace.</p>
            <div class="auth-story-note"><span class="auth-status-dot"></span> Secure account access <span>·</span> Role recognised automatically</div>
        </aside>
        <div class="card auth-card">
            <div class="eyebrow">ACCOUNT / ${signup ? 'CREATE' : 'SIGN IN'}</div>
            <h2>${signup ? 'Create account' : 'Sign in'}</h2>
            <p>${signup ? 'Enter your details to get started.' : 'Use your registered email and password.'}</p>
            <form id="authForm" data-mode="${mode}" data-role="auto">
                ${signup ? `<label>Full name<input name="name" required maxlength="120" autocomplete="name"></label>
                <label>College (optional)<input name="college" maxlength="120" autocomplete="organization"></label>
                <label>Mobile number<input required name="phone" type="tel" value="+91" placeholder="Enter mobile number" maxlength="20" autocomplete="tel"></label>
                <p class="muted">Contact details are visible only to authorised staff.</p>` : ''}
                <label>Email address<input name="email" type="email" placeholder="you@example.com" required autocomplete="email"></label>
                <label for="authPassword">Password</label>
                <div class="password-field">
                    <input id="authPassword" name="password" type="password" required minlength="${signup ? 8 : 1}" maxlength="128" autocomplete="${signup ? 'new-password' : 'current-password'}" placeholder="Enter your password">
                    <button type="button" data-password-toggle aria-controls="authPassword" aria-pressed="false">Show</button>
                </div>
                ${signup ? `<label>Confirm password<input name="confirm" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></label>` : ''}
                <p class="error" aria-live="polite"></p>
                <button class="gold auth-submit" type="submit">${signup ? 'Create account' : 'Sign in'} <span aria-hidden="true">→</span></button>
            </form>
            ${signup ? '' : `<div class="auth-recovery"><a href="#recover/reset">Forgot password?</a><a href="#access/invite-otp">Accept volunteer invitation</a></div>`}
            <div class="auth-footer">${signup ? 'Already registered? <a href="#login">Sign in</a>' : 'New here? <a href="#signup">Create an account</a>'}</div>
        </div>
    </section>`;
}
function registration(id) {
    if (me.user?.role === 'admin')
        return admin();
    const cataloguePage = catalogueRegistration(id);
    if (cataloguePage)
        return cataloguePage;
    if (me.user && (isRegistered(id) || data.events.every(e => isRegistered(e.id))))
        return page('Already registered.', 'Manage your existing entries in your passport.', link('#passport', 'View pass', 'gold') + link('#events', 'Explore events'));
    if (!me.user)
        return page('Register for TECHITHON.', 'Create your account to complete registration.', `${notice}<div class="card form-card registration-welcome"><div class="eyebrow">PARTICIPANT ACCESS</div><h2>Your passport starts here.</h2><p>Sign in or create an account to select events, register your team and receive a unique entry ID.</p><div class="actions">${link('#signup', 'Create account', 'gold')}${link('#login', 'Sign in')}</div></div>`);
    return page('Secure your spot.', 'Select your competition and confirm your participation details.', `${notice}<div class="card form-card"><div class="reg-progress" aria-label="Registration progress"><span class="active">01 / Participant</span><span>02 / Event</span><span>03 / Review</span></div><form id="registrationForm"><div data-reg-step="0"><h3>Your participant details</h3><div class="form-grid"><label>Full name<input readonly value="${esc(me.user.name)}"></label><label>College<input readonly value="${esc(me.user.college)}"></label></div><label>Email<input readonly value="${esc(me.user.email)}"></label><p class="muted">These details come from your account.</p></div><div data-reg-step="1" hidden><h3>Choose your competition</h3><label>Event<select name="event_id" id="regEvent" required>${data.events.filter(e => e.registration_status === 'open' && e.registration_mode === 'internal' && !isRegistered(e.id) && !managesEvent(e.id)).map(e => `<option value="${e.id}" ${e.id === id ? 'selected' : ''}>${esc(e.name)}</option>`).join('')}</select></label><p id="teamHint"></p><div id="teamFields"><label>Team name (optional for solo entry)<input name="team" maxlength="120"></label><label>Team members (one name per line, exclude yourself)<textarea name="members" maxlength="500" placeholder="Team member name"></textarea></label></div></div><div data-reg-step="2" hidden><h3>Review your registration</h3><div id="regReview" class="notice"></div><label style="display:flex;gap:10px;align-items:center"><input type="checkbox" style="width:auto;margin:0" required>I have reviewed my details and understand organiser approval is required for entry.</label></div><p class="error" aria-live="polite"></p><div class="actions"><button type="button" id="regBack" hidden>← Back</button><button type="button" id="regNext" class="gold">Continue →</button><button type="submit" id="regSubmit" class="gold" hidden>Confirm registration ↗</button></div></form></div>`);
}
function passport() {
    if (me.user?.role === 'admin')
        return admin();
    if (!me.user)
        return page('Your digital passport.', 'Track event registrations, game scores and achievements.', `<div class="card form-card"><h3>Sign in to unlock your passport.</h3>${link('#login', 'Sign in', 'gold')} ${link('#signup', 'Create account')}</div>`);
    const xp = me.scores.reduce((n, s) => n + s.score, 0), level = xp >= 2000 ? 'Legend' : xp >= 1000 ? 'Tech Master' : xp >= 600 ? 'Innovator' : xp >= 300 ? 'Challenger' : xp >= 100 ? 'Explorer' : 'Rookie';
    return page('Your digital passport.', 'Your festival activity, all in one place.', `<div class="card passport"><div class="eyebrow" style="margin-top:22px">Candidate passport · ${me.user.verified ? 'Email verified' : 'Email unverified'}</div><h2>${esc(me.user.name)}</h2><p>${esc(me.user.college)} · ${esc(me.user.email)}</p>${me.user.verified ? '' : `<p class="muted">Verify your email to complete account activation. <a href="#recover/verify">Verify email →</a></p>`}<h3>${level} / ${xp} XP</h3><div class="xp"><i style="width:${Math.min(100, xp / 20)}%"></i></div><div class="badge-row"><span>Account unlocked</span>${(me.discoveries || []).map(x => `<span>✧ ${esc(x)} discovery</span>`).join('')}${me.registrations.length ? '<span>Event explorer</span>' : ''}${me.scores.length ? '<span>Arena player</span>' : ''}${xp >= 300 ? '<span>Challenger</span>' : ''}</div><p class="muted">Find three hidden ✧ symbols to unlock explorer achievements.</p><div class="actions">${me.user.role === 'council' ? link('#staff', 'Volunteer workspace') : ''}${link('#updates', 'Updates & contact preferences', 'gold')}<button id="logout">Sign out</button></div></div><h2 style="margin-top:40px">Your event passes</h2>${me.registrations.length ? `<div class="grid">${me.registrations.map(r => `<article class="card"><span class="tag">${r.checked_in ? 'Checked in' : esc(r.registration_status || 'confirmed')}</span><h3>${esc(data.events.find(e => e.id === r.event_id)?.name || data.archived_events?.find(e => e.id === r.event_id)?.name || r.event_id)}</h3><p>${esc(r.id)}</p><p>Team: ${esc(r.team || 'Individual')}</p>${link('#campus/' + encodeURIComponent(r.event_id), 'Locate event')} ${(!r.registration_status || r.registration_status === 'confirmed') ? `<button data-pass="${esc(r.id)}">Print / QR pass</button>` : ''} <button data-cancel="${esc(r.id)}">Cancel</button></article>`).join('')}</div>` : `<p>No registrations yet.</p>${link('#events', 'Explore events →', 'gold')}`}<h2 style="margin-top:40px">Personal bests</h2><div class="grid">${me.scores.map(s => `<div class="card"><h3>${esc(s.game)}</h3><p>${s.score} XP</p></div>`).join('') || '<p>Play a game to earn XP.</p>'}</div>`);
}
const gameInfo = [['maze', 'Robo Maze', '◈', 'Explore generated mazes with endless progressive levels.'], ['reaction', 'Reaction Test', '⚡', 'Wait for green, then tap as fast as you can.'], ['quiz', 'Tech Quiz', '✳', 'Progressive timed rounds and competitive quiz modes.'], ['typing', 'Typing Battle', '⌘', 'Progress through longer passages and improve your accuracy.'], ['chess', 'Chess Practice', '♞', 'Two-player practice with standard piece movement.'], ['carrom', 'Carrom Challenge', '◎', 'Aim the striker and pocket coins in a physics-based challenge.']];
function arena() { return page('Enter the arena.', 'Play six interactive browser games. Sign in to save personal bests and earn XP.', `<div class="grid">${gameInfo.map(([id, name, icon, desc]) => `<article class="card event-card game-card"><div class="card-symbol">${icon}</div><span class="tag">Playable now</span><h3>${name}</h3><p>${desc}</p>${link('#game/' + id, 'Play now ↗', 'gold')}</article>`).join('')}</div><h2 style="margin-top:40px">Leaderboard <button class="secret-trigger" data-secret="arena" aria-label="Discover arena achievement">✧</button></h2><div class="card" id="leaderboard">Loading scores…</div><p class="muted">Arena rankings are recreational and separate from on-campus competition results.</p>`); }
function about() { return page('A festival for the future.', 'TECHITHON brings technology, innovation and student talent together.', `<div class="split"><div class="card"><h3>What is TECHITHON?</h3>${aboutCopy}</div>${university}</div><div class="card" style="margin-top:20px"><h3>Web Development Competition / confirmed notice</h3><p><strong>Date:</strong> December 11, 2026 · <strong>Time:</strong> 11:00 AM IST</p><p><strong>Venue:</strong> Phase 2 — Banquet Hall, Atharva University Mumbai.</p><p>Participants build and present a responsive, interactive website for the technical festival, explaining the creative and technical implementation.</p></div><div class="card faq-panel"><h2>Frequently asked questions</h2>${faqItems.map(([q, a]) => `<details><summary>${esc(q)}</summary><p>${esc(a)}</p></details>`).join('')}</div>`); }
function admin() { return page('Admin dashboard.', 'Manage registrations, volunteers, events and communications from one workspace.', me.user?.role === 'admin' ? `<div class="card admin-workspace-header"><div><div class="eyebrow">SECURE WORKSPACE</div><h3>Administrator workspace</h3><p>Signed in as ${esc(me.user.email)}</p></div><form id="adminForm"><input type="hidden" name="key" value=""><p class="error" aria-live="polite"></p><button class="gold">Refresh dashboard</button></form></div><div id="adminStats"></div><div class="admin-tabs" role="tablist" aria-label="Admin sections"><button type="button" role="tab" class="active" data-admin-tab="overview" aria-selected="true">Registrations</button><button type="button" role="tab" data-admin-tab="users" aria-selected="false">Volunteers</button><button type="button" role="tab" data-admin-tab="events" aria-selected="false">Events &amp; campus</button><button type="button" role="tab" data-admin-tab="comms" aria-selected="false">Communications</button><button type="button" role="tab" data-admin-tab="assistant" aria-selected="false">AI management</button></div><section class="admin-panel admin-stack" data-admin-panel="overview"><div id="adminBreakdown"></div><div id="adminResults" class="table-scroll"></div></section><section class="admin-panel admin-stack" data-admin-panel="users" hidden><div id="adminUsersHost"></div></section><section class="admin-panel admin-stack" data-admin-panel="events" hidden><div id="adminCreateHost"></div><div id="eventEditor" class="admin-stack"></div><div id="adminCampusHost"></div></section><section class="admin-panel admin-stack" data-admin-panel="comms" hidden><div id="adminCommsHost"></div></section><section class="admin-panel admin-stack" data-admin-panel="assistant" hidden><div id="adminAssistantHost" aria-live="polite"></div></section>` : `<div class="card form-card"><h3>Administrator access required</h3><p>Only authorised administrators can view this workspace.</p>${link('#login', 'Sign in', 'gold')}</div>`, 'ADMIN / WORKSPACE'); }
let assistantAdminLoadId = 0;
function renderAssistantAdmin(report) {
    const host = $('#adminAssistantHost');
    if (!host || me.user?.role !== 'admin')
        return;
    const provider = report.provider || {};
    const count = value => Number.isFinite(Number(value)) ? Number(value).toLocaleString() : '0';
    const ratio = Number(report.satisfaction_rate);
    const satisfaction = Number.isFinite(ratio) ? Math.max(0, Math.min(100, ratio <= 1 ? ratio * 100 : ratio)) : 0;
    const faqs = Array.isArray(report.faqs) ? report.faqs : [];
    const unanswered = Array.isArray(report.unanswered_questions) ? report.unanswered_questions : [];
    const knowledge = Array.isArray(report.knowledge_items) ? report.knowledge_items : [];
    const questions = (items, empty) => items.length
        ? `<ul class="ai-question-list">${items.map(item => `<li><span>${esc(item.question || '')}</span><strong>${count(item.count)}</strong></li>`).join('')}</ul>`
        : `<p class="muted">${empty}</p>`;
    host.innerHTML = `<div class="ai-admin-summary">
        <div class="card ai-provider-card"><div class="eyebrow">AI SERVICE</div><h2>${esc(provider.name || 'Assistant')}</h2><p>${provider.configured ? 'Configured' : 'Not configured'}</p><small>Last sync: ${esc(report.last_sync || 'Not available')}</small><small>${esc(report.knowledge_status || '')}</small><button type="button" class="gold" id="aiRefresh">Refresh AI data</button></div>
        <div class="ai-metrics">${[['Queries', count(report.queries)], ['Answered', count(report.answered)], ['Unanswered', count(report.unanswered)], ['Positive feedback', count(report.positive_feedback)], ['Negative feedback', count(report.negative_feedback)], ['Satisfaction', Math.round(satisfaction) + '%']].map(([label, value]) => `<div class="card ai-metric"><span>${label}</span><strong>${value}</strong></div>`).join('')}</div>
    </div>
    <div class="ai-admin-lists">
        <section class="card"><h3>Frequent questions</h3>${questions(faqs, 'No frequent questions yet.')}</section>
        <section class="card"><h3>Unanswered questions</h3>${questions(unanswered, 'No unanswered questions.')}</section>
    </div>
    <section class="card ai-knowledge-section"><div class="ai-section-heading"><div><div class="eyebrow">SOURCE-BASED ANSWERS</div><h3>Knowledge library</h3></div><span class="muted">${knowledge.length} items</span></div>
        <form class="ai-knowledge-form" data-ai-knowledge-form>
            <input type="hidden" name="id">
            <label>Title<input name="title" maxlength="120" required></label>
            <label>Content<textarea name="content" rows="4" maxlength="3000" required></textarea></label>
            <label>Source URL<input name="source_url" type="text" maxlength="1000" placeholder="https://… or /events" required></label>
            <button type="submit" class="gold">Add knowledge item</button>
        </form>
        <div class="ai-knowledge-list">${knowledge.length ? knowledge.map(item => `<article class="ai-knowledge-item"><form data-ai-knowledge-form>
            <input type="hidden" name="id" value="${esc(item.id)}">
            <label>Title<input name="title" maxlength="120" required value="${esc(item.title || '')}"></label>
            <label>Content<textarea name="content" rows="4" maxlength="3000" required>${esc(item.content || '')}</textarea></label>
            <label>Source URL<input name="source_url" type="text" maxlength="1000" value="${esc(item.source_url || '')}" placeholder="https://… or /events" required></label>
            <div class="actions"><button type="submit" class="gold">Save changes</button><button type="button" data-ai-delete="${esc(item.id)}">Delete</button></div>
        </form></article>`).join('') : '<p class="muted">No knowledge items yet.</p>'}</div>
    </section>
    <section class="card ai-announcement-card"><h3>Include an announcement</h3><p class="muted">Add a published announcement to the assistant’s source material using its announcement ID.</p><form data-ai-announcement-form><label>Announcement ID<input name="announcement_id" required maxlength="160"></label><button type="submit" class="gold">Include announcement</button></form></section>`;
    $('#aiRefresh').onclick = () => postAssistantAdmin({ action: 'refresh' }, 'AI information refreshed.');
    $$('[data-ai-knowledge-form]', host).forEach(form => form.onsubmit = event => {
        event.preventDefault();
        const values = new FormData(form);
        const payload = {
            action: 'save_knowledge',
            title: values.get('title'),
            content: values.get('content'),
            source_url: values.get('source_url')
        };
        if (values.get('id'))
            payload.id = values.get('id');
        postAssistantAdmin(payload, 'Knowledge item saved.');
    });
    $$('[data-ai-delete]', host).forEach(button => button.onclick = () =>
        postAssistantAdmin({ action: 'delete_knowledge', id: button.dataset.aiDelete }, 'Knowledge item deleted.'));
    const announcementForm = $('[data-ai-announcement-form]', host);
    announcementForm.onsubmit = event => {
        event.preventDefault();
        postAssistantAdmin({
            action: 'include_announcement',
            announcement_id: new FormData(announcementForm).get('announcement_id')
        }, 'Announcement included.');
    };
}
async function loadAssistantAdmin() {
    const host = $('#adminAssistantHost');
    if (!host || me.user?.role !== 'admin')
        return;
    const loadId = ++assistantAdminLoadId;
    host.textContent = 'Loading AI management…';
    try {
        const report = await api('admin/assistant');
        if (loadId === assistantAdminLoadId && me.user?.role === 'admin')
            renderAssistantAdmin(report);
    }
    catch {
        if (loadId === assistantAdminLoadId)
            host.textContent = 'AI management data is unavailable right now. Please try again.';
    }
}
async function postAssistantAdmin(payload, successMessage) {
    if (me.user?.role !== 'admin')
        return;
    try {
        await api('admin/assistant', payload);
        toast(successMessage);
        await loadAssistantAdmin();
    }
    catch {
        toast('AI management action could not be completed. Please try again.');
    }
}
let pendingEvent = '';
async function route() {
    const seq = ++renderId;
    cleanup();
    cleanup = () => { };
    if (!data.festival)
        return;
    let [p, id] = location.hash.slice(1).split('/');
    p = p || 'home';
    if (p === 'main')
        return;
    if (p === 'register' && id)
        pendingEvent = id;
    if (['events', 'event', 'schedule', 'council', 'register', 'passport', 'staff', 'updates', 'home', 'admin', 'campus'].includes(p)) {
        try {
            data = await api('data');
        }
        catch (e) {
            toast(e.message);
        }
    }
    if (true) {
        try {
            me = await api('me');
        }
        catch (e) {
            toast(e.message);
        }
    }
    if (['history', 'academics'].includes(p) && !academic) {
        try {
            academic = await api('academic');
        }
        catch (e) {
            toast(e.message);
        }
    }
    if (seq !== renderId)
        return;
    const owner = me.user ? String(me.user.id) : 'anonymous';
    if (chatOwner !== null && chatOwner !== owner)
        resetChat(true);
    chatOwner = owner;
    let html = '';
    switch (p) {
        case 'history':
            html = historyPage();
            break;
        case 'academics':
            if (!academic)
                academic = await api('academic');
            html = academicPage();
            break;
        case 'staff':
            html = staffPage();
            break;
        case 'updates':
            html = notifications();
            break;
        case 'home':
            html = home();
            break;
        case 'about':
            html = about();
            break;
        case 'events':
            html = eventList();
            break;
        case 'event':
            html = eventDetail(id);
            break;
        case 'arena':
            html = arena();
            break;
        case 'game': {
            const g = gameInfo.find(g => g[0] === id);
            html = g ? page(g[1], g[3], `<div class="card game-stage" id="gameStage"></div><div class="actions">${link('#arena', '← Back to arena')}</div>`, 'TECH ARENA / ' + g[0]) : page('Game not found', 'Return to the arena.', link('#arena', 'Arena'));
            break;
        }
        case 'campus':
            html = campusPage();
            break;
        case 'recover':
            html = recoveryPage(id);
            break;
        case 'access':
            html = accessPage(id);
            break;
        case 'schedule':
            html = page('Festival programme.', 'Published event dates · All times IST', `${notice}${scheduleRows()}`);
            break;
        case 'register':
            html = registration(id || pendingEvent);
            break;
        case 'login':
        case 'signup':
            html = auth(p);
            break;
        case 'passport':
            html = passport();
            break;
        case 'admin':
            html = admin();
            break;
        case 'presentation':
            html = presentation();
            break;
        case 'council':
            html = council();
            break;
        default: html = page('Lost in the core?', 'This page does not exist.', link('#home', 'Back to home', 'gold'));
    }
    main.innerHTML = html;
    main.classList.remove("page-enter");
    void main.offsetWidth;
    main.classList.add("page-enter");
    let pageTitle = (p === 'home' ? 'TECHITHON’27' : p.charAt(0).toUpperCase() + p.slice(1) + ' | TECHITHON’27') + ' — Atharva University';
    let pageDesc = 'Explore Atharva University\'s technical festival. Events, games, campus and participant passport.';
    if (p === 'event' && id) {
        const ev = data.events.find(e => e.id === id);
        if (ev) {
            pageTitle = ev.name + ' | TECHITHON’27 — Atharva University';
            pageDesc = ev.description || pageDesc;
        }
    }
    document.title = pageTitle;
    const metaDesc = $('meta[name="description"]');
    if (metaDesc)
        metaDesc.setAttribute('content', pageDesc);
    $$('#navlinks a').forEach(a => a.classList.toggle('active', a.hash === '#' + p));
    const navCta = $('.nav-cta');
    if (navCta) {
        navCta.href = me.user?.role === 'admin' ? '#admin' : me.user?.role === 'council' ? '#staff' : me.registrations.length ? '#passport' : '#register';
        navCta.textContent = me.user?.role === 'admin' ? 'Admin console ↗' : me.user?.role === 'council' ? 'Workspace ↗' : me.registrations.length ? 'My passes ↗' : 'Register ↗';
    }
    const account = $('#accountNav');
    if (account) {
        account.innerHTML = me.user ? `<a class="account-link" href="${me.user.role === 'admin' ? '#admin' : me.user.role === 'council' ? '#staff' : '#passport'}">${me.user.role === 'admin' ? 'Admin' : me.user.role === 'council' ? 'Council' : 'Participant'}</a><button type="button" data-signout class="outline">Sign out</button>` : link('#login', 'Login');
    }
    $('#navlinks').classList.remove('open');
    $('#menu').setAttribute('aria-expanded', 'false');
    window.scrollTo({ top: 0, behavior: 'instant' });
    bindPage(p, id);
    bindUpgrade(p);
    bindCampus();
    if (typeof bindRBAC === 'function')
        bindRBAC(p);
    if (typeof bindAccess === 'function')
        bindAccess(p, id);
    if (typeof bindOfficialUpdates === 'function')
        bindOfficialUpdates(p);
}
async function signOut() {
    const buttons = $$('#logout,[data-signout]');
    buttons.forEach(b => b.disabled = true);
    try {
        await api('logout', {});
        me = await api('me');
        if (me.user)
            throw Error('Session remains active. Please retry.');
        pendingEvent = '';
        resetChat(true);
        if (location.hash === '#login')
            await route();
        else
            location.hash = 'login';
        toast('Signed out successfully.');
    }
    catch (e) {
        toast('Sign-out failed: ' + e.message);
    }
    finally {
        buttons.forEach(b => b.disabled = false);
    }
}
function bindPage(p, id) {
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches && matchMedia("(pointer:fine)").matches) {
        $$(".event-card", main).forEach(c => { c.onpointermove = e => { let r = c.getBoundingClientRect(); c.style.setProperty("--rx", ((e.clientY - r.top) / r.height - .5) * -7 + "deg"); c.style.setProperty("--ry", ((e.clientX - r.left) / r.width - .5) * 7 + "deg"); c.style.setProperty("--px", (e.clientX - r.left) + "px"); c.style.setProperty("--py", (e.clientY - r.top) + "px"); }; c.onpointerleave = () => { c.style.setProperty("--rx", "0deg"); c.style.setProperty("--ry", "0deg"); }; });
    }
    const obs = new IntersectionObserver(entries => entries.forEach(e => {
        if (e.isIntersecting) {
            e.target.classList.add('seen');
            obs.unobserve(e.target);
        }
    }), { threshold: .08 });
    $$('.reveal', main).forEach(e => obs.observe(e));
    let oldCleanup = cleanup;
    cleanup = () => { obs.disconnect(); oldCleanup(); };
    enhancePage(p);
    if (p === 'home') {
        const stop = energyCore($('#energy'));
        const prev = cleanup;
        cleanup = () => { prev(); stop(); };
    }
    $$('[data-venue]', main).forEach(b => b.onclick = () => { const v = data.venues[+b.dataset.venue]; $$('[data-venue]', main).forEach(x => x.classList.toggle('active', x === b)); $('#venueInfo').textContent = v.name + ' — ' + v.detail + '. See the event desk for exact room directions.'; });
    if (p === 'events') {
        let cat = 'All';
        const filter = () => {
            let q = $('#eventSearch').value.toLowerCase().trim();
            let n = 0;
            $$('#eventGrid .card').forEach(c => {
                c.hidden = !(c.dataset.name.includes(q) && (cat === 'All' || c.dataset.cat === cat));
                if (!c.hidden)
                    n++;
            });
            $('#emptyEvents').hidden = !!n;
        };
        $('#eventSearch').oninput = filter;
        $$('[data-filter]').forEach(b => b.onclick = () => { cat = b.dataset.filter; $$('[data-filter]').forEach(x => x.classList.toggle('active', x === b)); filter(); });
    }
    const f = $('#authForm');
    if (f) {
        const toggle = f.querySelector('[data-password-toggle]'), password = f.elements.password;
        toggle.onclick = () => { const show = password.type === 'password'; password.type = show ? 'text' : 'password'; toggle.textContent = show ? 'Hide' : 'Show'; toggle.setAttribute('aria-pressed', String(show)); };
    }
    if (f)
        f.onsubmit = async (e) => {
            e.preventDefault();
            let b = f.querySelector('button[type=submit]');
            const originalText = b.innerHTML;
            b.disabled = true;
            b.textContent = 'Please wait…';
            f.setAttribute('aria-busy', 'true');
            f.querySelector('.error').textContent = '';
            try {
                const result = await api(f.dataset.mode, { ...Object.fromEntries(new FormData(f)) });
                me = await api('me');
                if (!me.user)
                    throw Error('Login completed but the session cookie was not saved. Allow cookies for this local website and use the same server address.');
                toast('Signed in successfully.');
                location.hash = me.user.role === 'admin' ? 'admin' : me.user.role === 'council' ? 'staff' : pendingEvent ? 'register/' + pendingEvent : 'passport';
            }
            catch (err) {
                f.querySelector('.error').textContent = err.message;
            }
            finally {
                b.disabled = false;
                b.innerHTML = originalText;
                f.removeAttribute('aria-busy');
            }
        };
    const reg = $('#registrationForm');
    if (reg) {
        let current = 0;
        const event = () => data.events.find(e => e.id === $('#regEvent').value);
        const upd = () => { const ev = event(); $('#teamHint').textContent = ev.team === 1 ? 'Individual event.' : `Team of up to ${ev.team}, including you.`; $('#teamFields').hidden = ev.team === 1; $$('#teamFields input,#teamFields textarea').forEach(x => x.disabled = ev.team === 1); };
        function show(n) {
            current = n;
            $$('[data-reg-step]', reg).forEach((el, i) => el.hidden = i !== n);
            $$('.reg-progress span').forEach((el, i) => el.classList.toggle('active', i <= n));
            $('#regBack').hidden = n === 0;
            $('#regNext').hidden = n === 2;
            $('#regSubmit').hidden = n !== 2;
            reg.querySelector('.error').textContent = '';
            if (n === 2) {
                const d = Object.fromEntries(new FormData(reg));
                $('#regReview').innerHTML = `<strong>${esc(event().name)}</strong><br>${esc(me.user.name)} · ${esc(me.user.college)}<br>${esc(d.team || 'Individual')}<br>${esc(d.members || 'No additional members').replaceAll('\n', '<br>')}<br>${esc(eventDate(event()))} · ${esc(eventTime(event()))} · ${esc(event().venue)}<br>${esc(event().fee)}`;
            }
        }
        $('#regEvent').onchange = upd;
        upd();
        $('#regBack').onclick = () => show(Math.max(0, current - 1));
        $('#regNext').onclick = () => {
            if (current === 1) {
                const d = Object.fromEntries(new FormData(reg)), members = (d.members || '').split('\n').filter(x => x.trim());
                if (members.length > event().team - 1) {
                    reg.querySelector('.error').textContent = `Maximum ${event().team} participants including you.`;
                    return;
                }
                if (members.length && !d.team?.trim()) {
                    reg.querySelector('.error').textContent = 'Enter a team name.';
                    return;
                }
            }
            show(Math.min(2, current + 1));
        };
        reg.onsubmit = async (e) => {
            e.preventDefault();
            if (current !== 2)
                return;
            let b = $('#regSubmit');
            b.disabled = true;
            try {
                const r = await api('register', Object.fromEntries(new FormData(reg)));
                pendingEvent = '';
                me = await api('me');
                toast(r.message);
                sessionStorage.setItem('tech-celebrate', '1');
                location.hash = 'passport';
            }
            catch (err) {
                reg.querySelector('.error').textContent = err.message;
            }
            finally {
                b.disabled = false;
            }
        };
        show(0);
    }
    $$('#logout,[data-signout]').forEach(b => b.onclick = signOut);
    $$('[data-cancel]').forEach(b => b.onclick = async () => {
        if (!confirm('Cancel this registration?'))
            return;
        try {
            await api('cancel', { id: b.dataset.cancel });
            route();
        }
        catch (e) {
            toast(e.message);
        }
    });
    $$('[data-pass]').forEach(b => b.onclick = () => {
        const r = me.registrations.find(r => r.id === b.dataset.pass), w = window.open('', '_blank');
        if (!w) {
            toast('Allow pop-ups to print your pass.');
            return;
        }
        w.document.write(`<html><head><title>Festival pass</title></head><body style="font-family:system-ui;padding:40px"><h1>TECHITHON’27 / PARTICIPANT PASS</h1><h2>${esc(me.user.name)}</h2><p>Event: ${esc(data.events.find(e => e.id === r.event_id)?.name || data.archived_events?.find(e => e.id === r.event_id)?.name || r.event_id)}</p><p>Registration ID: ${esc(r.id)}</p><p>Start: ${esc(data.events.find(e => e.id === r.event_id)?.time || 'Not published')} · ${esc(data.events.find(e => e.id === r.event_id)?.venue || 'See organiser')}</p><p>${esc(data.events.find(e => e.id === r.event_id)?.date || "Historical entry — date not confirmed")} · Entry subject to organiser approval.</p><button onclick="window.print()">Print / Save PDF</button></body></html>`);
        w.document.close();
        api("pass", { id: r.id }).then(d => {
            if (d.qr) {
                const img = w.document.createElement("img");
                img.src = d.qr;
                img.alt = "Registration QR code";
                img.width = 180;
                w.document.body.insertBefore(img, w.document.querySelector("button"));
            }
        }).catch(() => { });
    });
    if (p === 'arena')
        api('leaderboard').then(d => {
            const lb = $('#leaderboard');
            if (lb)
                lb.innerHTML = d.leaders.length ? `<table><thead><tr><th>Rank</th><th>Player</th><th>XP</th></tr></thead><tbody>${d.leaders.map((l, i) => `<tr><td>${i + 1}</td><td>${esc(l.name)}</td><td>${l.xp}</td></tr>`).join('')}</tbody></table>` : 'No scores yet. Be the first to play!';
        }).catch(e => toast(e.message));
    if (p === 'game' && $('#gameStage')) {
        let prev = cleanup, stop = window.startGame(id, $('#gameStage'));
        cleanup = () => { prev(); stop?.(); };
    }
    if ($('#adminForm')) {
        $$('[data-admin-tab]').forEach(tab => {
            tab.onclick = () => {
            const target = tab.dataset.adminTab;
            $$('[data-admin-tab]').forEach(t => {
                const on = t === tab;
                t.classList.toggle('active', on);
                t.setAttribute('aria-selected', String(on));
            });
            $$('[data-admin-panel]').forEach(panel => panel.hidden = panel.dataset.adminPanel !== target);
            if (target === 'assistant')
                loadAssistantAdmin();
            };
            tab.onkeydown = event => {
                if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key))
                    return;
                event.preventDefault();
                const tabs = $$('[data-admin-tab]');
                const index = tabs.indexOf(tab);
                const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 :
                    (index + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
                tabs[next].focus();
                tabs[next].click();
            };
        });
        $('#adminForm').onsubmit = async (e) => {
            e.preventDefault();
            const form = e.currentTarget, btn = $('button', form);
            if (btn)
                btn.disabled = true;
            $('#adminResults').innerHTML = '<div class="card"><p>Loading dashboard…</p></div>';
            try {
                const d = await api('admin', Object.fromEntries(new FormData(form)));
                $('#adminResults').innerHTML = `<div class="card"><h3>${d.registrations.length} registrations</h3>${d.registrations.length ? `<div class="admin-filter-bar"><label>Search<input id="adminRegSearch" placeholder="Name, email, pass ID…"></label><label>Event<select id="adminRegEvent"><option value="all">All events</option>${d.events.map(ev => `<option value="${esc(ev.id)}">${esc(ev.name)}</option>`).join('')}</select></label><label>Status<select id="adminRegStatus"><option value="all">All statuses</option><option value="confirmed">confirmed</option><option value="pending">pending</option><option value="rejected">rejected</option></select></label></div><button id="csv">Export CSV</button><table><thead><tr>${['ID', 'Name', 'Email', 'Phone', 'College', 'Event', 'Team', 'Members', 'Created', 'Status', 'Check-in'].map(k => `<th>${k}</th>`).join('')}</tr></thead><tbody>${d.registrations.map(r => `<tr data-reg-event="${esc(r.event_id)}" data-reg-status="${esc(r.registration_status || 'confirmed')}">${['id', 'name', 'email', 'phone', 'college', 'event_id', 'team', 'members', 'created'].map(k => `<td>${esc(r[k])}</td>`).join('')}<td><select aria-label="Registration status" data-admin-status="${esc(r.id)}">${['confirmed', 'pending', 'rejected'].map(x => `<option ${x === r.registration_status ? 'selected' : ''}>${x}</option>`).join('')}</select></td><td><button data-checkin="${esc(r.id)}" data-state="${r.checked_in}">${r.checked_in ? 'Undo' : 'Check in'}</button></td></tr>`).join('')}</tbody></table>` : '<p class="muted">No event registrations yet.</p>'}</div>`;
                const filterRegs = () => { const q = ($('#adminRegSearch')?.value || '').toLowerCase(), ev = $('#adminRegEvent')?.value || 'all', st = $('#adminRegStatus')?.value || 'all'; $$('#adminResults tbody tr').forEach(tr => tr.hidden = (ev !== 'all' && tr.dataset.regEvent !== ev) || (st !== 'all' && tr.dataset.regStatus !== st) || !tr.textContent.toLowerCase().includes(q)); };
                if ($('#adminRegSearch'))
                    $('#adminRegSearch').oninput = filterRegs;
                if ($('#adminRegEvent'))
                    $('#adminRegEvent').onchange = filterRegs;
                if ($('#adminRegStatus'))
                    $('#adminRegStatus').onchange = filterRegs;
                $$('[data-checkin]').forEach(b => b.onclick = async () => {
                    b.disabled = true;
                    try {
                        await api('admin/checkin', { key: form.elements.key.value, id: b.dataset.checkin, checked_in: b.dataset.state === '0' });
                        b.dataset.state = b.dataset.state === '0' ? '1' : '0';
                        b.textContent = b.dataset.state === '1' ? 'Undo' : 'Check in';
                        toast('Check-in updated.');
                    }
                    catch (err) {
                        toast(err.message);
                    }
                    finally {
                        b.disabled = false;
                    }
                });
                if (typeof bindStatuses === 'function')
                    bindStatuses($('#adminResults'), 'admin');
                renderEditor(d, form.elements.key.value);
                councilAdmin($('#adminCommsHost') || $('#eventEditor'), form.elements.key.value);
                const csv = $('#csv');
                if (csv)
                    csv.onclick = () => { const keys = ['id', 'name', 'email', 'phone', 'college', 'event_id', 'team', 'members', 'created']; const quote = v => '"' + String(v ?? '').replace(/^[=+\-@\t\r]/, "'$&").replaceAll('"', '""') + '"'; const blob = new Blob([keys.join(',') + '\n' + d.registrations.map(r => keys.map(k => quote(r[k])).join(',')).join('\n')], { type: 'text/csv' }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'techithon-registrations.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
            }
            catch (err) {
                form.querySelector('.error').textContent = err.message;
            }
            finally {
                if (btn)
                    btn.disabled = false;
            }
        };
    }
}
function energyCore(canvas) {
    const ctx = canvas.getContext('2d');
    let frame, angle = 0, mx = 0, my = 0, tx = 0, ty = 0, last = 0;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const points = Array.from({ length: 380 }, (_, i) => { let y = 1 - 2 * (i + .5) / 380, r = Math.sqrt(1 - y * y), a = i * 2.399963; return [r * Math.cos(a), y, r * Math.sin(a)]; });
    const stars = Array.from({ length: 70 }, (_, i) => [Math.sin(i * 94.7) * .5 + .5, Math.cos(i * 41.3) * .5 + .5, i % 5 === 0 ? 1.5 : .7]);
    function draw(t = performance.now()) {
        let dt = Math.min(50, t - (last || t));
        last = t;
        const smooth = 1 - Math.exp(-dt / 115);
        mx += (tx - mx) * smooth;
        my += (ty - my) * smooth;
        let w = canvas.clientWidth, h = canvas.clientHeight, d = Math.min(devicePixelRatio || 1, 2);
        if (canvas.width !== Math.round(w * d) || canvas.height !== Math.round(h * d)) {
            canvas.width = Math.round(w * d);
            canvas.height = Math.round(h * d);
        }
        ctx.setTransform(d, 0, 0, d, 0, 0);
        ctx.clearRect(0, 0, w, h);
        if (!w || !h)
            return;
        let cx = w / 2, cy = h / 2, r = w * .24;
        let gl = ctx.createRadialGradient(cx, cy, 0, cx, cy, w * .49);
        gl.addColorStop(0, '#e7c77d28');
        gl.addColorStop(.45, '#7e293b20');
        gl.addColorStop(1, '#00000000');
        ctx.fillStyle = gl;
        ctx.fillRect(0, 0, w, h);
        stars.forEach(([x, y, s]) => { ctx.fillStyle = '#e7c77d66'; ctx.beginPath(); ctx.arc(x * w, y * h, s, 0, Math.PI * 2); ctx.fill(); });
        for (let j = 0; j < 4; j++) {
            ctx.save();
            ctx.translate(cx, cy);
            ctx.rotate(angle * .3 + j * Math.PI / 4 + mx * .12);
            ctx.strokeStyle = j === 1 ? '#e7c77d99' : '#e7c77d38';
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.ellipse(0, 0, r * (1.48 + j * .16), r * (.38 + j * .035), 0, 0, Math.PI * 2);
            ctx.stroke();
            let a = angle * (j + 1) * .8 + j;
            ctx.fillStyle = '#ffe2a0';
            ctx.shadowColor = '#e7c77d';
            ctx.shadowBlur = 12;
            ctx.beginPath();
            ctx.arc(Math.cos(a) * r * (1.48 + j * .16), Math.sin(a) * r * (.38 + j * .035), 2.5, 0, Math.PI * 2);
            ctx.fill();
            ctx.restore();
        }
        let rotated = points.map(([x, y, z]) => { let a = angle + mx * .8, b = my * .65; let xx = x * Math.cos(a) - z * Math.sin(a), zz = x * Math.sin(a) + z * Math.cos(a); return [xx, y * Math.cos(b) - zz * Math.sin(b), y * Math.sin(b) + zz * Math.cos(b)]; }).sort((a, b) => a[2] - b[2]);
        rotated.forEach(([x, y, z]) => { let k = 2.8 / (3 - z), px = cx + x * r * k, py = cy + y * r * k; ctx.fillStyle = z > 0 ? `rgba(255,218,144,${.45 + z * .5})` : 'rgba(171,113,75,.28)'; ctx.beginPath(); ctx.arc(px, py, (1.2 + Math.max(z, 0) * 1.6) * k, 0, Math.PI * 2); ctx.fill(); });
        if (!reduced) {
            angle += dt * .00048;
            frame = requestAnimationFrame(draw);
        }
    }
    canvas.onpointermove = e => {
        let b = canvas.getBoundingClientRect();
        tx = (e.clientX - b.left) / b.width - .5;
        ty = (e.clientY - b.top) / b.height - .5;
        if (reduced) {
            mx = tx;
            my = ty;
            draw();
        }
    };
    canvas.onpointerleave = () => { tx = ty = 0; };
    draw();
    const resize = () => {
        if (reduced)
            draw();
    };
    window.addEventListener('resize', resize);
    return () => { cancelAnimationFrame(frame); window.removeEventListener('resize', resize); };
}
async function saveScore(game, score) {
    score = Math.max(0, Math.min(500, Math.round(score)));
    try {
        await api('score', { game, score });
        toast('Personal best saved · ' + score + ' XP');
    }
    catch (e) {
        toast(e.message === 'Sign in first.' ? 'Score: ' + score + ' XP — sign in to save it.' : e.message);
    }
}
function closeIntro() { const el = $('#intro'); el.classList.add('done'); el.inert = true; sessionStorage.setItem('tech-intro', '1'); }
$('#skipIntro').onclick = closeIntro;
if (sessionStorage.getItem('tech-intro') || matchMedia('(prefers-reduced-motion: reduce)').matches)
    closeIntro();
else
    setTimeout(closeIntro, 2900);
$('#menu').onclick = () => { let v = $('#navlinks').classList.toggle('open'); $('#menu').setAttribute('aria-expanded', String(v)); };
let chatOpen = false, chatCloseTimer, chatFrame;
function toggleChat(show) {
    const panel = $('#chat'), trigger = $('#chatToggle');
    chatOpen = show;
    clearTimeout(chatCloseTimer);
    cancelAnimationFrame(chatFrame);
    trigger.setAttribute('aria-expanded', String(show));
    if (show) {
        panel.hidden = false;
        panel.inert = false;
        panel.setAttribute('aria-hidden', 'false');
        void panel.offsetWidth;
        chatFrame = requestAnimationFrame(() => {
            if (chatOpen)
                panel.classList.add('is-open');
            if (chatOpen)
                $('#chatInput').focus({ preventScroll: true });
        });
    }
    else {
        panel.classList.remove('is-open');
        panel.inert = true;
        panel.setAttribute('aria-hidden', 'true');
        trigger.focus({ preventScroll: true });
        chatCloseTimer = setTimeout(() => {
            if (!chatOpen)
                panel.hidden = true;
        }, matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 300);
    }
}
$('#chatToggle').onclick = () => toggleChat(!chatOpen);
$('#chatClose').onclick = () => toggleChat(false);
document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && chatOpen)
        toggleChat(false);
});
let chatTopic = '';
let chatBusy = false;
let chatHistory = [];
let chatRequestId = 0;
let chatSession = 0;
let chatOwner = null;
let chatAbortController = null;
let chatActiveTurn = null;
const chatLog = $('#chatLog');
const chatWelcome = chatLog.firstElementChild ? chatLog.firstElementChild.cloneNode(true) : null;

function safeChatUrl(value) {
    try {
        const url = new URL(String(value), location.origin);
        return url.protocol === 'http:' || url.protocol === 'https:' ? url : null;
    }
    catch {
        return null;
    }
}
function appendChatInline(parent, text) {
    const pattern = /(\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|__([^_]+)__|`([^`]+)`|\*([^*]+)\*|_([^_]+)_)/g;
    let offset = 0, match;
    while ((match = pattern.exec(text))) {
        if (match.index > offset)
            parent.append(document.createTextNode(text.slice(offset, match.index)));
        if (match[2] !== undefined) {
            const url = safeChatUrl(match[3].trim());
            if (url) {
                const anchor = document.createElement('a');
                anchor.href = url.href;
                anchor.target = '_blank';
                anchor.rel = 'noopener noreferrer';
                anchor.textContent = match[2];
                parent.append(anchor);
            }
            else
                parent.append(document.createTextNode(match[0]));
        }
        else {
            const tag = match[4] !== undefined || match[5] !== undefined ? 'strong' :
                match[6] !== undefined ? 'code' : 'em';
            const node = document.createElement(tag);
            node.textContent = match[4] || match[5] || match[6] || match[7] || match[8];
            parent.append(node);
        }
        offset = pattern.lastIndex;
    }
    if (offset < text.length)
        parent.append(document.createTextNode(text.slice(offset)));
}
function renderSafeChatMarkdown(container, markdown) {
    container.replaceChildren();
    const lines = String(markdown ?? '').split(/\r?\n/);
    for (let i = 0; i < lines.length;) {
        const line = lines[i];
        if (!line.trim()) {
            i++;
            continue;
        }
        const heading = line.match(/^(#{1,3})\s+(.+)$/);
        if (heading) {
            const node = document.createElement('h' + Math.min(4, heading[1].length + 1));
            appendChatInline(node, heading[2]);
            container.append(node);
            i++;
            continue;
        }
        const unordered = line.match(/^\s*[-*]\s+(.+)$/);
        const ordered = line.match(/^\s*\d+[.)]\s+(.+)$/);
        if (unordered || ordered) {
            const list = document.createElement(unordered ? 'ul' : 'ol');
            while (i < lines.length) {
                const item = lines[i].match(unordered ? /^\s*[-*]\s+(.+)$/ : /^\s*\d+[.)]\s+(.+)$/);
                if (!item)
                    break;
                const li = document.createElement('li');
                appendChatInline(li, item[1]);
                list.append(li);
                i++;
            }
            container.append(list);
            continue;
        }
        const paragraph = document.createElement('p');
        const parts = [];
        while (i < lines.length && lines[i].trim() &&
            !/^(#{1,3})\s+/.test(lines[i]) &&
            !/^\s*[-*]\s+/.test(lines[i]) &&
            !/^\s*\d+[.)]\s+/.test(lines[i])) {
            parts.push(lines[i++]);
        }
        appendChatInline(paragraph, parts.join(' '));
        container.append(paragraph);
    }
}
async function revealChatMarkdown(container, answer, signal) {
    const text = String(answer ?? '');
    const parts = text.match(/\S+\s*/g) || [];
    if (signal?.aborted)
        return;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches || parts.length < 2) {
        renderSafeChatMarkdown(container, text);
        return;
    }
    const delay = Math.min(24, 1800 / parts.length);
    let visible = '';
    for (const part of parts) {
        if (signal?.aborted)
            return;
        visible += part;
        renderSafeChatMarkdown(container, visible);
        chatLog.scrollTop = chatLog.scrollHeight;
        await new Promise(resolve => setTimeout(resolve, delay));
    }
}
function revealChatAnswer(answer) {
    const top = answer.getBoundingClientRect().top - chatLog.getBoundingClientRect().top;
    chatLog.scrollTo({
        top: Math.max(0, chatLog.scrollTop + top - 12),
        behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
    });
}
function makeChatButton(label, className) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'chat-action ' + className;
    button.textContent = label;
    return button;
}
function makeChatTurn(question, historyBefore, topicBefore) {
    const turn = document.createElement('article');
    turn.className = 'chat-turn chat-assistant-turn';
    turn._question = question;
    turn._historyBefore = historyBefore;
    turn._topicBefore = topicBefore;
    const role = document.createElement('strong');
    role.className = 'chat-role';
    role.textContent = 'TECH GUIDE';
    const bubble = document.createElement('div');
    bubble.className = 'chat-bubble chat-answer';
    const body = document.createElement('div');
    body.className = 'chat-answer-body';
    body.setAttribute('aria-live', 'off');
    bubble.append(body);
    const pending = document.createElement('span');
    pending.className = 'chat-pending';
    pending.textContent = 'Thinking through your question…';
    bubble.append(pending);
    const meta = document.createElement('small');
    meta.className = 'chat-source-meta chat-response-meta';
    const sources = document.createElement('div');
    sources.className = 'chat-sources';
    const actions = document.createElement('div');
    actions.className = 'chat-actions';
    const copy = makeChatButton('Copy', 'chat-copy');
    const regenerate = makeChatButton('Regenerate', 'chat-regenerate');
    const up = makeChatButton('👍', 'chat-feedback');
    up.setAttribute('aria-label', 'This answer was helpful');
    up.setAttribute('aria-pressed', 'false');
    const down = makeChatButton('👎', 'chat-feedback');
    down.setAttribute('aria-label', 'This answer was not helpful');
    down.setAttribute('aria-pressed', 'false');
    copy.disabled = true;
    up.disabled = true;
    down.disabled = true;
    copy.onclick = async () => {
        if (!turn._answer)
            return;
        try {
            if (navigator.clipboard && navigator.clipboard.writeText)
                await navigator.clipboard.writeText(turn._answer);
            else {
                const field = document.createElement('textarea');
                field.value = turn._answer;
                field.style.position = 'fixed';
                field.style.opacity = '0';
                document.body.append(field);
                field.select();
                if (!document.execCommand('copy'))
                    throw Error('Copy is unavailable in this browser.');
                field.remove();
            }
            toast('Answer copied.');
        }
        catch {
            toast('Could not copy this answer.');
        }
    };
    regenerate.onclick = () => ask(turn._question, {
        historyBefore: turn._historyBefore,
        topicBefore: turn._topicBefore,
        turn
    });
    const sendFeedback = async rating => {
        if (!turn._answerId)
            return;
        up.disabled = down.disabled = true;
        try {
            await api('assistant/feedback', { answer_id: turn._answerId, rating });
            up.setAttribute('aria-pressed', String(rating === 1));
            down.setAttribute('aria-pressed', String(rating === -1));
            toast('Thanks for your feedback.');
        }
        catch (error) {
            toast('Feedback could not be sent. Please try again.');
        }
        finally {
            up.disabled = down.disabled = false;
        }
    };
    up.onclick = () => sendFeedback(1);
    down.onclick = () => sendFeedback(-1);
    actions.append(copy, regenerate, up, down);
    turn.append(role, bubble, meta, sources, actions);
    return turn;
}
function addChatSource(container, source) {
    const url = safeChatUrl(source && source.url);
    if (!url)
        return;
    const row = document.createElement('small');
    row.className = 'chat-source-meta';
    const anchor = document.createElement('a');
    anchor.href = url.href;
    anchor.target = '_blank';
    anchor.rel = 'noopener noreferrer';
    anchor.textContent = url.hostname + url.pathname + url.hash;
    row.append(anchor, ' · ' + String(source.state || 'Source') + ' · ' +
        (source.fetched_at ? new Date(source.fetched_at).toLocaleString() : 'Review date unavailable'));
    container.append(row);
}
async function ask(question, options = {}) {
    const q = String(question || '').trim();
    if (!q || chatBusy)
        return;
    chatBusy = true;
    const requestId = ++chatRequestId;
    const session = chatSession;
    chatAbortController = new AbortController();
    const signal = chatAbortController.signal;
    const send = $('#chatForm [type="submit"]');
    $('#chatStop').hidden = false;
    send.disabled = true;
    const historyBefore = (options.historyBefore || chatHistory).map(item => ({ role: item.role, content: item.content }));
    const topicBefore = options.topicBefore === undefined ? chatTopic : options.topicBefore;
    let turn = options.turn;
    if (!turn) {
        const userTurn = document.createElement('article');
        userTurn.className = 'chat-turn chat-user-turn';
        const userRole = document.createElement('strong');
        userRole.className = 'chat-role';
        userRole.textContent = 'YOU';
        const userBubble = document.createElement('p');
        userBubble.className = 'chat-bubble chat-user-bubble';
        userBubble.textContent = q;
        chatLog.append(userTurn);
        userTurn.append(userRole, userBubble);
        turn = makeChatTurn(q, historyBefore, topicBefore);
        chatLog.append(turn);
    }
    const body = $('.chat-answer-body', turn);
    const pending = $('.chat-pending', turn);
    const regenerate = $('.chat-regenerate', turn);
    chatActiveTurn = turn;
    pending.hidden = false;
    if (regenerate)
        regenerate.disabled = true;
    chatLog.scrollTop = chatLog.scrollHeight;
    const thinkingDelay = new Promise(resolve => setTimeout(
        resolve,
        matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 650
    ));
    try {
        const result = await api('assistant', {
            question: q,
            topic: topicBefore,
            history: historyBefore
        }, signal);
        await thinkingDelay;
        if (requestId !== chatRequestId || session !== chatSession)
            return;
        const answer = String(result.answer ?? '');
        turn._answer = answer;
        turn._answerId = result.answer_id || null;
        chatTopic = result.topic || '';
        pending.hidden = true;
        const meta = $('.chat-response-meta', turn);
        meta.textContent = result.mode || '';
        $('.chat-sources', turn).replaceChildren();
        for (const source of Array.isArray(result.sources) ? result.sources : [])
            addChatSource($('.chat-sources', turn), source);
        await revealChatMarkdown(body, answer, signal);
        if (requestId !== chatRequestId || session !== chatSession)
            return;
        body.setAttribute('aria-live', 'polite');
        $('.chat-copy', turn).disabled = false;
        const feedbackButtons = $$('.chat-feedback', turn);
        feedbackButtons.forEach(button => button.disabled = !turn._answerId);
        if (options.turn) {
            chatHistory = [...historyBefore, { role: 'user', content: q }, { role: 'assistant', content: answer }].slice(-20);
        }
        else {
            chatHistory = [...historyBefore, { role: 'user', content: q }, { role: 'assistant', content: answer }].slice(-20);
        }
        revealChatAnswer(turn);
    }
    catch (error) {
        await thinkingDelay;
        if (requestId !== chatRequestId || session !== chatSession)
            return;
        pending.hidden = true;
        if (!options.turn)
            body.textContent = 'The assistant is unavailable right now. Please try again.';
        else
            toast('Could not regenerate the answer: ' + error.message);
    }
    finally {
        if (requestId === chatRequestId && session === chatSession) {
            chatBusy = false;
            send.disabled = false;
            $('#chatStop').hidden = true;
            chatAbortController = null;
            chatActiveTurn = null;
            if (regenerate)
                regenerate.disabled = false;
        }
    }
}
function resetChat(showWelcome) {
    chatAbortController?.abort();
    chatAbortController = null;
    chatSession++;
    chatRequestId++;
    chatBusy = false;
    chatActiveTurn = null;
    $('#chatStop').hidden = true;
    chatHistory = [];
    chatTopic = '';
    $('#chatForm [type="submit"]').disabled = false;
    if (showWelcome && chatWelcome)
        chatLog.replaceChildren(chatWelcome.cloneNode(true));
    else {
        const message = document.createElement('p');
        message.className = 'chat-empty';
        message.textContent = 'Chat cleared. Your next question will start a fresh conversation.';
        chatLog.replaceChildren(message);
    }
    bindChatSuggestions();
}
$('#chatStop').onclick = () => {
    if (!chatBusy)
        return;
    chatAbortController?.abort();
    chatRequestId++;
    chatBusy = false;
    $('#chatForm [type="submit"]').disabled = false;
    $('#chatStop').hidden = true;
    if (chatActiveTurn) {
        $('.chat-pending', chatActiveTurn).hidden = true;
        const body = $('.chat-answer-body', chatActiveTurn);
        if (!body.textContent.trim())
            renderSafeChatMarkdown(body, 'Generation stopped.');
    }
    chatActiveTurn = null;
};
function bindChatSuggestions() {
    $$('.chat-suggestion').forEach(button => {
        button.onclick = () => {
            const input = $('#chatInput');
            input.value = button.textContent;
            ask(input.value);
            input.value = '';
        };
    });
}
$('#chatNew').onclick = () => {
    resetChat(true);
    $('#chatInput').focus();
};
$('#chatClear').onclick = () => {
    resetChat(false);
    $('#chatInput').focus();
};
bindChatSuggestions();
$('#chatForm').onsubmit = e => {
    e.preventDefault();
    if (chatBusy)
        return;
    const input = $('#chatInput');
    const question = input.value;
    input.value = '';
    ask(question);
};
window.addEventListener('hashchange', route);
window.addEventListener('DOMContentLoaded', async () => {
    try {
        [data, me, academic] = await Promise.all([api('data'), api('me'), api('academic')]);
        route();
    }
    catch (e) {
        main.innerHTML = page('Connection unavailable', 'Please start the Python server and refresh.', `<p>${esc(e.message)}</p><button onclick="location.reload()" class="gold">Retry connection</button>`);
    }
});
let progressFrame = 0;
window.addEventListener("scroll", () => {
    if (!progressFrame)
        progressFrame = requestAnimationFrame(() => { progressFrame = 0; const max = document.documentElement.scrollHeight - innerHeight; $("#scrollProgress").style.transform = `scaleX(${max > 0 ? scrollY / max : 0})`; });
}, { passive: true });
function presentation() { return page('The experience, in six stops.', 'A guided tour for judges and first-time visitors.', `<div class="grid presentation-grid">${[['01', 'Home', 'Explore the live energy core', '#home'], ['02', 'Events', 'Browse rules and scheduled competitions', '#events'], ['03', 'Registration', 'Create an account and reserve an event', '#register'], ['04', 'Passport', 'View QR passes and achievements', '#passport'], ['05', 'Arena', 'Play a game and unlock XP', '#arena'], ['06', 'Campus', 'Discover zones and ask TECH GUIDE', '#campus']].map(([n, t, d, h]) => `<article class="card"><div class="eyebrow">STOP ${n}</div><h3>${t}</h3><p>${d}</p>${link(h, 'Open →', 'gold')}</article>`).join('')}</div><div class="actions">${link('#admin', 'Committee console →')}</div>`, 'JUDGES / EXPERIENCE TOUR'); }
function renderEditor(d, key) {
    const host = $('#eventEditor');
    if (!host)
        return;
    const st = d.stats || {};
    const mgrs = d.event_managers || {};
    const counts = Object.fromEntries(d.events.map(e => [e.id, d.registrations.filter(r => r.event_id === e.id).length]));
    const statsHost = $('#adminStats');
    if (statsHost)
        statsHost.innerHTML = `<div class="stats"><div class="stat"><strong>${st.users ?? '—'}</strong><span>Total users</span></div><div class="stat"><strong>${st.candidates ?? '—'}</strong><span>Candidates</span></div><div class="stat"><strong>${st.council ?? '—'}</strong><span>Volunteers</span></div><div class="stat"><strong>${d.events.length}</strong><span>Events</span></div><div class="stat"><strong>${d.registrations.length}</strong><span>Registrations</span></div><div class="stat"><strong>${d.registrations.filter(r => r.checked_in).length}</strong><span>Checked in</span></div></div>`;
    const breakdownHost = $('#adminBreakdown');
    if (breakdownHost)
        breakdownHost.innerHTML = `<div class="card"><h3>Registration &amp; manager breakdown</h3>${d.events.map(e => `<div class="analytics-row"><span>${esc(e.name)}<br><small class="muted">${esc((mgrs[e.id] || []).map(m => m.name).join(', ') || 'Unassigned')}</small></span><div class="xp"><i style="width:${100 * counts[e.id] / Math.max(1, d.registrations.length)}%"></i></div><b>${counts[e.id]}</b></div>`).join('')}</div>`;
    host.innerHTML = `<div class="card"><h3>Edit existing event</h3><p>Use organiser-approved names, contact numbers and details. Changes update the event catalogue and schedule. TECH GUIDE reads the official university site separately.</p><label>Event<select id="editSelect">${d.events.map(e => `<option value="${esc(e.id)}">${esc(e.name)}</option>`).join('')}</select></label><form id="editForm"></form></div>`;
    const selector = $('#editSelect'), form = $('#editForm');
    function fill() { const e = d.events.find(e => e.id === selector.value); if(!e){form.innerHTML='<p>No published events yet. Create a draft above.</p>';return;} form.innerHTML = ['name', 'description', 'venue', 'time', 'duration', 'coordinator', 'phone', 'email', 'fee', 'prize'].map(k => `<label>${k[0].toUpperCase() + k.slice(1)}<input name="${k}" value="${esc(e[k])}" ${['name', 'description', 'venue', 'duration'].includes(k) ? 'required' : ''} maxlength="${k === 'description' ? 500 : 120}" ${k === 'time' && e.source_url ? 'readonly' : ''}></label>`).join('') + '<p class="error" role="status"></p><button class="gold">Save event details</button>'; }
    ;
    selector.onchange = fill;
    fill();
    mountCatalogueEditor(host);
    form.onsubmit = async (ev) => {
        ev.preventDefault();
        const b = form.querySelector('button');
        b.disabled = true;
        try {
            const r = await api('admin/event', { key, id: selector.value, ...Object.fromEntries(new FormData(form)) });
            data = await api('data');
            d.events = r.events;
            toast('Event details saved and synced to TECH GUIDE.');
            fill();
        }
        catch (err) {
            form.querySelector('.error').textContent = err.message;
        }
        finally {
            b.disabled = false;
        }
    };
}
function enhancePage(p) {
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (p === 'home') {
        const clock = $('#countdown');
        if (clock) {
            const confirmed = data.events.filter(e => e.verification === 'confirmed' && e.date && e.date >= new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }));
            clock.innerHTML = confirmed.length ? `<span>Next confirmed event: ${esc(confirmed[0].name)} · ${esc(eventDate(confirmed[0]))}</span>` : '<span>See the latest event calendar</span>';
        }
    }
    $$('[data-secret]', main).forEach(b => b.onclick = async () => {
        try {
            toast((await api('discover', { secret: b.dataset.secret })).message);
            b.classList.add('unlocked');
        }
        catch (e) {
            toast(e.message);
        }
    });
    if (p === 'passport' && sessionStorage.getItem('tech-celebrate')) {
        sessionStorage.removeItem('tech-celebrate');
        const el = document.createElement('div');
        el.className = 'celebration';
        el.textContent = '✓  Registration complete. Your passport is ready!';
        main.prepend(el);
        if (!reduced) {
            for (let i = 0; i < 28; i++) {
                const c = document.createElement('i');
                c.style.setProperty('--x', (i * 37 % 100) + '%');
                c.style.setProperty('--delay', (i % 7) * .08 + 's');
                c.style.setProperty('--hue', (i % 3) * 45 + 35);
                el.append(c);
            }
        }
    }
    if (!reduced && matchMedia('(pointer:fine)').matches) {
        $$('.btn.gold', main).forEach(b => { b.onpointermove = e => { const r = b.getBoundingClientRect(); b.style.setProperty('--mx', ((e.clientX - r.left - r.width / 2) * .12) + 'px'); b.style.setProperty('--my', ((e.clientY - r.top - r.height / 2) * .18) + 'px'); }; b.onpointerleave = () => { b.style.setProperty('--mx', '0px'); b.style.setProperty('--my', '0px'); }; });
        const hero = $('.hero', main);
        if (hero) {
            hero.onpointermove = e => { const r = hero.getBoundingClientRect(); hero.style.setProperty('--hx', ((e.clientX - r.left) / r.width * 100) + '%'); hero.style.setProperty('--hy', ((e.clientY - r.top) / r.height * 100) + '%'); };
        }
    }
}
function council() { return page('Meet the event desks.', 'Find event-specific council contacts and assistance.', `<div class="grid">${data.events.map(e => `<article class="card"><div class="eyebrow">${esc(e.category)}</div><h3>${esc(e.desk)}</h3><p>${esc(e.name)} · ${esc(e.time ? e.time + ' IST' : 'Time to be announced')}</p>${contactMarkup(e)}<p style="margin-top:10px">${link('#event/' + e.id, 'Event details ↗')}</p></article>`).join('')}</div><div class="card" style="margin-top:24px"><h3>University enquiries</h3><p>022 4029 4949 · <a href="mailto:info@atharvauniversity.org">info@atharvauniversity.org</a></p><h3>Website competition</h3><p>Contact details for the organising team are to be announced.</p></div>`, 'TECHITHON / COUNCIL'); }

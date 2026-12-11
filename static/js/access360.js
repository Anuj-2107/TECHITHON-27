/* Photograph gallery, campus directory and account recovery UI. */
/* Additive campus and account screens, using the existing shared router. */
let campus360 = { rooms: [], locations: {} };
const campusPhotos = [
    ["campus", "Campus exterior", "Campus", "Official photograph of Atharva University Mumbai and its vertical campus in Malad.", "https://atharvauniversity.org/wp-content/uploads/2026/08/20220825150239_IMG_9475-1-scaled.jpg", "https://atharvauniversity.org/", "Atharva University official website", "jpg"],
    ["campus-life", "Campus life", "Campus", "A student-life photograph published in Atharva University's official campus gallery.", "https://atharvauniversity.org/wp-content/uploads/2026/08/01-3-scaled.jpg", "https://atharvauniversity.org/", "Atharva University official website", "jpg"],
    ["library", "Library study area", "Academics", "The university library supports focused study, research and access to physical and digital learning resources.", "https://atharvauniversity.org/wp-content/uploads/2026/06/Library-Study.png", "https://atharvauniversity.org/library/", "Atharva University Library", "png"],
    ["campus-community", "Campus community", "Campus", "A campus-life photograph published by Atharva University.", "https://atharvauniversity.org/wp-content/uploads/2025/12/PHOTO-2025-12-29-10-27-48.jpg", "https://atharvauniversity.org/", "Atharva University official website", "jpg"],
    ["central-facilities", "Central facilities", "Events", "Official photography from Atharva University's central facilities gallery.", "https://atharvauniversity.org/wp-content/uploads/2025/07/SUMO4083-scaled-1.webp", "https://atharvauniversity.org/central-facilities", "Atharva University central facilities", "webp"],
    ["engineering", "Engineering and technology", "Technology", "The School of Engineering & Technology publishes this image alongside its academic and laboratory information.", "https://atharvauniversity.org/wp-content/uploads/2026/09/enggg.jpeg", "https://atharvauniversity.org/school-of-engineering-technology", "Atharva University School of Engineering & Technology", "jpeg"]
];
const campusFacilities = [
    ["◉", "AR-VR Labs", "The School of Engineering & Technology lists AR-VR labs among its key highlights. They support learning and project exploration in augmented and virtual reality.", "https://atharvauniversity.org/school-of-engineering-technology"],
    ["⚙", "Robotics Centre", "An officially listed engineering facility that supports study and project work in robotics and automation. Specific equipment is not described on the source page.", "https://atharvauniversity.org/school-of-engineering-technology"],
    ["⌁", "Satellite Ground Station", "Listed by the School of Engineering & Technology as a key facility. The university page does not publish further equipment or access details.", "https://atharvauniversity.org/school-of-engineering-technology"],
    ["✳", "Advanced Technology Labs", "The school identifies advanced technology labs as part of its engineering infrastructure for practical learning. Equipment details are not specified publicly.", "https://atharvauniversity.org/school-of-engineering-technology"],
    ["▤", "Central Library", "Provides books, journals, theses, e-books, e-journals, online databases, quiet study zones and research support, including INDEST–AICTE consortium and IEEE library access.", "https://atharvauniversity.org/library/"],
    ["◇", "Sports and fitness", "The university lists cricket and kabaddi outdoors, table tennis, carrom and chess indoors, and a gymnasium with supervised fitness training.", "https://atharvauniversity.org/sports-2"]
];
function campusPhotoCard(photo) { const [id, name, cat, description, url, source, credit] = photo; return `<article class="card campus-gallery-card" data-photo-category="${esc(cat)}"><button type="button" class="campus-photo-button" data-photo-id="${esc(id)}" aria-label="Enlarge ${esc(name)}"><img src="${esc(url)}" alt="${esc(name)} at Atharva" width="640" height="420" loading="lazy"><span class="photo-unavailable" hidden>Photo unavailable · view original source</span><span class="photo-expand" aria-hidden="true">↗</span></button><div class="campus-gallery-copy"><span class="tag">${esc(cat)}</span><h3>${esc(name)}</h3><p>${esc(description)}</p><a class="photo-credit" href="${esc(source)}" target="_blank" rel="noopener noreferrer">Photo: ${esc(credit)} ↗</a></div></article>`; }
function campusFacilityCard([icon, name, description, source]) { return `<article class="card campus-facility-card"><div class="card-symbol" aria-hidden="true">${icon}</div><h3>${esc(name)}</h3><p>${esc(description)}</p><a href="${esc(source)}" target="_blank" rel="noopener noreferrer">Official source ↗</a></article>`; }
// Use one strong hero, followed by the existing filterable photo gallery.
function campusPage() {
    const photo = campusPhotos[0];
    return `<section class="wrap campus-page-hero">
        <div class="campus-hero-copy">
            <div class="eyebrow">ATHARVA UNIVERSITY / CAMPUS LIFE</div>
            <h1>Explore<br> Atharva<span>.</span></h1>
            <p>Discover the spaces behind learning, creativity and innovation. Explore published campus photographs, academic facilities and event venues.</p>
            <div class="actions"><button class="gold" type="button" data-scroll-gallery>Explore photographs ↓</button>${link('#schedule', 'Find events →')}</div>
        </div>
        <figure class="campus-hero-visual">
            <div class="campus-hero-pattern" aria-hidden="true"><span>AU</span><i></i><i></i><i></i></div>
            <img src="${esc(photo[4])}" alt="${esc(photo[1])} at Atharva" width="800" height="500" onerror="this.hidden=true">
            <figcaption><span>ATHARVA / MUMBAI</span><a href="${esc(photo[5])}" target="_blank" rel="noopener noreferrer">Photo source ↗</a></figcaption>
        </figure>
    </section><div class="wrap page-content campus-page-content">${campusExplorer(false)}</div>`;
}
function campusExplorer(preview = false) {
    return `<div class="campus-photo-explorer">
        <div class="campus-gallery-intro"><div class="eyebrow">ATHARVA / OFFICIAL CAMPUS PHOTOGRAPHS</div><h2>Spaces to learn and create.</h2><p>Explore university-published campus images and confirmed academic, research and student facilities.</p></div>
        ${preview ? '' : `<div class="campus-gallery-filters" aria-label="Filter campus photographs">${['All', 'Campus', 'Technology', 'Academics', 'Events'].map((x, i) => `<button type="button" data-gallery-filter="${x}" aria-pressed="${i === 0}" class="${i === 0 ? 'gold' : 'outline'}">${x}</button>`).join('')}</div>`}
        <div class="campus-gallery-grid">${(preview ? campusPhotos.slice(0, 3) : campusPhotos).map(campusPhotoCard).join('')}</div>
        ${preview ? '' : `<section class="campus-facilities"><div class="campus-gallery-intro"><div class="eyebrow">DOCUMENTED UNIVERSITY FACILITIES</div><h2>Built for discovery.</h2><p>Highlights are based on Atharva University’s published pages. Equipment and access details are included only where officially described.</p></div><div class="grid">${campusFacilities.map(campusFacilityCard).join('')}</div></section>
        <div class="actions">${external('https://atharvauniversity.org/images', 'Official university gallery')}${link('#academics', 'Explore academic programmes')}</div>
        <div class="card campus-event-locator"><div class="eyebrow">FESTIVAL / EVENT LOCATOR</div><h3>Find your competition</h3><label>Choose event<select data-locate-event>${eventOptions(data.events)}</select></label><div data-event-location aria-live="polite">Loading event locations…</div></div>
        <details class="card campus-directory-details"><summary><strong>Indoor facility records</strong> — view documented floor and room information</summary><p class="muted">Historical records are not a surveyed floor plan. Confirm current allocations with the event desk.</p><label>Search facility<input data-facility-search placeholder="Library, lab, auditorium…"></label><div data-room-list>Loading records…</div></details>`}
        <dialog class="campus-lightbox"><button type="button" class="campus-lightbox-close" aria-label="Close photograph">×</button><img alt=""><p></p><a target="_blank" rel="noopener noreferrer">Original photo ↗</a></dialog>
    </div>`;
}
realMap = () => campusExplorer(false);
bindCampus = function () {
    const galleryJump = $('[data-scroll-gallery]');
    if (galleryJump)
        galleryJump.onclick = () => $('.campus-gallery-filters')?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
    for (const host of $$('.campus-photo-explorer')) {
        const dialog = $('.campus-lightbox', host);
        const close = () => {
            if (dialog.open)
                dialog.close();
        };
        $('.campus-lightbox-close', host).onclick = close;
        dialog.onclick = e => {
            if (e.target === dialog)
                close();
        };
        for (const card of $$('[data-photo-id]', host)) {
            const img = $('img', card), fallback = $('.photo-unavailable', card);
            const fail = () => {
                img.hidden = true;
                fallback.hidden = false;
            };
            img.onerror = fail;
            if (img.complete && img.naturalWidth === 0)
                fail();
            card.onclick = () => {
                const photo = campusPhotos.find(p => p[0] === card.dataset.photoId);
                if (!photo)
                    return;
                const large = $('img', dialog);
                large.hidden = img.hidden;
                large.src = img.hidden ? photo[4] : img.currentSrc || img.src;
                large.alt = photo[1];
                large.onerror = () => { large.hidden = true; };
                $('p', dialog).textContent = photo[1] + ' — ' + photo[6];
                $('a', dialog).href = photo[5];
                if (typeof dialog.showModal === 'function')
                    dialog.showModal();
                else
                    window.open(photo[5], '_blank', 'noopener');
            };
        }
        for (const b of $$('[data-gallery-filter]', host))
            b.onclick = () => { const category = b.dataset.galleryFilter; $$('[data-gallery-filter]', host).forEach(x => { x.classList.toggle('gold', x === b); x.classList.toggle('outline', x !== b); x.setAttribute('aria-pressed', String(x === b)); }); $$('[data-photo-category]', host).forEach(c => c.hidden = category !== 'All' && c.dataset.photoCategory !== category); };
        const select = $('[data-locate-event]', host);
        if (!select)
            continue;
        const search = $('[data-facility-search]', host), rooms = $('[data-room-list]', host), locationPanel = $('[data-event-location]', host);
        function renderRooms() { const q = search.value.toLowerCase().trim(); rooms.innerHTML = campus360.rooms.filter(r => [r.name, r.phase, r.floor, r.room].join(' ').toLowerCase().includes(q)).map(r => `<div class="room-tile"><strong>${esc(r.name)}</strong><p>${esc(r.phase)} · Floor ${esc(r.floor)} · ${esc(r.room)}</p><small>${esc(r.status)} ${esc(r.year || '')}</small></div>`).join('') || '<p>No matching records.</p>'; }
        function locate() {
            const e = data.events.find(e => e.id === select.value);
            if (!e)
                return;
            const r = campus360.rooms.find(r => r.id === campus360.locations[e.id]);
            locationPanel.innerHTML = `<h4>${esc(e.name)}</h4><p>${esc(eventDate(e))} · ${esc(eventTime(e))} · ${esc(e.venue)}</p>${r ? `<p>Assigned room: ${esc(r.name)} · ${esc(r.phase)} · Floor ${esc(r.floor)} · ${esc(r.room)}</p>` : '<p>Exact room not assigned. Contact the event desk for directions.</p>'}<div class="actions">${link('#event/' + e.id, 'Event details')}${link('#passport', 'My passes')}</div>`;
        }
        select.onchange = locate;
        search.oninput = renderRooms;
        api('campus360').then(d => {
            if (!host.isConnected)
                return;
            campus360 = d;
            const target = location.hash.split('/')[1];
            if (data.events.some(e => e.id === target))
                select.value = target;
            renderRooms();
            locate();
        }).catch(e => { locationPanel.textContent = e.message; rooms.textContent = e.message; });
    }
};
// OTP verification is a dedicated form; password recovery keeps the existing secure link.
let verificationEmail = '';
function recoveryPage(purpose) {
    if (purpose === 'verify') return page('Verify your email.', 'Enter the six-digit code sent to your email address.', `<div class="card form-card otp-card"><form id="otpForm"><label>Email<input name="email" type="email" value="${esc(verificationEmail)}" autocomplete="email" required></label><label>Verification code<input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" required></label><div class="actions"><button class="gold" type="submit">Verify email</button><button type="button" data-resend-otp>Send / resend code</button></div><p class="error" aria-live="polite"></p></form><p class="muted">Codes expire after 10 minutes. Request a new one after one minute if necessary.</p>${link('#login', 'Return to login')}</div>`);
    return page('Reset your password.', 'Enter the email associated with your account.', `<div class="card form-card"><form id="recoverForm"><label>Email<input name="email" type="email" required></label><button class="gold">Request email link</button><p class="error" aria-live="polite"></p></form><p class="muted">Delivery requires the festival administrator to configure email delivery.</p>${link('#login', 'Return to login')}</div>`);
}
function accessPage(purpose) {
    if(purpose==='invite-otp')return page('Accept your volunteer invitation by email code.','Enter the email address that received your invitation and the one-time code from that email. If your account email is verified, use its existing password; otherwise choose a fresh password. Your appointed contact details will be public after acceptance.',`<div class="card form-card"><form id="accessForm"><label>Invited email<input name="email" type="email" autocomplete="email" required></label><label>Email code<input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" required></label><label>Password<div class="password-field"><input name="password" type="password" required maxlength="128" autocomplete="new-password"><button type="button" data-access-show>Show</button></div></label><label>Confirm password<input name="confirm" type="password" required maxlength="128" autocomplete="new-password"></label><label class="vol-event-option"><input type="checkbox" name="accept" required><span>I accept this invitation and my assigned event responsibilities.</span></label><button class="gold" type="submit">Verify code and accept</button><p class="error" role="status"></p></form><p class="muted">The code expires after 10 minutes and can be used once. Volunteer access remains restricted until acceptance succeeds.</p>${link('#login','Return to login')}</div>`);
    if(purpose==='invite')return page('Accept your volunteer invitation.','Your assigned event access is unlocked only after you confirm. Your appointed name, email and phone will be publicly visible as event coordinator contact details.',`<div class="card form-card" id="invitationCard"><p data-invite-info role="status">Checking your secure invitation…</p><form id="accessForm" hidden><label>Invited email<input name="email" type="email" readonly required></label><div data-invite-events></div><label data-password-label>Password<div class="password-field"><input name="password" type="password" required maxlength="128" autocomplete="current-password"><button type="button" data-access-show>Show</button></div></label><label data-confirm-label>Confirm new password<input name="confirm" type="password" minlength="8" maxlength="128" autocomplete="new-password"></label><label class="vol-event-option"><input type="checkbox" name="accept" required><span>I accept this invitation and my assigned event responsibilities.</span></label><button class="gold" type="submit">Accept invitation</button><p class="error" role="status"></p></form><p class="muted">Having trouble opening the invitation link? ${link('#access/invite-otp','Accept using the email code instead')}.</p>${link('#login','Return to login')}</div>`);
    return page(purpose==='verify'?'Confirm your email.':'Choose a new password.','This secure link can be used once and expires automatically.',`<div class="card form-card"><form id="accessForm">${purpose==='verify'?'':`<label>New password<div class="password-field"><input name="password" type="password" required minlength="8" maxlength="128" autocomplete="new-password"><button type="button" data-access-show>Show</button></div></label><label>Confirm password<input name="confirm" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></label>`}<button class="gold">${purpose==='verify'?'Verify email':'Save password'}</button><p class="error" role="status"></p></form>${link('#login','Return to login')}</div>`);
}
function bindAccess(p, id) {
    const otpForm = $('#otpForm');
    if (otpForm) {
        const message = $('.error', otpForm);
        const submit = $('button[type=submit]', otpForm);
        const resend = $('[data-resend-otp]', otpForm);
        async function requestCode(verify) {
            if (!otpForm.elements.email.reportValidity()) return;
            if (verify && !otpForm.elements.code.reportValidity()) return;
            submit.disabled = resend.disabled = true;
            message.textContent = 'Please wait…';
            try {
                const result = await api(verify ? 'otp/verify' : 'otp/resend', Object.fromEntries(new FormData(otpForm)));
                message.textContent = result.message;
                if (verify) { verificationEmail = ''; toast(result.message); location.hash = 'login'; }
            } catch (error) { message.textContent = error.message; }
            finally { submit.disabled = resend.disabled = false; }
        }
        otpForm.onsubmit = e => { e.preventDefault(); requestCode(true); };
        resend.onclick = () => requestCode(false);
    }

    const recover = $('#recoverForm');
    if (recover)
        recover.onsubmit = async (e) => {
            e.preventDefault();
            try {
                recover.querySelector('.error').textContent = (await api('access/request', { purpose: id, email: recover.elements.email.value })).message;
            }
            catch (err) {
                recover.querySelector('.error').textContent = err.message;
            }
        };
    const f = $('#accessForm');
    if (f) {
        const form = f;
        if(id==='invite-otp')form.hidden=false;
        let existing=false;
        if(id==='invite'){
            const token=location.hash.split('/')[2];
            api('volunteer/invitation',{token}).then(d=>{
                if(!form.isConnected)return;
                existing=d.existing_account;form.elements.email.value=d.email;
                $('[data-invite-info]').textContent='Welcome, '+d.name+'. Review your assigned events below.';
                $('[data-invite-events]',form).innerHTML='<strong>Assigned events</strong>'+listMarkup(d.events);
                const label=$('[data-password-label]',form);label.firstChild.textContent=existing?'Existing account password':'Create password (8+ characters)';
                form.elements.password.minLength=existing?1:8;form.elements.password.autocomplete=existing?'current-password':'new-password';
                $('[data-confirm-label]',form).hidden=existing;form.elements.confirm.disabled=existing;form.elements.confirm.required=!existing;form.hidden=false;
            }).catch(e=>{if(form.isConnected)$('[data-invite-info]').textContent=e.message;});
        }
        const show = $('[data-access-show]', form);
        if (show)
            show.onclick = () => { const input = form.elements.password; input.type = input.type === 'password' ? 'text' : 'password'; show.textContent = input.type === 'password' ? 'Show' : 'Hide'; };
        form.onsubmit = async (e) => {
            e.preventDefault();
            if (!existing && form.elements.password && form.elements.password.value !== form.elements.confirm.value) {
                form.querySelector('.error').textContent = 'Passwords do not match.';
                return;
            }
            const submit = form.querySelector('button:not([type]), button[type="submit"]');
            submit.disabled = true;
            try {
                const token = location.hash.split('/')[2];
                const email = form.elements.email?.value || '';
                const password = form.elements.password?.value || '';
                const endpoint = id === 'invite-otp' ? 'volunteer/invitation/otp' : 'access/accept';
                const d = await api(endpoint, { purpose: id, token, email, code: form.elements.code?.value || '', password, accept: form.elements.accept?.checked === true });
                if (id === 'invite' || id === 'invite-otp') {
                    try {
                        me = await api('me');
                        if (me.user?.role === 'council') {
                            toast(d.message);
                            location.replace('#staff');
                            return;
                        }
                    } catch {
                        // Acceptance is already saved. The volunteer can sign in manually.
                    }
                    toast('Invitation accepted. Sign in to access your assigned events.');
                    location.replace('#login');
                    return;
                }
                toast(d.message);
                location.replace('#login');
            }
            catch (err) {
                form.querySelector('.error').textContent = err.message;
            } finally {
                submit.disabled = false;
            }
        };
    }
}
const oldCouncilAdmin = councilAdmin;
councilAdmin = function (host, key) {
    if (me.user?.role !== 'admin')
        return;
    host.innerHTML = '';
    const el = document.createElement('section');
    el.className = 'card staff-admin';
    // A single appointment workflow prevents conflicting or duplicate admin controls.
    el.innerHTML = `<div class="eyebrow">COMMUNICATIONS &amp; ACTIVITY</div><h3>Send an event announcement</h3><form id="adminAnnounce"><label>Event<select name="event_id">${eventOptions(data.events)}</select></label><label>Title<input name="title" required maxlength="120"></label><label>Message<textarea name="message" required maxlength="2000"></textarea></label><button class="gold">Publish update</button></form><p class="muted">Send and manage invitations in Volunteers.</p><details><summary>Recent account and management activity</summary><div id="accessActivity">Loading…</div></details>`;
    host.append(el);
    api('admin/access', {}).then(d => { if (el.isConnected) $('#accessActivity', el).innerHTML = listMarkup(d.activity.map(a => a.created + ' · ' + a.email + ' · ' + a.action)); }).catch(e => { if(el.isConnected) $('#accessActivity',el).textContent = e.message; });
    $('#adminAnnounce', el).onsubmit = async (e) => {
        e.preventDefault();
        if (!confirm('Publish this announcement to registered participants?')) return;
        const button = e.submitter; button.disabled = true;
        try { toast((await api('announce', Object.fromEntries(new FormData(e.currentTarget)))).message); e.target.reset(); }
        catch (err) { toast(err.message); }
        finally { button.disabled = false; }
    };
    teamCommunication(host);
    const campusHost = $('#adminCampusHost');
    if (campusHost) {
        campusHost.innerHTML = '';
        campusAdmin(campusHost);
    }
    else
        campusAdmin(host);
    const usersHost = $('#adminUsersHost');
    if (typeof userManagement === 'function') {
        if (usersHost) {
            usersHost.innerHTML = '';
            userManagement(usersHost);
        }
        else
            userManagement(host);
    }
};
function campusAdmin(host) {
    const el = document.createElement('section');
    el.className = 'card';
    el.innerHTML = '<h3>Campus directory & event locations</h3><p>Edit documented rooms or add a verified room. Assign event locations after checking them on campus.</p><div data-campus-editor>Loading…</div>';
    host.append(el);
    const render = d => {
        if (!el.isConnected)
            return;
        const target = $('[data-campus-editor]', el);
        target.innerHTML = `<form data-room-form><label>Edit facility<select name="id"><option value="">Add new facility</option>${d.rooms.map(r => `<option value="${esc(r.id)}">${esc(r.name)} · F${r.floor}</option>`).join('')}</select></label><div class="form-grid"><label>Facility name<input name="name" required></label><label>Building / phase<input name="phase" required></label><label>Floor<input name="floor" type="number" min="-2" max="100" required></label><label>Room<input name="room" required></label></div><button class="gold">Save facility</button></form><form data-location-form><label>Event<select name="event_id">${eventOptions(data.events)}</select></label><label>Room<select name="room_id"><option value="">Not assigned</option>${d.rooms.map(r => `<option value="${esc(r.id)}">${esc(r.name)} · F${r.floor} · ${esc(r.phase)}</option>`).join('')}</select></label><button class="gold">Save event location</button></form>`;
        const f = $('[data-room-form]', target), loc = $('[data-location-form]', target);
        f.elements.id.onchange = () => {
            const r = d.rooms.find(x => x.id === f.elements.id.value);
            for (const k of ['name', 'phase', 'floor', 'room'])
                f.elements[k].value = r?.[k] ?? '';
        };
        loc.elements.event_id.onchange = () => loc.elements.room_id.value = d.locations[loc.elements.event_id.value] || '';
        loc.elements.event_id.onchange();
        for (const [form, action] of [[f, 'room'], [loc, 'event']])
            form.onsubmit = async (e) => {
                e.preventDefault();
                const b = Object.fromEntries(new FormData(form));
                if (action === 'room')
                    b.floor = Number(b.floor);
                try {
                    render(await api('admin/campus360', { action, ...b }));
                    toast('Campus records saved.');
                }
                catch (err) {
                    toast(err.message);
                }
            };
    };
    api('campus360').then(render).catch(e => el.textContent = e.message);
}

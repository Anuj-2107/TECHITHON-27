/* Role-aware account and event management controls; permissions are checked server-side. */
/* Account workspace enhancements, layered on the existing router. */
function bindStatuses(host, role) {
    for (const field of $$(`[data-${role}-status]`, host)) {
        let previous = field.value;
        field.onchange = async () => {
            const next = field.value;
            if (!confirm('Change this registration to ' + next + '?')) {
                field.value = previous;
                return;
            }
            field.disabled = true;
            try {
                await api(role + '/registration', { id: field.dataset[role + 'Status'], status: next });
                previous = next;
                toast('Registration status saved.');
            }
            catch (e) {
                field.value = previous;
                toast(e.message);
            }
            finally {
                field.disabled = false;
            }
        };
    }
}
function userManagement(host) {
    const el = document.createElement('section');
    el.className = 'volunteer-workspace';
    const eventName = id => data.events.find(e => e.id === id)?.name || id;
    const eventList = data.events.filter(e => !e.archived);
    el.innerHTML = `<div class="card volunteer-heading"><div><div class="eyebrow">PEOPLE / ACCESS CONTROL</div><h3>Volunteer management</h3><p>Invite by email, track acceptance, and manage active event access in one place.</p></div><button class="gold" type="button" data-open-invite>+ Invite volunteer</button></div>
    <div class="vol-metrics" data-vol-metrics aria-live="polite"></div>
    <div class="card" data-invite-form-card hidden><div class="vol-section-head"><div><h3>Send volunteer invitation</h3><p>Access is granted only after the recipient accepts the email invitation. The appointed name, email and phone become public event contact details after acceptance.</p></div><button type="button" data-close-invite>Close</button></div><form data-invite-form><div class="form-grid"><label>Full name<input name="name" required maxlength="120" autocomplete="name" placeholder="Volunteer name"></label><label>Email address<input name="email" type="email" required maxlength="254" autocomplete="email" placeholder="name@example.com"></label><label>Contact number<input name="phone" type="tel" required maxlength="30" placeholder="9876543210" autocomplete="tel"></label></div><fieldset><legend>Choose events to invite the volunteer to manage</legend><div class="vol-event-grid">${eventList.map(e=>`<label class="vol-event-option"><input type="checkbox" name="events" value="${esc(e.id)}"><span>${esc(e.name)}</span></label>`).join('') || '<p>No active events available.</p>'}</div></fieldset><div class="vol-section-head"><small data-event-count>0 events selected</small><button class="gold" type="submit">Send email invitation</button></div><p class="vol-message" data-form-message role="status"></p></form></div>
    <div class="card vol-mail-note" data-mail-state aria-live="polite">Checking email configuration…</div><details class="card"><summary>System &amp; email diagnostics</summary><p data-system-summary></p><div class="actions"><button type="button" data-mail-check>Check email connection</button><button type="button" data-mail-test>Send test to configured sender</button></div><p data-mail-result role="status"></p></details>
    <div class="card"><div class="vol-section-head"><div><h3>Volunteer directory</h3><p>Search unique people, invitations and active event access.</p></div><button type="button" data-vol-refresh>Refresh</button></div><div class="vol-switch" role="tablist" aria-label="Volunteer directory"><button type="button" data-vol-tab="invitations" role="tab" aria-selected="true">Invitations</button><button type="button" data-vol-tab="active" role="tab" aria-selected="false">Active access</button></div><div class="admin-filter-bar"><label>Search<input data-vol-search placeholder="Name, email or event"></label><label data-status-wrap>Status<select data-vol-status><option value="all">All statuses</option><option value="pending">Pending</option><option value="accepted">Accepted</option><option value="failed">Delivery failed</option><option value="expired">Expired</option><option value="cancelled">Cancelled</option></select></label></div><p data-list-message class="vol-message" role="status"></p><div data-vol-list aria-live="polite">Loading…</div></div>
    <details class="card"><summary>Invitation history and activity log</summary><div data-invitation-history>Loading…</div></details>
    <details class="card vol-users"><summary>Registered accounts &amp; account controls</summary><p>Review candidates and administrators. Disabling an account blocks its sign-in. Volunteer access is managed above.</p><label>Search accounts<input data-account-search placeholder="Name or email"></label><div data-account-list>Loading…</div></details>`;
    host.append(el);
    const form=$('[data-invite-form]',el), formCard=$('[data-invite-form-card]',el), formMsg=$('[data-form-message]',el), listMsg=$('[data-list-message]',el), list=$('[data-vol-list]',el), search=$('[data-vol-search]',el), status=$('[data-vol-status]',el), accountSearch=$('[data-account-search]',el);
    let state={invitations:[],volunteers:[]}, accounts=[], tab='invitations';
    const statusLabel={pending:'Pending acceptance',accepted:'Accepted',failed:'Delivery failed',expired:'Expired',cancelled:'Cancelled'};
    function notice(target,message,bad=false){target.textContent=message;target.classList.toggle('is-error',bad);}
    function openForm(){formCard.hidden=false;formCard.scrollIntoView({block:'nearest'});form.elements.name.focus();}
    $('[data-open-invite]',el).onclick=openForm;
    $('[data-close-invite]',el).onclick=()=>{formCard.hidden=true;};
    form.onchange=()=>{$('[data-event-count]',el).textContent=new FormData(form).getAll('events').length+' event(s) selected';};
    function render(){
        const uniqueEmails=new Set([...(state.invitations||[]).map(x=>x.email),...(state.volunteers||[]).map(x=>x.email)]);
        const pending=(state.invitations||[]).filter(x=>x.status==='pending').length, failed=(state.invitations||[]).filter(x=>x.status==='failed').length;
        $('[data-vol-metrics]',el).innerHTML=[[uniqueEmails.size,'Unique people'],[state.volunteers.filter(x=>x.active).length,'Active volunteers'],[pending,'Pending invitations'],[failed,'Failed invitations']].map(([n,l])=>`<div class="card vol-metric"><strong>${n}</strong><span>${l}</span></div>`).join('');
        const history=(state.invitation_history||[]);
        $('[data-invitation-history]',el).innerHTML=history.length?history.map(x=>`<p><strong>${esc(x.email)}</strong> · ${esc(statusLabel[x.status]||x.status)} · ${esc(x.events.map(eventName).join(', '))} · invitation #${x.id}</p>`).join(''):'<p>No invitation history.</p>';
        const mail=$('[data-mail-state]',el);
        mail.textContent=!state.invite_ready
            ? (state.invite_errors||[]).join(' ')
                || state.mail_configuration_error
                || state.public_url_error
                || 'Invitation delivery is not configured. Review the server email and public URL settings.'
            : state.local_url
                ? 'Email configured. For a local test, invite an email you control and open the invite link on this computer.'
                : 'Email settings present • Invitations use '+state.invitation_origin+' and expire after 24 hours. If the canonical public URL changes, resend the invitation.';
        $('[data-system-summary]',el).textContent=`${state.database_type||'Database'} • ${state.production?'Render production':'Local / tunnel'} • Email provider: ${state.mail_provider||'unknown'} • ${state.mail_diagnostics?.result||'Not checked yet'}`;
        $('[data-open-invite]',el).disabled=!state.invite_ready;
        $('button[type=submit]',form).disabled=!state.invite_ready;
        mail.classList.toggle('mail-warning',!state.invite_ready||state.local_url);
        $('[data-status-wrap]',el).hidden=tab!=='invitations';
        const q=search.value.toLowerCase().trim();
        const matches=x=>(x.name+' '+x.email+' '+x.events.map(eventName).join(' ')).toLowerCase().includes(q);
        const rows=(tab==='invitations'?state.invitations.filter(x=>status.value==='all'||x.status===status.value):state.volunteers).filter(matches);
        list.innerHTML=rows.map(x=>`<article class="vol-person"><div class="vol-person-main"><strong>${esc(x.name)}</strong><span>${esc(x.email)}${x.phone?' · '+esc(x.phone):''}</span><div class="vol-event-tags">${x.events.map(id=>`<span>${esc(eventName(id))}${tab==='active'?` <button type="button" class="vol-remove-event" data-revoke-event="${esc(id)}" data-id="${x.id}" aria-label="Remove ${esc(eventName(id))}">×</button>`:''}</span>`).join('')}</div></div><div class="vol-person-actions">${tab==='invitations'?`<span class="vol-status ${esc(x.status)}">${statusLabel[x.status]}</span>${['pending','failed','expired'].includes(x.status)?`<div><button type="button" data-action="resend" data-id="${x.id}">Resend</button> <button type="button" data-action="cancel" data-id="${x.id}">Cancel</button></div>`:''}`:`<span class="vol-status ${x.active?'accepted':'cancelled'}">${x.active?'Active':'Disabled'}</span><button type="button" data-action="revoke" data-id="${x.id}">Revoke all access</button>`}</div></article>`).join('')||`<div class="vol-empty"><strong>${q?'No matching results':tab==='invitations'?'No invitations yet':'No volunteers with event access'}</strong><p>${q?'Try another search.':tab==='invitations'?'Send your first invitation using the button above.':'Accepted invitations will appear here.'}</p></div>`;
        $$('[data-action], [data-revoke-event]',list).forEach(b=>b.onclick=async()=>{
            const action=b.dataset.action||'revoke'; const id=Number(b.dataset.id); const event_id=b.dataset.revokeEvent;
            if(!confirm(action==='revoke'?'Revoke '+(event_id?'this event':'all volunteer')+' access?':action==='cancel'?'Cancel this invitation?':'Send another email invitation?'))return;
            b.disabled=true;notice(listMsg,'Working…');
            try{const d=await api('admin/volunteers',action==='revoke'?{action,user_id:id,event_id}:{action,id});notice(listMsg,d.message);await reload();}catch(e){notice(listMsg,e.message,true);await reload().catch(()=>{});}finally{b.disabled=false;}
        });
    }
    function renderAccounts(){const q=accountSearch.value.toLowerCase();const target=$('[data-account-list]',el);target.innerHTML=accounts.filter(x=>(x.name+' '+x.email).toLowerCase().includes(q)).map(x=>`<article class="vol-person"><div class="vol-person-main"><strong>${esc(x.name)}</strong><span>${esc(x.email)} · ${x.role==='admin'?'Administrator':x.role==='council'?'Volunteer':'Candidate'} · ${x.active?'Enabled':'Disabled'}</span></div>${x.role!=='admin'?`<button type="button" data-account-id="${x.id}" data-account-action="${x.active?'disable':'enable'}">${x.active?'Disable account':'Enable account'}</button>`:''}</article>`).join('')||'<p>No matching accounts.</p>';$$('[data-account-id]',target).forEach(b=>b.onclick=async()=>{if(!confirm('Change account availability?'))return;b.disabled=true;try{await api('admin/users',{action:b.dataset.accountAction,user_id:Number(b.dataset.accountId)});await reload();}catch(e){toast(e.message);}finally{b.disabled=false;}});}
    async function reload(){const [v,a]=await Promise.all([api('admin/volunteers'),api('admin/users',{})]);if(!el.isConnected)return;state=v;accounts=a.users;render();renderAccounts();}
    $$('[data-vol-tab]',el).forEach(b=>b.onclick=()=>{tab=b.dataset.volTab;$$('[data-vol-tab]',el).forEach(x=>x.setAttribute('aria-selected',String(x===b)));notice(listMsg,'');render();});
    search.oninput=render;status.onchange=render;accountSearch.oninput=renderAccounts;
    $('[data-vol-refresh]',el).onclick=()=>reload().catch(e=>notice(listMsg,e.message,true));
    async function mailAction(action){const output=$('[data-mail-result]',el);output.textContent='Checking…';try{const r=await api('admin/volunteers',{action,confirm:true});output.textContent=r.message;await reload();}catch(e){output.textContent=e.message;await reload().catch(()=>{});}}
    $('[data-mail-check]',el).onclick=()=>mailAction('check_email');
    $('[data-mail-test]',el).onclick=()=>{if(confirm('Send one real test email to the configured sender mailbox?'))mailAction('test_email');};
    form.onsubmit=async e=>{e.preventDefault();const b=e.submitter,fd=new FormData(form),events=fd.getAll('events');if(!events.length){notice(formMsg,'Choose at least one event.',true);return;}b.disabled=true;notice(formMsg,'Sending invitation…');try{const result=await api('admin/volunteers/appoint',{name:fd.get('name'),email:fd.get('email'),phone:fd.get('phone'),events});notice(formMsg,result.message);form.reset();form.onchange();tab='invitations';$$('[data-vol-tab]',el).forEach(x=>x.setAttribute('aria-selected',String(x.dataset.volTab===tab)));status.value='all';await reload();}catch(err){notice(formMsg,err.message,true);await reload().catch(()=>{});}finally{b.disabled=!state.invite_ready;}};
    reload().catch(e=>notice(listMsg,e.message,true));
    const createHost=$('#adminCreateHost')||host; if($('#adminCreateHost'))createHost.innerHTML='';
    const createEl=document.createElement('details');createEl.className='card';createEl.innerHTML=`<summary>Create new event</summary><p>Save a draft, then complete dates and registration settings to publish it.</p><form data-create-event><div class="form-grid"><label>Event name<input name="name" required maxlength="120"></label><label>Category<input name="category" required></label><label>Venue<input name="venue" required></label><label>Start time<input name="time" type="time" required></label><label>Duration<input name="duration" placeholder="60 min" required></label><label>Maximum team size<input name="team" type="number" min="1" max="20" value="1" required></label></div><label>Description<textarea name="description" required maxlength="2000"></textarea></label><button class="gold">Create event</button><p class="error" aria-live="polite"></p></form>`;createHost.append(createEl);
    const cf=$('[data-create-event]',createEl);cf.onsubmit=async e=>{e.preventDefault();const b=e.submitter;b.disabled=true;try{const fields=Object.fromEntries(new FormData(cf));fields.team=Number(fields.team);const created=await api('admin/event/create',fields);window.newEventDraft=created.event.id;toast('Event draft created. Complete its publication settings below.');data=await api('data');$('#adminForm').requestSubmit();}catch(err){$('.error',cf).textContent=err.message;}finally{b.disabled=false;}};
}
function bindRBAC(p) {
    if (p === 'admin' && me.user?.role === 'admin')
        $('#adminForm')?.requestSubmit();
    if (p === 'passport' && ['participant','council'].includes(me.user?.role)) {
        const box = document.createElement('section');
        box.className = 'card form-card';
        box.innerHTML = `<h3>My profile</h3><form><label>Name<input name="name" required value="${esc(me.user.name)}"></label><label>College<input name="college" required value="${esc(me.user.college)}"></label><label>Mobile (optional, international format)<input name="phone" value="${esc(me.user.phone || '')}"></label><button class="gold">Save profile</button><p class="error" aria-live="polite"></p></form>`;
        main.querySelector('.passport')?.after(box);
        const f = $('form', box);
        f.onsubmit = async (e) => {
            e.preventDefault();
            const b = $('button', f);
            b.disabled = true;
            $('.error', f).textContent = '';
            try {
                toast((await api('profile', Object.fromEntries(new FormData(f)))).message);
                me = await api('me');
                await route();
            }
            catch (err) {
                $('.error', f).textContent = err.message;
            }
            finally {
                b.disabled = false;
            }
        };
    }
}

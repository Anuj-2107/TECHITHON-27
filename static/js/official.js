/* University updates: fetch source extracts from the Python service.
 * The official feed is independent from playable games and the managed event catalogue.
 */
function bindOfficialUpdates(pageName) {
    if (!['home', 'events', 'arena', 'academics', 'schedule'].includes(pageName))
        return;
    const section = document.createElement('section');
    section.className = 'wrap official-feed';
    section.innerHTML = `
        <div class="official-feed-head">
            <div>
                <div class="eyebrow">ATHARVA / OFFICIAL WEBSITE</div>
                <h2>University updates</h2>
                <p>Published campus activities, sports, notices and events.</p>
            </div>
            <button type="button" class="outline" data-refresh-official>Refresh updates ↻</button>
        </div>
        <p data-feed-status aria-live="polite">Connecting to official sources…</p>
        <div class="official-feed-grid" data-feed-items></div>
        <p class="muted">Source extracts are not automatically classified as upcoming competitions. Browser games are local recreational activities. Check published event registration details separately.</p>
        <a href="https://atharvauniversity.org/events-at-atharva" target="_blank" rel="noopener noreferrer">Open official event page ↗</a>`;
    main.append(section);
    const status = $('[data-feed-status]', section);
    const grid = $('[data-feed-items]', section);
    const refresh = $('[data-refresh-official]', section);
    let busy = false;
    async function load() {
        if (busy || !section.isConnected)
            return;
        busy = true;
        refresh.disabled = true;
        status.textContent = 'Checking the official university website…';
        try {
            const result = await api('official-updates');
            if (!section.isConnected)
                return;
            grid.innerHTML = '';
            if (!result.items.length) {
                status.textContent = 'Official updates are currently unavailable. No updates have been invented. Please retry or check the original website.';
                return;
            }
            const stale = result.sources.some(source => source.state === 'stale');
            status.textContent = stale ? 'Some sources are unavailable; showing last successfully retrieved content.' : 'Updates retrieved from official university pages (cached for up to five minutes).';
            for (const item of result.items) {
                const card = document.createElement('article');
                card.className = 'card official-update-card';
                const title = document.createElement('h3');
                title.textContent = item.title;
                const desc = document.createElement('p');
                desc.textContent = item.excerpt;
                const date = document.createElement('small');
                date.textContent = 'Retrieved ' + new Date(item.fetched_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) + ' IST · ' + item.state;
                const link = document.createElement('a');
                link.href = item.url;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                link.textContent = 'Read official source ↗';
                card.append(title, desc, date, link);
                grid.append(card);
            }
        }
        catch (error) {
            if (section.isConnected)
                status.textContent = error.message;
        }
        finally {
            busy = false;
            refresh.disabled = false;
        }
    }
    refresh.onclick = load;
    load();
    const timer = setInterval(load, 300000);
    const previousCleanup = cleanup;
    cleanup = () => { clearInterval(timer); previousCleanup(); };
}

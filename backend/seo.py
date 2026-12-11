"""Server-rendered public pages for search engines and no-JavaScript visitors.

The existing hash-based interactive application remains unchanged as the main
experience. Public URLs have real HTML, unique metadata and canonical links.
"""
import html
import json
import os
import re
from urllib.parse import urlsplit
from xml.sax.saxutils import escape as xml_escape
from . import core, catalog


def esc(value):
    return html.escape(str(value or ''), quote=True)


def public_origin():
    """Use a configured public origin, never an untrusted Host header."""
    from .config import resolve_public_origin
    return resolve_public_origin() or ''


def event_records():
    # Snapshot directly from the same database-backed API used by the SPA.
    data, _ = core.handle('/api/data', 'GET', {})
    return data['events']


def event_url(event):
    return '/events/' + event['id']


def sitemap(origin=None):
    base = public_origin() or (origin or '').rstrip('/')
    urls = ['/', '/events'] + [event_url(e) for e in event_records() if e.get('verification') == 'confirmed']
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(f'  <url><loc>{xml_escape(base+url)}</loc></url>' for url in urls) + '\n</urlset>'


def robots():
    # Local previews must not be indexed. Configure an HTTPS origin at deployment.
    origin = public_origin()
    if not origin:
        return 'User-agent: *\nDisallow: /\n'
    return 'User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: '+origin+'/sitemap.xml\n'


def date_text(e):
    dates = e.get('date') or 'Date not announced'
    if e.get('end_date') and e['end_date'] != dates:
        dates += ' – ' + e['end_date']
    return dates + (' · '+e['time']+' IST' if e.get('time') else ' · Time not announced')


LABELS = {'open':'Registration open','closed':'Registration closed','upcoming':'Opening soon','unverified':'Awaiting official verification','unknown':'Deadline not published','unavailable':'Registration unavailable'}


def status(e):
    return LABELS.get(catalog.registration_status(e), 'Registration unavailable')


def deadline_text(value):
    if not value:
        return ''
    try:
        from datetime import datetime
        parsed = datetime.fromisoformat(value)
        return parsed.strftime('%d %B %Y, %I:%M %p IST')
    except ValueError:
        return value


def detail_list(items):
    return '<ul>' + ''.join('<li>' + esc(item) + '</li>' for item in items) + '</ul>'


def listing(e):
    return f'<article class="card"><p class="event-status status-{esc(e.get("registration_status"))}">{esc(status(e))}</p><h2><a href="{esc(event_url(e))}">{esc(e["name"])}</a></h2><p>{esc(e["description"])}</p><p>{esc(date_text(e))} · {esc(e["venue"])}</p><p>{esc(e.get("source_label"))}</p></article>'


def structured(event, origin):
    """Only confirmed events with sourced dates get Event schema markup."""
    if event.get('verification') != 'confirmed' or not event.get('date'):
        return None
    result = {'@context':'https://schema.org','@type':'Event','name':event['name'],'description':event['description'],
              'startDate':event['date']+('T'+event['time']+':00+05:30' if event.get('time') else ''),
              'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
              'location':{'@type':'Place','name':event['venue'],'address':{'@type':'PostalAddress','streetAddress':'Malad-Marve Road, Charkop Naka, Malad West','addressLocality':'Mumbai','addressRegion':'Maharashtra','postalCode':'400095','addressCountry':'IN'}} if event['venue']=='Atharva University, Mumbai' else {'@type':'Place','name':event['venue']},'organizer':{'@type':'Organization','name':event.get('organiser') or 'Atharva event organiser'}}
    if event.get('end_date') and event['end_date'] != event['date']:
        result['endDate'] = event['end_date']
    if origin:
        result['url'] = origin+event_url(event)
    if event.get('source_url'):
        result['sameAs'] = event['source_url']
    return result


def ld_json(value):
    return '<script type="application/ld+json">'+json.dumps(value,ensure_ascii=False).replace('<','\\u003c')+'</script>'


def homepage():
    events = event_records()
    template = (core.ROOT/'templates/index.html').read_text(encoding='utf-8')
    static = '<section class="wrap seo-directory"><h1>Atharva University events &amp; TECHITHON</h1><p>Discover confirmed announcements. Unverified listings remain in administrator review.</p><p><a href="/events">Browse all event dates and registration information</a></p>'+''.join(listing(e) for e in events)+'</section>'
    origin = public_origin()
    canon = f'<link rel="canonical" href="{esc(origin)}/">' if origin else '<meta name="robots" content="noindex, follow">'
    template = template.replace('<!-- PUBLIC_EVENT_CONTENT -->',static).replace('<!-- PUBLIC_CANONICAL -->',canon).replace('<!-- PUBLIC_STRUCTURED_DATA -->',ld_json({'@context':'https://schema.org','@type':'WebSite','name':'Atharva University Events | Student-built portal',**({'url':origin+'/'} if origin else {})}))
    if not origin:
        template=template.replace('<meta name="robots" content="index, follow">','')
    return template


def page(path):
    """Return public directory/event HTML and HTTP status (including real 404s)."""
    events = event_records()
    e = next((x for x in events if event_url(x)==path),None)
    origin = public_origin()
    if path == '/events':
        title = 'Upcoming events & competitions | Atharva University'
        desc = 'Browse Atharva University event dates, registration deadlines, and source information.'
        body = '<h1>Upcoming events &amp; competitions</h1><p>Only reviewed announcements are published. All times are IST.</p>'+''.join(listing(x) for x in events)
        code=200; indexable=True; structured_data=None
    elif e:
        title=e['name']+' | Atharva University events'; desc=e['description']; code=200; indexable=e.get('verification')=='confirmed'; structured_data=structured(e,origin)
        facts = [
            ('Date', date_text(e)),
            ('Venue', e.get('venue')),
            ('Organiser', e.get('organiser')),
            ('Duration / format', e.get('duration')),
            ('Team size', e.get('team_size')),
            ('Eligibility', e.get('eligibility')),
            ('Entry fee', e.get('fee')),
            ('Prize', e.get('prize')),
            ('Registration status', status(e)),
            ('Registration deadline', deadline_text(e.get('registration_end'))),
        ]
        facts = [(label, value) for label, value in facts if value and value != 'Not published']
        body = (
            f'<h1>{esc(e["name"])}</h1><p>{esc(e["description"])}</p><article class="card">'
            f'<h2>Event overview</h2><p>{esc(e.get("details") or e["description"])}</p>'
            f'<h2>Event information</h2><dl class="event-facts">'
            + ''.join(f'<dt>{esc(label)}</dt><dd>{esc(value)}</dd>' for label, value in facts)
            + '</dl>'
        )
        if e.get('eligibility') and e['eligibility'] != 'Not published':
            body += '<h2>Eligibility</h2><p>' + esc(e['eligibility']) + '</p>'
        if e.get('rules'):
            body += '<h2>Rules &amp; guidelines</h2>' + detail_list(e['rules'])
        if e.get('rounds'):
            body += '<h2>Event schedule</h2>' + detail_list(e['rounds'])
        if e.get('judging'):
            body += '<h2>Judging criteria</h2>' + detail_list(e['judging'])
        if e.get('volunteer_contacts'):
            body+='<h3>Event coordinators</h3>'+''.join(f'<p>{esc(x["name"])} · <a href="tel:{esc(x["phone"])}">{esc(x["phone"])}</a> · <a href="mailto:{esc(x["email"])}">{esc(x["email"])}</a></p>' for x in e['volunteer_contacts'])
        if e.get('source_url'):
            body+=f'<p><a href="{esc(e["source_url"])}" rel="noopener noreferrer">Original source ↗</a></p>'
        if catalog.registration_status(e)=='open':
            if e.get('registration_mode')=='external':
                body+=f'<p><a class="btn gold" href="{esc(e["registration_url"])}" rel="noopener noreferrer">Organiser registration ↗</a></p>'
            elif e.get('registration_mode')=='internal':
                body+=f'<p><a class="btn gold" href="/#register/{esc(e["id"])}">Register on this website</a></p>'
        elif catalog.registration_status(e)=='closed' and e.get('registration_url'):
            body+=f'<p>Registration is closed. <a class="btn outline" href="{esc(e["registration_url"])}" rel="noopener noreferrer">View official event details ↗</a></p>'
        body+=f'<p><a href="/#event/{esc(e["id"])}">Open interactive event page ↗</a></p></article>'
    else:
        title='Event not found | Atharva University'; desc='The requested event is unavailable.'; code=404; indexable=False; structured_data=None;body='<h1>Event not found</h1><p>It may have been archived or removed.</p>'
    indexable=indexable and bool(origin)
    meta=f'<meta name="robots" content="{"index, follow" if indexable else "noindex, follow"}"><meta name="description" content="{esc(desc)}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website">'
    if origin and code==200:
        meta+=f'<link rel="canonical" href="{esc(origin+path)}"><meta property="og:url" content="{esc(origin+path)}">'
    if structured_data:
        meta+=ld_json(structured_data)
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>{meta}<link rel="stylesheet" href="/static/css/style.css"><link rel="stylesheet" href="/static/css/motion.css?v=2"><link rel="stylesheet" href="/static/css/refinements.css?v=2"><link rel="stylesheet" href="/static/css/campus.css?v=2"><link rel="stylesheet" href="/static/css/account.css?v=2"><link rel="stylesheet" href="/static/css/gallery.css?v=2"><link rel="stylesheet" href="/static/css/catalogue.css"><link rel="stylesheet" href="/static/css/layout.css?v=3"></head><body><header class="nav"><a class="brand" href="/"><img src="/static/images/atharva-logo.png" alt="Atharva University Mumbai"></a><a class="btn outline" href="/">Interactive homepage</a></header><main class="wrap seo-directory">{body}<p><a href="/events">All events</a> · <a href="/#home">Explore the website</a></p></main><footer><p class="wrap">Student-built portal · Information subject to organiser confirmation.</p></footer></body></html>',code

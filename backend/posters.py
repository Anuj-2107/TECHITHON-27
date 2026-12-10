"""Validated public event posters stored in the same persistent database."""
import base64, binascii, io, json, re, warnings

MAX_BYTES=1024*1024
MAX_REQUEST=1500000
MAX_PIXELS=8_000_000

def migrate(c):
    c.execute('''CREATE TABLE IF NOT EXISTS event_posters(
        event_id TEXT PRIMARY KEY REFERENCES event_catalog(id),
        content TEXT NOT NULL, mime TEXT NOT NULL)''')

def normalize_image(encoded):
    from PIL import Image, ImageOps
    if not isinstance(encoded,str) or len(encoded)>MAX_REQUEST: raise ValueError('Choose a PNG, JPEG or WebP image under 1 MB.')
    try: raw=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error): raise ValueError('Invalid image.') from None
    if not raw or len(raw)>MAX_BYTES: raise ValueError('Choose a PNG, JPEG or WebP image under 1 MB.')
    with warnings.catch_warnings():
        warnings.simplefilter('error',Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>MAX_PIXELS or getattr(im,'is_animated',False):
                raise ValueError('Only still PNG, JPEG or WebP images up to 8 megapixels are supported.')
            im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1600,1600))
            out=io.BytesIO();im.save(out,format='JPEG',quality=85,optimize=True)
    return base64.b64encode(out.getvalue()).decode('ascii')

def service(c,path,method,body,user,events,error):
    if path!='/api/admin/poster' or method!='POST': return None
    if not user or user['role']!='admin': return error('Administrator access required.',403)
    event=body.get('event_id')
    if not isinstance(event,str) or not re.fullmatch('[A-Za-z0-9_-]{1,120}',event) or event not in events: return error('Select a valid event.')
    try: encoded=normalize_image(body.get('image'))
    except (ValueError,OSError,RuntimeError,ImportError,Warning): return error('Image rejected. Use a valid still PNG, JPEG or WebP under 1 MB and 8 megapixels.')
    c.execute('INSERT INTO event_posters(event_id,content,mime) VALUES(?,?,?) ON CONFLICT(event_id) DO UPDATE SET content=excluded.content,mime=excluded.mime',(event,encoded,'image/jpeg'))
    old=c.execute('SELECT payload FROM event_overrides WHERE id=?',(event,)).fetchone()
    payload=json.loads(old[0]) if old else {}; payload['poster_url']='/media/poster/'+event
    c.execute('INSERT INTO event_overrides(id,payload) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',(event,json.dumps(payload)))
    return {'message':'Poster stored in persistent database.','poster_url':payload['poster_url']},200

def public_image(event_id):
    from . import core,catalog
    if not re.fullmatch('[A-Za-z0-9_-]{1,120}',event_id): return None
    with core._request_lock,core.connect() as c:
        catalog.refresh(c,core.DATA,core.EVENTS)
        event=core.EVENTS.get(event_id)
        if not event or event.get('archived') or event.get('verification')!='confirmed' or event.get('poster_url')!='/media/poster/'+event_id: return None
        row=c.execute('SELECT content,mime FROM event_posters WHERE event_id=?',(event_id,)).fetchone()
        return (base64.b64decode(row['content']),row['mime']) if row else None

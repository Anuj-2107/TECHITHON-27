"""Small shared .env reader; values are literal and the last definition wins."""
import os
from pathlib import Path

def read(path):
    path=Path(path)
    result={}
    if path.is_file():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            line=line.strip()
            if not line or line.startswith('#') or '=' not in line: continue
            key,value=line.split('=',1); key=key.strip()
            value=value.strip()
            if len(value)>=2 and value[0]==value[-1] and value[0] in ('"',"'"): value=value[1:-1]
            if key: result[key]=value
    return result

def save(path, values):
    path=Path(path); temp=path.with_name(path.name+'.tmp')
    # Configuration is private; never write its content to logs.
    if any('\n' in str(v) or '\r' in str(v) for v in values.values()): raise ValueError('Configuration values must be single-line.')
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        f.write('# Private TECHITHON configuration. Do not upload or share.\n')
        for k,v in values.items(): f.write(f'{k}={v}\n')
    os.replace(temp,path)

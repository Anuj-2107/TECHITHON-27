"""Run isolated regression tests; never use the live database or send real email."""
import subprocess,sys,os,importlib.util
from pathlib import Path
root=Path(__file__).resolve().parent
names=['check_mail_transport','check_startup','check_public_proxy','check_invitation_lifecycle','check_professional','check_catalogue','check_chat_fallback','check_migration','check_migration_tool','check_database_layer','check_final_security','check_posters','check_vol3_http','check_official','check_source_monitor']
# Ignore private .env and inherited settings in regression tests by using an isolated copy.
import tempfile,shutil
with tempfile.TemporaryDirectory() as td:
    copy=Path(td)/'project';shutil.copytree(root,copy,ignore=shutil.ignore_patterns('.env','.env.tmp','instance','__pycache__','*.pyc','venv','.venv','node_modules','.git','cloudflared.exe'))
    env={k:v for k,v in os.environ.items() if not k.startswith(('TECH_','SMTP_','MAIL_','BREVO_','ADMIN_','GEMINI_','WA_')) and k not in ('SECRET_KEY','PORT','DATABASE_URL','TEST_DATABASE_URL','RENDER','RENDER_EXTERNAL_URL','PGOPTIONS')}
    failed=[]
    if importlib.util.find_spec('flask'):names.extend(['check_wsgi','check_render_origin'])
    else:print('Flask not installed; WSGI test skipped. Public launcher installs dependencies and runs it before exposure.',flush=True)
    for name in names:
        if subprocess.run([sys.executable,str(copy/'tests'/f'{name}.py')],cwd=copy,env=env).returncode:failed.append(name)
    if subprocess.run([sys.executable,str(copy/'tests'/'check_invitation_lifecycle.py'),'--brevo'],cwd=copy,env=env).returncode:failed.append('check_invitation_lifecycle --brevo')
    if shutil.which('node'):
        for name in ('check_frontend','check_levels'):
            if subprocess.run(['node',str(copy/'tests'/f'{name}.js')],cwd=copy,env=env).returncode:failed.append(name)
    else:print('Node not installed; optional JavaScript tests skipped.')
    if failed:raise SystemExit('Failed: '+', '.join(failed))
    print('All executed tests passed. No live data or email was used.')

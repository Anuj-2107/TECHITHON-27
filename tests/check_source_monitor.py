"""Test change tracking with deterministic network doubles; no actual external requests."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as td:
    os.environ['TECH_DB']=str(Path(td)/'monitor.db')
    from backend import core
    from scripts import check_event_sources as monitor
    url=monitor.SOURCES[0]
    with patch.object(monitor,'SOURCES',[url]):
        def run(fingerprint):
            with patch.object(monitor,'check',return_value=fingerprint):
                monitor.run_once()
            with core.connect() as c:return dict(c.execute('SELECT * FROM source_checks').fetchone())
        assert run('v1')['status']=='baseline'
        assert run('v1')['pending_review']==1
        assert run('v2')['status']=='changed'
        with patch.object(monitor,'check',side_effect=OSError('test outage')):monitor.run_once()
        assert run('v2')['pending_review']==1
        with core.connect() as c:c.execute("UPDATE source_checks SET pending_review=0,status='reviewed'")
        assert run('v2')['status']=='unchanged'
    print('PASS: source monitoring baseline, changed page, outage, review persistence and acknowledgement')

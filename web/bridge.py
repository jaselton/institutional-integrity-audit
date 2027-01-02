"""Map public API calls to the browser and adapt PDF.js output to the Python engine."""
import io
import json
import csv
import tempfile
from pathlib import Path
from js import publicRequest
from integrity_audit import http
from integrity_audit.errors import AuditError


def get(url, *, method="GET", payload=None, **kwargs):
    try:
        return json.loads(publicRequest(url, method, json.dumps(payload)))
    except Exception as exc:
        raise AuditError("Public index unavailable or blocked by browser") from exc


# Install before importing modules whose default fetcher is bound at import.
http.request_json = get
from integrity_audit import intake
intake.urlopen = lambda url, **kwargs: io.BytesIO(publicRequest(url,"GET","null").encode())


def read_pdf(self, path, images):
    content = json.loads(self.pdf_content)
    tables = 0
    empty = []
    with tempfile.TemporaryDirectory() as tmp:
        for num, page in enumerate(content['pages'], 1):
            if not page['text'].strip():
                empty.append(num)
            self.scan_text(page['text'], f'Page {num}')
            for i, grid in enumerate(page['tables'], 1):
                tables += 1
                copy = Path(tmp)/f'table-{tables}.csv'
                with copy.open('w',encoding='utf-8',newline='') as f:
                    csv.writer(f).writerows(grid)
                label = f'Page {num}, candidate table {i}'
                self.attempt(label, lambda: self.spreadsheet(copy, label))
    self.add('PDF extraction', f"{len(content['pages'])} pages · {tables} candidate tables",
             {'unread_pages':empty,'limits':'Text and aligned columns only. Verify against original. No OCR.'},
             'gap' if empty else 'checked')
    if not tables:
        self.gap('Table checks','No aligned numeric table found. Try the source spreadsheet.')
    if images:
        pairs = content['pairs']
        self.add('Embedded images',f"{content['compared']} compared · {len(pairs)} candidates · {content['skipped']} skipped",
                 {'pairs':pairs,'limits':'Exact grayscale rotation or reflection only. Inspect captions and controls.'},
                 'review' if pairs else 'gap' if content['skipped'] or content['compared']<2 else 'checked')
    else:
        self.add('Image matching','Off by default. Enable only for approved public panels.',state='off')


class BrowserAudit(intake.Audit):
    pdf = read_pdf

    def gap(self, name, why):
        if name == 'Seeded RNG':
            why = 'Requires rngdetect in the installed toolkit.'
        super().gap(name,why)


def run(params, data):
    p = json.loads(params)
    if p.get('ext')=='.json':
        from integrity_audit.history import attach,combine
        audit = BrowserAudit()
        audit.report.update(subject="Publication history", kind="JSON")
        attach(audit,combine(json.loads(raw) for raw in p['records']))
        return json.dumps(audit.finish(),allow_nan=False)
    if p.get('ext'):
        audit = BrowserAudit()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/('upload'+p['ext'])
            path.write_bytes(data.to_bytes())
            audit.pdf_content = p.get('pdf')
            audit.file(path, False, p.get('images',False))
            return json.dumps(audit.finish(),allow_nan=False)
    return json.dumps(intake.investigate(p['query'],author_id=p.get('author'),grants=p.get('grants',False)),allow_nan=False)

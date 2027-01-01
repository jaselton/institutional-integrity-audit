"""Run against the static build or Pages. Requires Python 3.10+, Playwright and Chrome."""
from pathlib import Path
import sys
import os
import json
import tempfile

from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from tests.xlsx_fixture import write_xlsx

url = sys.argv[1]
with sync_playwright() as p, tempfile.TemporaryDirectory() as folder:
    browser = p.chromium.launch(executable_path=os.environ.get('CHROME'))
    context = browser.new_context(viewport=dict(width=1160,height=880), service_workers='block')
    page = context.new_page()
    errors, requests = [], []
    context.on('request', lambda r: requests.append(r.url))
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_default_timeout(90000)
    page.goto(url)
    expect(page.locator('#submit')).to_be_enabled(timeout=90000)
    print("Ready", page.title(), len(requests), "requests at startup", flush=True)
    page.set_viewport_size({'width':390,'height':844})
    context.set_offline(True)
    requests.clear()
    page.click('#example')
    page.wait_for_selector('#report>details')
    assert '2 compared · 1 candidates' in page.locator('#report').inner_text()
    assert page.evaluate('document.body.scrollWidth')<=390
    page.click('#fileTab')
    book=write_xlsx(Path(folder)/'test.xlsx',{'Sheet':[['stated','plotted'],['7','6']],
            'Binary':[['n','binary mean','sd'],['10','0.20','0.30']]})
    tsv=Path(folder)/'private.tsv'
    tsv.write_text('doi\tstated\tplotted\n10.9999/private-test\t7\t3\n')
    for path, label in [(book,'Binary summary'),(tsv,'Sample counts'),
                        (root/'examples/example-university/data/offset_scale.csv','Spreadsheet checks'),
                        (root/'examples/evidence/practice-paper.pdf','Probability range')]:
        page.set_input_files('#upload',str(path))
        page.click('#submit')
        page.wait_for_selector('#report>details')
        text=page.locator('#report').inner_text()
        assert label in text, text
        with page.expect_download() as download:
            page.get_by_text('Save JSON',exact=True).click()
        d=json.loads(download.value.path().read_text())
        assert d['counts']['review'] and d['sha256'] and d['subject']==path.name
        if path==tsv:
            assert '10.9999/private-test' in json.dumps(d)
            assert not page.locator('#report a').count()
        if path==book:
            assert 'Sample counts' in text
        page.locator('.tools button').first.click()
        assert not page.locator('#report>details[data-state=checked]:visible').count()
        page.get_by_text('Show all',exact=True).click()
        assert page.evaluate('document.body.scrollWidth')<=390
        print(path.suffix,d['counts'],flush=True)
    assert not requests,requests
    assert not errors,errors
    print('No network requests during sample, file checks, filtering or export',flush=True)
    context.set_offline(False)
    page.set_viewport_size({'width':1160,'height':880})
    page.click('#publicTab')
    page.fill('#query','Marie Curie')
    page.click('#submit')
    page.wait_for_selector('.person')
    print('Author matches',page.locator('.person').count(),flush=True)
    page.fill('#query','10.1038/nature12373')
    page.click('#submit')
    page.wait_for_selector('#report>details',timeout=160000)
    title=page.locator('#report h2').inner_text()
    print(title, page.locator('#report').inner_text()[:490],flush=True)
    assert 'thermometry' in title.lower() and 'Public notices' in page.locator('#report').inner_text()
    assert not errors,errors
    browser.close()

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
    assert page.locator('#review').is_visible()
    page.click('#fileTab')
    assert page.locator('#review').is_hidden()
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
        assert page.locator('#review>details').count()==5
        page.click('.nextAction')
        assert not page.locator('#reference').input_value()
        page.click('#inspect')
        assert page.locator('#report>details[open]').count()
        page.fill('#reference','Figure 3')
        page.fill('#observation','Check these rows')
        page.fill('#alternative','Possible rounding')
        for i,key in enumerate(['question','concern'],2):
            page.locator('#review>details>summary').nth(i-1).click()
            if i==2:
                page.select_option('#recipient',label='Provost')
            else:
                for index in range(5):
                    page.select_option('#route',index=index)
                    assert page.locator('#guidance a').count()==int(index>=2)
            page.click('[data-generate='+key+']')
            letter=page.locator('.letter').nth(i-2)
            assert 'Figure 3' in letter.input_value() and 'Possible rounding' in letter.input_value()
            assert path.name not in letter.input_value()
            assert ('Provost' if i==2 else 'NSF oversight') in letter.input_value()
            letter.fill(letter.input_value()+' edited')
            with page.expect_download() as draft_file:
                page.get_by_text('Save draft',exact=True).nth(i-2).click()
            assert draft_file.value.path().read_text().endswith(' edited')
        page.locator('#review>details>summary').nth(3).click()
        assert page.locator('#sources a[rel*=noreferrer]').count()==3
        page.fill('#funding','Synthetic award 123')
        for key,phrase in [('evidence','Figure 3'),('funding','Synthetic award 123')]:
            with page.expect_download() as note_file:
                page.click('[data-save='+key+']')
            assert phrase in note_file.value.path().read_text()
        page.click('#commercial summary')
        from urllib.parse import unquote
        draft=unquote(page.locator('#introEmail').get_attribute('href'))
        assert draft == ('mailto:info@marqueanalytics.com?subject=Integrity Audit - funding review&body='
                         'I used Institutional Integrity Audit and would like to discuss a federal funding review. '
                         'Could we arrange an introductory call?')
        assert 'MaRQUE' not in json.dumps(d)
        page.emulate_media(media='print')
        assert page.locator('#review').is_hidden()
        page.emulate_media(media='screen')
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
    page.set_input_files('#upload',dict(name='example.csv',mimeType='text/csv',buffer=(
        b'test,df1,df2,statistic,p_value,notes\nF,1,87,7.47,0.08,post hoc analyses\nz,,,2.0,.046,marginally significant\n')))
    page.click('#submit')
    page.get_by_text('Check p-values',exact=True).click()
    panel=page.locator('#report>details[open]').first
    assert '0.007598' in panel.inner_text()
    assert 'Review the study plan · 2' in panel.inner_text()
    assert 'Near .05 · 1' in panel.inner_text()
    assert page.evaluate('document.body.scrollWidth')<=390
    assert not requests,requests
    assert not errors,errors
    print('No network requests during sample, file checks, filtering or export',flush=True)
    context.set_offline(False)
    page.set_viewport_size({'width':1160,'height':880})
    page.click('#publicTab')
    page.fill('#query','Marie Curie')
    page.click('#submit')
    page.wait_for_selector('.person')
    assert page.locator('#review').is_hidden()
    print('Author matches',page.locator('.person').count(),flush=True)
    page.fill('#query','10.1038/nature12373')
    page.click('#submit')
    page.wait_for_selector('#report>details',timeout=160000)
    title=page.locator('#report h2').inner_text()
    print(title, page.locator('#report').inner_text()[:490],flush=True)
    assert 'thermometry' in title.lower() and 'Public notices' in page.locator('#report').inner_text()
    assert not errors,errors
    assert page.locator('#review>details').count()==5
    assert page.locator('#introEmail').get_attribute('href').startswith('mailto:info@marqueanalytics.com?')
    browser.close()

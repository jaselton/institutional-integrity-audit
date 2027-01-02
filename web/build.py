"""Build a static, self-contained Pages artifact from an explicit file list."""
from pathlib import Path
from importlib.metadata import distribution
from shutil import copyfile
from zipfile import ZipFile, ZIP_DEFLATED
import defusedxml

web = Path(__file__).resolve().parent
root = web.parent
out = web / 'dist'
out.mkdir(exist_ok=True)
for old in out.iterdir():
    if old.is_file():
        old.unlink()
    else:
        raise RuntimeError('Use a clean web/dist without subdirectories')
modules = web / 'node_modules'
for name in ['pyodide.js','pyodide.asm.js','pyodide.asm.wasm','python_stdlib.zip','pyodide-lock.json']:
    copyfile(modules/'pyodide'/name, out/name)
for name in ['pdf.min.mjs','pdf.worker.min.mjs']:
    copyfile(modules/'pdfjs-dist/legacy/build'/name, out/name)
copyfile(modules/'pdfjs-dist/LICENSE', out/'pdf-LICENSE.txt')
for name in ['pyodide','python']:
    copyfile(web/(name+'-LICENSE'), out/(name+'-LICENSE.txt'))
copyfile(root/'LICENSE',out/'LICENSE.txt')
license_text = distribution('defusedxml').read_text('LICENSE')
assert license_text
(out/'defusedxml-LICENSE.txt').write_text(license_text)
with ZipFile(out/'engine.zip','w',compression=ZIP_DEFLATED) as archive:
    for name in '__init__ history intake significance rng ids review sheets stats grants errors notices xlsx openalex crossref http hygiene io_util'.split():
        archive.write(root/'src/integrity_audit'/f'{name}.py',f'integrity_audit/{name}.py')
    for path in Path(defusedxml.__file__).parent.glob('*.py'):
        archive.write(path,'defusedxml/'+path.name)
    archive.write(web/'bridge.py','bridge.py')
for name in ['index.html','app.js','style.css','worker.js','pdf.mjs','credits.html']:
    copyfile(web/name,out/name)
for name, ext in [('index.html','html'),('app.js','js'),('style.css','css')]:
    path = out/name
    content = path.read_text(encoding='utf-8')
    actions = (root/'src/integrity_audit'/('actions.'+ext)).read_text(encoding='utf-8')
    path.write_text(content.replace('<!-- REPORT_ACTIONS -->', actions) if ext=='html'
                    else content+'\n'+actions, encoding='utf-8')
copyfile(root/'examples/history.json',out/'history.json')
copyfile(root/'examples/evidence/practice-paper.pdf',out/'exercise.pdf')
copyfile(root/'docs/investigation.mp4',out/'investigation.mp4')
copyfile(root/'docs/retraction-checks.mp4',out/'retraction-checks.mp4')
(out/'.nojekyll').touch()

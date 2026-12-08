from pathlib import Path
import hashlib,json,shutil
P=Path(__file__).resolve().parent;W=P/'website';W.mkdir(exist_ok=True)
seal=json.loads((P/'study/seal.json').read_text())
obj=dict(inputs=json.loads((P/'study/inputs.json').read_text()),results=json.loads((P/'results/study.json').read_text()),hashes={**seal['sha256'],'results/study.json':hashlib.sha256((P/'results/study.json').read_bytes()).hexdigest()},upstream=dict(paper='https://www.usenix.org/conference/osdi26/presentation/lechowicz',repository='https://github.com/umass-solar/adaptive-dag',commit='46d3f0441279544e98b684f6bbf89347d5979bca'))
payload=(json.dumps(obj,separators=(',',':'))+'\n').encode();(W/'study.json').write_bytes(payload)
js=(P/'src/app.js').read_text().replace('__PAYLOAD_SHA__',hashlib.sha256(payload).hexdigest());name='app.'+hashlib.sha256(js.encode()).hexdigest()[:16]+'.js'
for f in W.glob('app.*.js'):f.unlink()
(W/name).write_text(js);(W/'index.html').write_text((P/'src/index.html').read_text().replace('__APP__',name));shutil.copy2(P/'src/style.css',W/'style.css')
(W/'404.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found — Signal Unit Bench</title><h1>This channel is not connected.</h1><p><a href="/signal-unit-bench/">Return to Signal Unit Bench</a></p></html>\n')
shutil.copy2(P/'NOTICE.md',W/'NOTICE.md')
print(name,'payload bytes',len(payload),'SHA256',hashlib.sha256(payload).hexdigest())

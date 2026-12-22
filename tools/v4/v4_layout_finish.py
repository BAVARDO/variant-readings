# -*- coding: utf-8 -*-
import json,subprocess,sys,shutil,os
from pathlib import Path
BASE=Path(os.environ.get('CAMWORK_ROOT', r'F:\camwork\工作文件'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent)); pref=sys.argv[1]
q={x['id']:x for x in json.loads((BASE/'团队'/'reaudit_queue.json').read_text(encoding='utf-8'))['queue']}
B=BASE/q[pref]['path'].split('/')[0]
D=json.loads((B/(pref+'_items.json')).read_text(encoding='utf-8'))
name=None
rp=B/(pref+'_layout_report.json')
if rp.exists():
 old=json.loads(rp.read_text(encoding='utf-8'))
 if old.get('pdf'): name=Path(old['pdf']).stem
if not name:
 mm=BASE/'团队'/'v4_names_manual.json'
 if mm.exists():
  name=json.loads(mm.read_text(encoding='utf-8')).get(pref)
if not name: raise SystemExit('no layout name for '+pref)
outdir=Path(os.environ.get('V4_OUT', str(BASE.parent/'v4'/'PDF'))); tlog=Path(os.environ.get('V4_TEXLOG', str(BASE.parent/'v4'/'tex-log')))
report=tlog/(name+'.report.json')
layout=BASE/'脚本'/'layout_gbt_tex.py'
cmd=[sys.executable,str(layout),str(B/(pref+'_items.json')),'--outdir',str(outdir),'--name',name,'--report',str(report)]
print('RUN',cmd,flush=True)
p=subprocess.run(cmd,cwd=str(B),capture_output=True)
print('layout rc', p.returncode); print('out',p.stdout.decode('utf-8','replace')[-800:].encode('ascii','backslashreplace').decode('ascii')); print('err',p.stderr.decode('utf-8','replace')[-500:].encode('ascii','backslashreplace').decode('ascii'))
if p.returncode!=0: print('LAYOUT RC',p.returncode); sys.exit(p.returncode)
# copy tex/log to tex-log
for ext in ('.tex','.log'):
 src=outdir/(name+ext); dst=tlog/(name+ext)
 if src.exists(): shutil.copy2(src,dst)
# QA report
r=json.loads(report.read_text(encoding='utf-8'))
wis=r.get('warnings',[]); mc=r.get('missing_chars',[]); oh=r.get('overfull_hboxes',0)
print('QA',dict(items=r.get('items'),kinds=r.get('kinds'),pages=r.get('pdf_pages'),bytes=r.get('pdf_bytes'),md5=r.get('pdf_md5'),warnings=len(wis),missing=len(mc),overfull=oh))
if wis or mc or oh: raise SystemExit('QA FAIL')

# -*- coding: utf-8 -*-
"""reaudit_apply_v2.py <prefix>: pair_review→sent_align v2, backup *.v1, clear old judg outputs."""
import json,sys,shutil,os
from pathlib import Path
BASE=Path(os.environ.get('CAMWORK_ROOT', r'F:\camwork\工作文件'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
pref=sys.argv[1]
sp=[p for p in BASE.rglob(pref+'_sent_align.json') if 'bak' not in str(p).lower() and p.name==pref+'_sent_align.json']
if not sp: raise SystemExit('sent_align not found '+pref)
B=sp[0].parent
S=json.loads(sp[0].read_text(encoding='utf-8'))
R=json.loads((B/(pref+'_pair_review.json')).read_text(encoding='utf-8'))
by={}
for x in R: by.setdefault(int(x['ch']),{})[x['k']]=x['ans'].strip()
new={}; tbad=0
for ch,v in S.items():
 b={k for k,a in by[int(ch)].items() if not a.startswith('一致')}
 tbad+=len(b)
 pairs=[p for k,p in enumerate(v['pairs']) if k not in b]
 et=sorted(set(range(len(v['TS'])))-{ti for ti,_ in pairs})
 zt=sorted(set(range(len(v['ZS'])))-{zj for _,zj in pairs})
 new[ch]={'pairs':pairs,'et':et,'zt':zt,'TS':v['TS'],'ZS':v['ZS']}
 print('ch',ch,'pairs',len(v['pairs']),'bad',len(b),'->kept',len(pairs),'et',len(v.get('et',[])),'->',len(et),'zt',len(v.get('zt',[])),'->',len(zt))
def v1name(p):
 return p.with_name(p.stem+'.v1'+p.suffix)
for fname in [pref+'_sent_align.json',pref+'_cands.json',pref+'_cand_judg.json',pref+'_gap_recheck.json',pref+'_numcands_sent.json',pref+'_num_judg_sent.json',pref+'_numverify.json',pref+'_para_align.json',pref+'_items.json',pref+'_gap_manual_exclude.json',pref+'_numverify_manual_exclude.json',pref+'_layout_report.json']:
 p=B/fname
 if p.exists() and not v1name(p).exists(): shutil.copy2(p,v1name(p))
(B/(pref+'_sent_align.v1.json')).write_text(json.dumps(S,ensure_ascii=False),encoding='utf-8')
(B/(pref+'_sent_align.json')).write_text(json.dumps(new,ensure_ascii=False),encoding='utf-8')
for fname in [pref+'_cand_judg.json',pref+'_gap_recheck.json',pref+'_numcands_sent.json',pref+'_num_judg_sent.json',pref+'_numverify.json']:
 p=B/fname
 if p.exists(): p.unlink()
for fname in [pref+'_gap_manual_exclude.json',pref+'_numverify_manual_exclude.json']:
 (B/fname).write_text('{}',encoding='utf-8')
print('v2 written, old judg cleared, backups *.v1; total invalid',tbad)

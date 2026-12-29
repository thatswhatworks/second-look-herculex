"""Create public-format dummy scans and native HerculeX pages with sparse or long navigation lists."""
import json,os,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw

import tempfile

# Run this beside viewer_page.py, with HERCULEX pointing to the native
# executable and HX pointing to its checkout. No existing data is used.
cand=Path(__file__).resolve().parent
os.environ['BIN']=str(Path(os.environ['HERCULEX']).resolve())
if 'HX' not in os.environ:
    raise SystemExit('Set HX to the local HerculeX checkout.')
failures=[]
def runscan(name,n,target):
 level=o/'unwrapping'/'level'/name/'scan'
 (level/'sheet').mkdir(parents=True,exist_ok=True)
 pieces=[]
 pitch=.15
 for i in range(1,n+1):
  size=150 if i==target else 160
  group=1 if name=='gaps' else i
  unit=f'u{i}'
  d=level/'faces/level-0'/unit
  d.mkdir(parents=True,exist_ok=True)
  face=Image.new('L',(size,size),130)
  ImageDraw.Draw(face).rectangle((8,8,22,35),fill=105)
  ink=Image.new('L',(size,size),0)
  if i==target:ImageDraw.Draw(ink).rectangle((33,33,70,46),fill=252)
  f=d/f'piece-{i:04d}'
  face.save(str(f)+'.png'); ink.save(str(f)+'-taught.png')
  Path(str(f)+'-taught-side.json').write_text(json.dumps(dict(written='near',near=.002 if i==target else 0,far=0,scrambled=0,fibres=dict(face='near'))))
  pieces.append(dict(piece=i,unit=unit,group=group,area=(size*pitch)**2,x_mm=(i-1)*28.,y_mm=0,width_mm=size*pitch,height_mm=size*pitch,um=pitch,stride=1,flip_rows=False,flip_cols=False))
 (level/'sheet/layout.json').write_text(json.dumps(dict(pieces=pieces)))
 result=W/(name+'-results')
 cmd=[sys.executable,cand/'second_look.py','herculex',level,'--out',result,'--pictures','0']
 subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL)
 f=result/'second-look.json'
 picks=json.loads(f.read_text())['second_look']
 print(name,'selected',[(p['unit'],p['piece'],p['x_mm'],p['y_mm']) for p in picks])
 assert [r['piece'] for r in picks]==[target]
 def generate(prefix,units):
  p=sheets/prefix
  subprocess.run([os.environ['BIN'],'viewer.sheet_tiles',name,'scan',str(pitch),prefix,'sheet,taught','--review-surface','s']+(['--units',units] if units else []),cwd=os.environ['HX'],check=True,stdout=subprocess.DEVNULL)
  placeFile=(p if units else level/'sheet')/'placed.json'
  doc=json.loads(placeFile.read_bytes());placed=doc['pieces']
  actual=[(x['unit'],x['piece']) for x in placed]
  page=json.loads((p/'index.html').read_text().split('const M = ')[1].split(',\n            TOP = 32,')[0])
  included=(picks[0]['unit'],target) in actual
  print(prefix,'native placement count:',len(placed),'target in placements:',included,'M.places count:',len(page['places']),'last:',page['places'][-1])
  decision=subprocess.run([sys.executable,cand/'viewer_page.py',level,f,p],capture_output=True,text=True)
  print(' ', 'Accepted' if not decision.returncode else 'Rejected',decision.stderr.strip()[:290], 'Expected:','accept' if included else 'reject')
  written=(p.parent/(p.name+'-second-look')/'index.html').is_file()
  correct=(written==(decision.returncode==0)==included and 'Traceback' not in decision.stderr
           and (included or 'Nothing was written' in decision.stderr))
  print(' ', 'PASS' if correct else 'DISAGREEMENT')
  if not correct:failures.append(prefix)
  if prefix=='gapsfull':
   base=json.loads(f.read_bytes())
   row=dict(picks[0],original_rank=1)
   saved=dict(tool='second-look-review',mode='herculex',private_shortlist=True,
              practice=True,second_look=[row])
   def check_import(label,doc,expect):
    # Give each attempt its own companion page and the same native template.
    page_dir=sheets/label
    page_dir.mkdir()
    (page_dir/'index.html').write_bytes((p/'index.html').read_bytes())
    e=W/(label+'.json')
    e.write_text(json.dumps(doc))
    trial=subprocess.run([sys.executable,cand/'viewer_page.py',level,e,page_dir,
                          '--source-run',result],capture_output=True,text=True)
    wrote=(sheets/(label+'-second-look')/'index.html').is_file()
    ok=wrote==expect==(trial.returncode==0) and 'Traceback' not in trial.stderr
    print('  ',label,'PASS' if ok else 'DISAGREEMENT')
    if not ok:failures.append(label)
   check_import('valid',saved,True)
   check_import('mixed',dict(base,private_shortlist=True),False)
   check_import('fractional',dict(saved,second_look=[dict(row,piece=target+.5)]),False)
   check_import('missingwidth',dict(saved,second_look=[dict(row,width_mm=None)]),False)
   check_import('missingx',dict(saved,second_look=[dict(row,x_mm=None)]),False)
 generate(name+'full',None)
 if n==3:generate(name+'outer','u1,u3')

if __name__=='__main__':
 with tempfile.TemporaryDirectory(prefix="second-look-native-") as td:
  W=Path(td).resolve()
  for name in ('OUTPUTS','LIBRARY','DATA'):
   d=W/name.lower()
   d.mkdir()
   os.environ['HERCULEX_'+name]=str(d)
  o=W/'outputs'
  sheets=o/'website/sheets'
  runscan('gaps',3,2)
  runscan('many',201,201)
 if failures:raise SystemExit('Regression failures: '+', '.join(failures))

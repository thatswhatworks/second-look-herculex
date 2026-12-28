"""Checks of inputs, missing scores, run records and safe saving, on generated images."""
import sys,json,subprocess,unittest,tempfile,hashlib
from unittest import mock
from pathlib import Path
import numpy as np,tifffile
from PIL import Image
ROOT=Path(__file__).resolve().parent
import second_look as sl
class Integrated(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.t=Path(folder.name)
    def cmd(self,args,fail=None,dest='out'):
        dst=self.t/dest
        r=subprocess.run([sys.executable,'-B',ROOT/'second_look.py',*map(str,args),'--out',dst],text=True,capture_output=True)
        if fail:
            self.assertNotEqual(r.returncode,0)
            self.assertIn(fail,r.stderr);self.assertNotIn('Traceback',r.stderr)
            return
        self.assertEqual(r.returncode,0,r.stderr)
        return json.loads((dst/'second-look.json').read_text()),r.stdout
    def surf(self,a,b=None,um=2.401):
        d=self.t
        for n in 'xyz':tifffile.imwrite(d/(n+'.tif'),np.ones((67,67),np.float32))
        np.save(d/'a.npy',a)
        args=['surface','--prediction',d/'a.npy','--tifxyz',d,'--um',um,'--shape','small-square']
        if b is not None:np.save(d/'b.npy',b);args+=['--other-side',d/'b.npy']
        return args
    def test_row(self):
        a=np.zeros((4288,4288),np.float16);a[:4]=.65;a[0]=np.nan;a[500:850,800:1200]=.95
        b=a.copy();b[0]=1
        d,s=self.cmd(self.surf(a,b))
        m=d['summary'];r=d['second_look'][0]
        self.assertEqual(m['this_side'],m['other_side'])
        self.assertEqual(r['here'],r['other']);self.assertNotIn('stronger overall',s)
    def test_disjoint_blocks(self):
        images=[]
        for j in (0,1):
            block=np.full(16,np.nan,np.float16);block[j*7:j*7+9]=0
            a=np.tile(block.reshape(4,4),(1072,1072))
            for i in (range(7) if j==0 else range(9,16)):
                y,x=divmod(i,4);a[400+y:1200:4,400+x:1200:4]=.98
            images.append(a)
        d,s=self.cmd(self.surf(*images));m=d['summary'];r=d['second_look'][0]
        self.assertAlmostEqual(m['other_side_comparable'],2/9,4);self.assertIsNone(m['other_side'])
        self.assertAlmostEqual(r['comparable'],2/9,4);self.assertIsNone(r['other'])
    def test_edges(self):
        a=np.zeros((4288,4288),np.float16);a[:2]=np.nan;a[1000:1400,900:1600]=.9
        args=self.surf(a)
        for v in ([],['--views',2]):
            d,s=self.cmd(args+v+['--max-area-cm2',1.0592],dest='cap'+str(len(v)))
            self.assertFalse(d['second_look'])
        d,s=self.cmd(args+['--max-area-cm2',1.06])
        self.assertAlmostEqual(d['second_look'][0]['valid_area_cm2_exact'],4286*4288*(.002401**2)/100,10)
    def test_reuse(self):
        a=np.zeros((500,500),np.float32);a[50:100,50:150]=.95
        args=self.surf(a,um=50)
        self.cmd(args+['--pictures',1]);dest=self.t/'out'
        extra=dest/'unrelated.txt';extra.write_text('preserve')
        self.cmd(args,fail='--replace')
        self.cmd(args+['--replace'])
        self.assertFalse((dest/'place-01.png').exists());self.assertEqual(extra.read_text(),'preserve')
        link=dest/'place-02.png';link.symlink_to(extra)
        self.cmd(args+['--replace'],fail='link');self.assertTrue(link.is_symlink())
    def test_protect_unowned(self):
        a=np.zeros((500,500),np.float32);a[50:100,50:150]=.95
        args=self.surf(a,um=50)
        self.cmd(args);extra=self.t/'out/place-99.png';extra.write_bytes(b'keep')
        self.cmd(args+['--replace'],fail='changed results')
        self.assertEqual(extra.read_bytes(),b'keep')
        other=self.t/'old';other.mkdir();(other/'place-01.png').write_bytes(b'keep')
        self.cmd(args+['--replace'],dest='old',fail='no run.json')
        self.assertEqual((other/'place-01.png').read_bytes(),b'keep')
    def test_mask(self):
        a=np.zeros((500,500),np.float32);a[50:100]=1
        self.cmd(self.surf(a,um=50),fail='mask')
        a[100:110]=np.nan
        self.cmd(self.surf(a,um=50),fail='mask')
        self.cmd(self.surf(np.zeros_like(a),um=50))
    def test_no_hard_links(self):
        a,b=self.t/'a',self.t/'b';a.write_bytes(b'new')
        with mock.patch('os.link',side_effect=OSError(45,'not supported')):
            sl.put(a,b);self.assertEqual(b.read_bytes(),b'new')
            b.write_bytes(b'keep')
            with self.assertRaises(FileExistsError):sl.put(a,b)
            self.assertEqual(b.read_bytes(),b'keep')
            with mock.patch('shutil.copyfileobj',side_effect=OSError(28,'full')):
                with self.assertRaises(OSError):sl.put(a,self.t/'c')
        self.assertFalse((self.t/'c').exists())
    def test_short_surface(self):
        a=np.zeros((250,500),np.float32);a[50:100,50:150]=.95
        args=self.surf(a,um=50)
        for n in 'xyz':tifffile.imwrite(self.t/(n+'.tif'),np.ones((50,100),np.float32))
        d,msg=self.cmd(args[:-1]+['square'])
        self.assertIn('nothing was checked',msg);self.assertFalse(d['second_look'])
        d,msg=self.cmd(args,dest='small');self.assertNotIn('nothing was checked',msg);self.assertTrue(d['second_look'])
    def test_ct_message(self):
        a=np.zeros((500,500),np.float32);a[50:100,50:150]=.95
        args=self.surf(a,um=50);self.cmd(args+['--ct-crop',self.t/'a.npy'],fail='CT crop is the same file')
    def hx(self,h=420,plain=False):
        t=self.t/'PHercFake/scanZ';unit=t/'faces/level-0/u';unit.mkdir(parents=True);(t/'sheet').mkdir()
        ink=np.zeros((h,520),'uint8');ink[40:95,100:160]=240
        Image.fromarray(np.full_like(ink,120)).save(unit/'piece-0001.png')
        Image.fromarray(ink).save(unit/('piece-0001-ink.png' if plain else 'piece-0001-taught.png'))
        (unit/'piece-0001-taught-side.json').write_text(json.dumps(dict(written='near',far=.02)))
        (t/'sheet/layout.json').write_text(json.dumps(dict(pieces=[dict(unit='u',piece=1,area=520*h*.05**2,x_mm=0,y_mm=0,width_mm=26.,height_mm=h*.05,um=.05,stride=1)])))
        return ['herculex',t]
    def test_short(self):
        args=self.hx(280);d,msg=self.cmd(args)
        self.assertIn('nothing was checked',msg.lower())
        d,msg=self.cmd(args+['--shape','auto'],dest='auto')
        self.assertEqual(d['second_look'][0]['shape'],'strip')
    def test_plain(self):self.cmd(self.hx(plain=True),fail='plain ink')
    def test_missing(self):
        d,msg=self.cmd(self.hx()+['--checks']);r=d['second_look'][0]
        self.assertIn('scrambled check is missing',r['warning']);self.assertIn("this side's score is missing",r['warning'])
        self.assertEqual(r['checks']['scrambled_depth']['status'],'not_checked')
        self.assertNotIn('higher',r['warning']);self.assertIsNone(r['here'])
        self.assertNotIn('quiet',r['why'])
    def test_metadata(self):
        d,msg=self.cmd(self.hx())
        p=self.t/'out/run.json';m=json.loads(p.read_text())
        self.assertNotIn(str(self.t),p.read_text());self.assertEqual((m['scroll'],m['scan']),('PHercFake','scanZ'))
        for name,digest in m['files'].items():self.assertEqual(hashlib.sha256((p.parent/name).read_bytes()).hexdigest(),digest)
if __name__=='__main__':unittest.main(verbosity=2)

import os,sys,unittest,tempfile,types,contextlib,io
from pathlib import Path
from unittest.mock import patch,Mock
import numpy as np
import device,flow

class Tests(unittest.TestCase):
    def simulate(self,widths):
        m=flow.Flow()
        a=np.zeros((64,96),np.int16)
        for i in range(100):
            if i>=30:a[:,:widths[i%len(widths)]]^=200
            m.update(a,i*.1)
        return m
    def test_scoring(self):
        static=self.simulate([0]);steady=self.simulate([7]);jerky=self.simulate([0,15])
        print('static/steady/jerky',[(round(t.qi,2),round(t.stability,2)) for t in (static,steady,jerky)])
        self.assertEqual(static.qi,0);self.assertGreater(steady.qi,0)
        self.assertGreater(steady.stability,jerky.stability)
        self.assertGreater(steady.stability,90)
    def test_preview(self):
        clock=[0]
        screen=Mock()
        cam=Mock()
        def read():
            clock[0]+=0.05
            return Mock()
        cam.read.side_effect=read
        maix=Mock()
        maix.display.Display.return_value=screen
        maix.camera.Camera.return_value=cam
        maix.image.image2cv.return_value=np.zeros((480,640,3),np.uint8)
        maix.app.need_exit.return_value=False
        output=io.StringIO()
        with patch.dict(sys.modules,maix=maix),patch.object(flow.time,'monotonic',lambda:clock[0]),contextlib.redirect_stdout(output):
            self.assertEqual(flow.run(),0)
            cam.read.side_effect=RuntimeError('camera busy')
            self.assertEqual(flow.run(),1)
        self.assertIn('camera busy',output.getvalue())
        print('simulated frames:',screen.show.call_count)
        self.assertGreaterEqual(screen.show.call_count,1200)
    def test_ownership(self):
        with patch.object(device,'units',return_value=['launcher.service']),patch.object(device,'active',return_value=True),patch.object(device,'group',return_value='/system.slice/launcher.service'),patch.object(device,'processes') as p:
            p.return_value=[('50','launcher',['/system.slice/launcher.service'],{'/dev/fb0'})]
            self.assertEqual(device.plan(),'launcher.service')
            p.return_value.append(('100','python',['/other'],{'/dev/video0'}))
            self.assertRaises(RuntimeError,device.plan)
    def test_recovery(self):
        for mode in ('success','failure','manual','exception'):
            with tempfile.TemporaryDirectory() as tmp,patch.object(device,'state',Path(tmp)/'record'),patch.object(device,'stopfile',Path(tmp)/'stop'),patch.object(device,'record'),patch.object(device,'locked'),patch.object(device,'plan',return_value='launcher.service'),patch.object(device,'processes',return_value=[]),patch.object(device.signal,'signal'),patch.object(device,'active',side_effect=[False,False,True]),patch.object(device.sp,'run') as run,patch.object(device.sp,'Popen') as popen:
                child=popen.return_value
                child.returncode=0 if mode=='success' else 1
                child.poll.return_value=child.returncode
                if mode=='exception':popen.side_effect=RuntimeError('missing')
                if mode=='manual':
                    def cancel(*a,**k): device.stopfile.touch();return child
                    popen.side_effect=cancel
                    child.poll.return_value=None
                if mode=='exception':self.assertRaises(RuntimeError,device.session)
                else:self.assertEqual(device.session(),2 if mode=='manual' else child.returncode)
                if mode=='manual':child.terminate.assert_called_once()
                self.assertEqual([v.args[0][1] for v in run.call_args_list],['stop','start'])
                self.assertFalse(device.state.exists())
if __name__=='__main__':unittest.main()

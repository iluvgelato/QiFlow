"""Motion game. No images leave process memory."""
import time, math, statistics
from collections import deque
import numpy as np

class Flow:
    def __init__(self):
        self.prev = None
        self.history = deque(maxlen=20)
        self.noise = []
        self.qi = self.stability = self.rate = 0.
        self.start = None

    def update(self, gray, now):
        if self.start is None:
            self.start = self.last = now
            self.prev = gray.copy()
            return
        dt = now - self.last
        if dt < .095:
            return
        delta = gray.astype(np.int16) - self.prev
        self.prev, self.last = gray.copy(), now
        if dt > .45:
            self.history.clear()
            self.rate = self.stability = 0.
            return
        fraction = float(np.mean(np.abs(delta - np.median(delta)) > 21))
        if now-self.start < 3:
            self.noise.append(fraction)
            return
        threshold = .004 + min(.05, 1.6*statistics.median(self.noise or [0]))
        speed = max(0., fraction-threshold) * .1/dt
        self.history.append(min(1.5, speed/.12))
        self.rate = min(1.,speed/.12)
        avg = statistics.mean(self.history)
        if avg < .04 or len(self.history)<5 or not self.rate:
            self.stability = 0.
        else:
            self.stability = 100*max(0.,1-statistics.pstdev(self.history)/avg)
        self.qi += 10*dt*self.rate

def run(seconds=60):
    from maix import camera,display,image,app
    flow=Flow()
    frames=0
    stage='display init'
    start=time.monotonic()
    try:
        screen=display.Display()
        stage='camera init'
        cam=camera.Camera(640,480)
        start=report=time.monotonic()
        white,black=image.COLOR_WHITE,image.COLOR_BLACK
        gold=image.COLOR_YELLOW
        print('PREVIEW READY | Hold still for 3 seconds',flush=True)
        while not app.need_exit():
            now=time.monotonic()
            elapsed=now-start
            if elapsed>=seconds:break
            stage='camera read'
            pic=cam.read()
            if pic is None:raise RuntimeError('No frame returned')
            stage='motion analysis'
            if flow.start is None or now-flow.last>=.095:
                pixels=image.image2cv(pic,False,True)
                gray=pixels[76:396:5,80:560:5,:3].mean(axis=2).astype(np.int16)
                flow.update(gray,now)
            stage='draw'
            cue='HOLD STILL' if elapsed<3 else ('MOVE YOUR HANDS' if flow.rate==0 else ('STEADY FLOW' if flow.stability>=70 else 'SMOOTH YOUR PACE'))
            pic.draw_rect(0,0,640,59,black,-1)
            pic.draw_string(16,13,'QI FLOW',gold,1.7)
            pic.draw_string(190,17,cue,white,1.2)
            pic.draw_string(560,14,'%02ds'%math.ceil(seconds-elapsed),white,1.4)
            pic.draw_rect(80,76,480,320,white,2)
            pic.draw_rect(0,410,640,70,black,-1)
            for x,label,amount in [(20,'QI   %.1f'%flow.qi,flow.rate),(340,'STABILITY   %d%%'%flow.stability,flow.stability/100)]:
                pic.draw_string(x,416,label,white,1.35)
                pic.draw_rect(x,455,280,12,white,1)
                if amount>.01:pic.draw_rect(x+1,456,int(278*amount),10,gold,-1)
            stage='screen output'
            screen.show(pic)
            frames+=1
            if now-report>=5:
                print('t=%.1f frames=%d qi=%.1f stability=%.0f%%'%(elapsed,frames,flow.qi,flow.stability),flush=True)
                report=now
        if time.monotonic()-start < seconds-.1:
            print('Exited early by device',flush=True)
            return 2
        if not frames: return 3
        return 0
    except Exception as err:
        print('ERROR',stage,type(err).__name__,str(err)[:180],flush=True)
        return 1
    finally:
        print('FINAL frames=%d elapsed=%.2f qi=%.1f stability=%.0f%%'%(frames,time.monotonic()-start,flow.qi,flow.stability),flush=True)

if __name__=='__main__':
    raise SystemExit(run())

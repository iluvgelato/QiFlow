"""Device-side controller. Run from a private, project-only directory."""
import os, re, sys, time, signal, subprocess as sp, platform, shutil, fcntl
from pathlib import Path
from importlib import metadata
os.chdir(Path(__file__).resolve().parent)
os.umask(0o077)
state=Path('restore.unit')
stopfile=Path('stop.request')
log=Path('session.log')
def call(*args):
    return sp.run(args,stdout=sp.PIPE,stderr=sp.DEVNULL,text=True,timeout=12).stdout.strip()
def units():
    return [x.split()[0] for x in call('systemctl','list-units','--type=service','--no-legend','--plain','--all').splitlines() if x.strip()]
def active(unit):
    return call('systemctl','is-active',unit)=='active'
def group(unit):
    return call('systemctl','show','-p','ControlGroup','--value',unit)
def processes():
    result=[]
    for p in Path('/proc').glob('[0-9]*'):
        try:
            name=(p/'comm').read_text().strip()
            groups=[x.split(':',2)[-1] for x in (p/'cgroup').read_text().splitlines()]
            nodes=set()
            for fd in (p/'fd').iterdir():
                try:dest=os.readlink(fd)
                except OSError:continue
                if re.match(r'^/dev/(?:video\d|fb\d|dri/card|v4l-subdev|media\d|ax[_-]?(?:vin|venc|vdec|vo|isp|mipi|sys|ivps))',dest,re.I):nodes.add(dest)
            if nodes or re.search('launch|maix|cpm|harness',name,re.I):
                result.append((p.name,name,groups,nodes))
        except OSError:continue
    return result
def inspect():
    print('OS:',platform.platform(),platform.machine(),call('lsb_release','-ds'))
    print('Python:',sys.executable,platform.python_version())
    print('MaixPy:',call(sys.executable,'-c','import maix;print(getattr(maix,"__version__","unknown"))') or 'import failed')
    print('Relevant packages:',[d.metadata.get('Name','')+' '+d.version for d in metadata.distributions() if re.search('maix|cpm|harness',d.metadata.get('Name',''),re.I)])
    print('Free MiB:',shutil.disk_usage('.').free//1048576)
    for directory in ('/maixapp/apps','/maixapp','/opt','/usr/local/bin'):
        p=Path(directory)
        if p.is_dir():print(directory,sorted(x.name for x in p.iterdir() if (directory=='/maixapp/apps' and x.is_dir()) or re.search('maix|cpm|harness|launch',x.name,re.I)))
    print('Services:',[s for s in units() if re.search('launch|maix|cpm|harness',s,re.I)])
    for pid,name,groups,nodes in processes():print('Owner/candidate:',pid,name,groups,sorted(nodes))
    print('Session:',call('systemctl','is-active','pinea-qi-preview.service'),'restore pending:',state.exists())
def allowed(u):
    return bool(re.fullmatch(r'(?:(?:maix(?:cam2?|app)?|pinea(?:cam)?)[_-]?)?launcher(?:[_-]?daemon)?\.service',u,re.I))
def plan():
    procs=processes()
    candidates=[s for s in units() if allowed(s) and active(s)]
    if not candidates and not procs:return None
    if len(candidates)!=1:raise RuntimeError('No unique managed launcher. Run status and check ownership. Nothing stopped.')
    unit=candidates[0]
    cg=group(unit)
    if not cg or cg=='/':raise RuntimeError('Unknown service control group')
    owns=False
    for pid,name,groups,nodes in procs:
        launcher=name.lower() in ('launcher','launcher_daemon','maix_launcher','maix-launcher','maixcam-launch','maixcam-launche')
        if nodes and (not launcher or cg not in groups):raise RuntimeError('Camera/display busy: '+name+' PID '+pid+'. Return to home screen.')
        if launcher and cg in groups and nodes:owns=True
    if not owns:raise RuntimeError('Cannot verify launcher hardware ownership. Left running. Check status.')
    return unit
def restore():
    if not state.exists():return
    u=state.read_text().strip()
    if not allowed(u):raise RuntimeError('Invalid recovery record')
    if not active(u):sp.run(['systemctl','start',u],timeout=25,check=True)
    if not active(u):raise RuntimeError('RESTORE FAILED: '+u)
    state.unlink()
    print('RESTORED',u,flush=True)
def record():
    f=Path('session.log').open('a',buffering=1)
    os.dup2(f.fileno(),1);os.dup2(f.fileno(),2)
def locked():
    f=open('session.lock','a')
    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    return f
def finish_child(proc):
    if proc.poll() is None:
        proc.terminate()
        try:proc.wait(4)
        except sp.TimeoutExpired:proc.kill();proc.wait()
def session():
    lock=locked()
    record()
    print(time.strftime('%F %T'),'START',flush=True)
    if state.exists():raise RuntimeError('Previous recovery pending. Use stop first.')
    cancelled=[False]
    def cancel(*_):cancelled[0]=True
    for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(sig,cancel)
    proc=None
    try:
        unit=plan()
        if cancelled[0] or stopfile.exists():return 2
        if unit:
            print('Verified owner:',unit,flush=True)
            state.write_text(unit)
            sp.run(['systemctl','stop',unit],check=True,timeout=20)
            if active(unit):raise RuntimeError('Launcher still active')
        if any(r[3] for r in processes()):raise RuntimeError('Hardware occupied after preflight')
        if cancelled[0] or stopfile.exists():return 2
        proc=sp.Popen([sys.executable,'-u','flow.py'])
        end=time.monotonic()+82
        while proc.poll() is None:
            if cancelled[0] or stopfile.exists():
                print('STOP requested',flush=True);return 2
            if time.monotonic()>end:raise TimeoutError('Camera timeout')
            time.sleep(.25)
        return proc.returncode
    finally:
        try:
            if proc:finish_child(proc)
        finally:
            restore()
            print('SESSION END',flush=True)
def main(action):
    if action=='status':inspect()
    elif action=='session':return session()
    elif action=='recover':
        lock=locked()
        record()
        restore()
    elif action=='stop':
        stopfile.touch()
        for _ in range(140):
            try:lock=locked();break
            except BlockingIOError:time.sleep(.5)
        else:raise RuntimeError('Recovery still in progress. Check logs.')
        restore()
        print('Stopped. No pending recovery.')
    elif action=='start':
        lock=locked()
        if state.exists():raise RuntimeError('Run stop first')
        if not Path('/run/systemd/system').is_dir():raise RuntimeError('No systemd; not changing device state')
        sp.run([sys.executable,'-c','from maix import camera, display, image, app;import numpy;assert hasattr(image,"image2cv")'],check=True)
        stopfile.unlink(missing_ok=True)
        path=str(Path('device.py').resolve())
        lock.close()
        return sp.run(['systemd-run','--wait','--collect','--unit=pinea-qi-preview','--property=RuntimeMaxSec=120','--property=TimeoutStopSec=40','--property=ExecStopPost='+sys.executable+' '+path+' recover',sys.executable,path,'session']).returncode
    else:raise ValueError('Unknown action')
if __name__=='__main__':sys.exit(main(sys.argv[1]))

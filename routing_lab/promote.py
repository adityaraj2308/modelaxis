"""Operator-only signing. Refuse failed primary gates. Run on a trusted offline copy."""
from final import *
from app.quality import load
import getpass,hmac,re
def assess(summary):
    s=summary['strategies']['semantic']
    anchor=summary['strategies'][B]
    floor=s['accuracy'][0] if s['accuracy'] else 0
    advantage=s['delta_success'][1]>0 or (s['coverage'][0]==anchor['coverage'][0] and s['delta_ms'][2]<0 and s['delta_success'][1]>=-.02)
    return dict(n=60,accuracy=floor,coverage=s['coverage'][0],advantage=advantage)

if __name__=='__main__':
    verify()
    # Recompute from the locked decisions and raw completions, never trust an edited summary.
    import subprocess
    subprocess.run([sys.executable, str(D/'score.py')], check=True)
    summary=read(OUT/'summary.json')
    gate=assess(summary)
    print(gate)
    if gate['coverage']<.8 or gate['accuracy']<=.9 or not gate['advantage']:
        raise SystemExit("Research only. No signature issued.")
    if '--approve' not in sys.argv:raise SystemExit('Require explicit offline approval.')
    if not re.fullmatch('[a-zA-Z0-9_-]{1,60}',policy['version']):raise ValueError()
    policy['evaluation']=gate
    # No unobserved model can become a fallback.
    for name,m in policy['models'].items():
        m['qualified']=bool(summary['strategies']['semantic']['distribution'].get(name)) and m['calibration_n']>=20
    blob=json.dumps(policy,sort_keys=True).encode()
    key=getpass.getpass("Dedicated signing key: ").encode()
    sig=hmac.digest(key,blob,'sha256').hex()
    load(blob,sig,key,policy['version'])
    dest=Path('../approved')
    dest.mkdir(exist_ok=True)
    for ext,data in [('json',blob),('mac',sig.encode())]:
        with (dest/(policy['version']+'.'+ext)).open('xb') as f:f.write(data)

"""Prepare the 1.5.1 beta frontend with the matching resource set. No game tree is modified."""
import sys,shutil,zlib,struct,json,re,hashlib,os,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
payload=root/'Payload'
def digest(path):
    with path.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()
def prepare_payload(base):
    entries=(root/'src/overlay-files.inc').read_text('utf-8-sig')
    expected={n:h for n,h,i in re.findall(r'\{"([^"]+)", "([a-f0-9]{64})", \w+, (\d+),',entries) if int(i)}
    classic=(root/'src/classic.inc').read_text('utf-8-sig')
    expected.update({'Classic/'+n:h for n,h,i in re.findall(r'\{"([^"]+)", "([a-f0-9]{64})", \w+, (\d+),',classic) if int(i)})
    resources=set(re.findall(r'RCDATA "Payload/([^"]+)"',(root/'payload.rc').read_text('utf-8-sig')))
    if len(resources)!=14 or set(expected)!=resources:
        raise ValueError('Resource map and payload hashes do not match.')
    # Reject stale or mixed input before replacing any existing file.
    stale=[]
    for name,sha in expected.items():
        src=base/'Payload'/name
        if not src.is_file() or digest(src)!=sha:
            raise ValueError(f'1.5.1 beta requires the updated payload for PGST 1.0.2. Check {name}.')
        out=payload/name
        if out.exists():
            current=digest(out)
            if current==sha:
                continue
            legacy={'SenkoNames_P.utoc':'d35fdaff1f7fedd5428ceebef1f48eb31c4bce9b3eae77bae64cba789a11e0d6',
                    'SenkoNames_P.ucas':'f18ae681bb91232d8f78f91825fccb2268730b7539e80122ba490ca8a12b0125'}
            stale150={'SenkoNames_P.utoc':'7be5bd1a38463b7c86c06da7b3d6c43d657542deca75e8fd83b26b2925256730',
                      'SenkoNames_P.ucas':'0ecb87c4b51c4516c19644c688deb5ff5e77d90581301a7cc2f3d294ba848f0d'}
            if current not in (legacy.get(name),stale150.get(name)):
                raise ValueError(f'Existing local payload differs. Back it up and inspect {name}.')
        stale.append(name)
    payload.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)
        for name in stale:
            (stage/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(base/'Payload'/name,stage/name)
            if digest(stage/name)!=expected[name]:
                raise ValueError('Source changed during copy. Retry.')
        changed=[]
        try:
            for name in stale:
                out=payload/name
                out.parent.mkdir(exist_ok=True,parents=True)
                backup=stage/(name+'.previous')
                if out.exists():
                    shutil.copyfile(out,backup)
                os.replace(stage/name,out)
                changed.append((out,backup))
        except Exception:
            for out,backup in reversed(changed):
                if backup.exists():os.replace(backup,out)
                else:out.unlink(missing_ok=True)
            raise
    print(f'Verified {len(expected)} payload files. Updated {len(stale)}.')
if len(sys.argv)!=2:
    raise SystemExit('Usage: python prepare_native.py <Senko 1.5.1 input> or --check')
if sys.argv[1]=='--check':
    prepare_payload(root)
    raise SystemExit(0)
from PIL import ImageFont
base=Path(sys.argv[1]).resolve()
if root==base:raise ValueError('Select a separate 1.5.1 build input')
prepare_payload(base)
assets=root/'assets'
assets.mkdir(exist_ok=True)
for k in ('evening.png','type.bin','fox.ico','studio.bin','Manrope_700Bold.ttf'):
 shutil.copy2(base/'assets'/k,assets/k)

b=(assets/'type.bin').read_bytes();buf=zlib.decompress(b[8:]);n=struct.unpack_from('<I',b,4)[0];i=0;words=[]
def word(label,font):
 a=ImageFont.truetype(str(font),48).getmask(label,mode='L')
 return struct.pack('<HHH',*a.size,48)+bytes(a)
for j in range(n):
 x,y,z=struct.unpack_from('<HHH',buf,i)
 words.append(buf[i:i+6+x*y] if j!=559 else word('1.5.1 beta',assets/'Manrope_700Bold.ttf'))
 i+=6+x*y
assert i==len(buf)
labels=json.loads((root/'labels.json').read_text('utf-8'))
if n not in (902,902-len(labels)):raise ValueError('Unexpected launcher label count.')
for j,label in enumerate(labels if n!=902 else []):
 font=Path('C:/Windows/Fonts')/{6:'meiryo.ttc',7:'malgun.ttf',10:'msyh.ttc',12:'msjh.ttc',13:'tahoma.ttf'}.get(j,'')
 words.append(word(label,font if font.is_file() else assets/'Manrope_700Bold.ttf'))
buf=b''.join(words)
(assets/'type.bin').write_bytes(struct.pack('<II',len(buf),len(words))+zlib.compress(buf,4))

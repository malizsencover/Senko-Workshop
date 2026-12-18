"""Discover compatible PGST packages by content. Never reuse an index across distinct inputs."""
from contextlib import contextmanager
import hashlib, os, re, struct
from pathlib import Path
import psutil
import media as md
from media import require, GAME

STEM = GAME + '-Windows'
MOUNT = '../../../'
MOVIES = GAME + '/Content/Bacchus/Movie/'
TOC_VERSION = 'ReplaceIoChunkHashWithIoHash'
STOCK = ('global.ucas', 'global.utoc', STEM+'.pak', STEM+'.ucas', STEM+'.utoc')
PROOF = 'workshop.check'

def valid_build(value):
    return isinstance(value, str) and re.fullmatch('[1-9][0-9]{0,19}', value) is not None

def steam_build(root):
    path = root.parent.parent/'appmanifest_4150720.acf'
    if root.parent.name.lower()!='common' or root.parent.parent.name.lower()!='steamapps':
        return None
    require(path.is_file() and path.stat().st_size<=4*1024**2,
            'Steam manifest missing. Check the installation and reopen Workshop.')
    text = path.read_text('utf-8-sig')
    def get(key):
        values = re.findall(r'(?i)"'+key+r'"\s*"([^"]*)"',text)
        require(len(values)<=1, 'Ambiguous Steam manifest. Finish the Steam update first.')
        return values[0] if values else ''
    current = get('buildid')
    require(get('appid')=='4150720' and get('installdir').casefold()==root.name.casefold()
            and valid_build(current) and get('StateFlags')=='4'
            and get('TargetBuildID') in ('','0',current),
            'Steam is updating PGST or the install is incomplete. Finish the update and reopen Workshop.')
    return current

def stamp(paks):
    paths = []
    for name in STOCK:
        p=paks/name
        hint = '. Finish updating PGST, then verify game files in Steam and reopen Workshop.'
        require(p.is_file() and not p.is_symlink(), 'Missing game package: '+name+hint)
        info=p.stat()
        require(info.st_size>0, 'Empty game package: '+name+hint)
        paths.append((info.st_size,info.st_mtime_ns,info.st_ino))
    # A new split container or a second base package requires an explicit mounting policy.
    # NTFS preserves the installed spelling. Resolve case aliases only if they
    # really are the expected file, never ignore an extra container.
    seen=set()
    expected={n.casefold(): n for n in STOCK}
    for p in paks.iterdir():
        if p.suffix.lower() not in ('.utoc','.ucas','.pak'):
            continue
        key=p.name.casefold()
        if key not in expected or key in seen or not p.samefile(paks/expected[key]):
            raise ValueError('Unsupported extra package in the game root: '+p.name)
        seen.add(key)
    return tuple(paths)

def fingerprint(paks,state,report):
    hashes={}
    total=sum(row[0] for row in state)
    size=0
    for name in STOCK:
        h=hashlib.sha256()
        with (paks/name).open('rb') as f:
            for block in iter(lambda:f.read(4*1024**2),b''):
                h.update(block)
                size+=len(block)
                report(2+int(15*size/total),'Checking Steam files',f'{size//1048576} / {total//1048576} MiB')
        hashes[name]=h.hexdigest()
    return hashes

def profile(hashes):
    return hashlib.sha256(''.join(hashes[n] for n in STOCK).encode('ascii')).hexdigest()

def header_data(raw,header):
    data=(raw/header).read_bytes()
    require(len(data)>=24 and data[:8]==bytes.fromhex('6e436f4905000000') and
            data[8:16].hex()==header[:16], 'Unsupported UE container header.')
    n=struct.unpack_from('<I',data,16)[0]
    require(0<n<=(len(data)-24)//8, 'Incomplete game package table.')
    size=struct.unpack_from('<I',data,20+n*8)[0]
    require(size>=16*n and size+24+n*8<=len(data),'Invalid UE store size.')
    return data

@contextmanager
def index_lock(cache):
    """Use an OS lock that is released on crash. Never delete a different writer's lock."""
    file=cache/'.index.lock'
    require(not file.is_symlink(),'Unexpected cache lock link.')
    with file.open('a+b') as f:
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as e:
            raise RuntimeError('Workshop is already indexing this cache. Return to the open window.') from e
        yield

def watch(report,lo,hi,stage,total,*,files=None):
    """Poll real extractor I/O. File counts are used where the input is compressed."""
    def update(pid):
        try:
            io=psutil.Process(pid).io_counters()
            if files is not None:
                n=files()
                detail=f'{n:,} / {total:,}    ·    {io.write_bytes//1048576} MiB'
            else:
                n=min(total,io.read_bytes)
                detail=f'{n//1048576} / {total//1048576} MiB'
        except (OSError,psutil.Error):
            n,detail=0,''
        report(lo+int((hi-lo)*min(1,n/max(1,total))),stage,detail)
    return update

def layout(paks):
    with (paks/(STEM+'.utoc')).open('rb') as f:
        data=f.read(144)
    require(len(data)==144 and data[:16]==b'-==--==--==--==-' and data[16]==8 and
            struct.unpack_from('<I',data,20)[0]==144 and struct.unpack_from('<I',data,52)[0]==1,
            'Unsupported game container. No game files were changed.')
    count=struct.unpack_from('<I',data,24)[0]
    require(0<count<=2_000_000, 'Invalid chunk count.')
    return data[56:64].hex()+'00000006',count

def unpack(paks,stage,updated,report):
    toc=paks/(STEM+'.utoc')
    pak=paks/(STEM+'.pak')
    header,count=layout(paks)
    if updated:
        report(18,'Verifying updated packages',toc.name)
        for name in ('global',STEM):
            md.run('retoc','verify',paks/(name+'.utoc'),
                   watch=watch(report,18,27,'Verifying updated packages',(paks/(name+'.ucas')).stat().st_size))
        info=md.run('repak','info',pak).decode('utf-8','replace').splitlines()
        require('version: V11' in info and 'mount point: ../../../' in info and
                'encrypted index: false' in info,'Unsupported movie package. No game files were changed.')
    paths=md.run('repak','list',pak).decode('utf-8').splitlines()
    clips=[p for p in paths if p.startswith(MOVIES) and p.lower().endswith('.mp4')]
    require(clips and all('..' not in Path(p).parts and not any(c in p for c in ':\\') for p in paths if p.startswith(MOVIES))
            and len(set(x.casefold() for x in clips))==len(clips),'Unrecognized movie layout.')
    raw=stage/'raw';chunks=raw/'chunks';movies=stage/'movies'
    start=28 if updated else 18
    report(start,'Unpacking game assets',f'0 / {count:,}')
    def chunk_count():
        if not chunks.is_dir():return 0
        with os.scandir(chunks) as it:return sum(1 for _ in it)
    md.run('retoc','unpack-raw',toc,raw,watch=watch(report,start,55,'Unpacking game assets',count,files=chunk_count))
    report(56,'Unpacking videos',f'0 / {len(clips)}')
    md.run('repak','unpack',pak,'-q','-i',MOVIES.rstrip('/'),'-o',movies,
           watch=watch(report,56,69,'Unpacking videos',len(clips),files=lambda:sum(1 for _ in movies.rglob('*.mp4'))))
    require({p.relative_to(movies).as_posix() for p in movies.rglob('*.mp4')}==set(clips),
            'Movie extraction incomplete. Reopen Workshop to retry.')
    return header,count

def validate(raw,meta,header,count):
    require(meta.get('version')==TOC_VERSION and meta.get('mount_point')==MOUNT,'Unsupported UE container version.')
    paths=meta['chunk_paths']
    all_files={f.name for f in raw.iterdir() if f.is_file() and not f.is_symlink()}
    require(len(all_files)==count and header in all_files and paths.keys()<=all_files,'Incomplete game cache.')
    require(all(re.fullmatch(r'[a-f0-9]{24}',k) for k in all_files),'Invalid game chunks.')
    data=header_data(raw,header)
    packages=struct.unpack_from('<I',data,16)[0]
    ids={data[20+8*i:28+8*i].hex() for i in range(packages)}
    require(len(ids)==packages and all(k[:16] in ids for k in paths if k.endswith('01')),'Game package IDs changed format.')
    return paths

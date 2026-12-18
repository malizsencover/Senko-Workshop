"""Portable .senkomod presets. Only media and an optional plain name travel."""
import json, os, hashlib, struct, shutil, re, tempfile, uuid, zipfile, wave, threading
from pathlib import Path
from datetime import datetime
from PIL import Image
import library as lib
import character
import media as md
from media import require
from library import EXT,digest
from catalogue import valid_build

MAGIC='senko.workshop'
REV=1
NAMED_REV=2
SUFFIX='.senkomod'
MAX_TOTAL=16*1024**3
MAX_JSON=2*1024**2
class Cancelled(Exception):pass
def tick(cancel):
    if cancel and cancel.is_set():raise Cancelled('Cancelled')
def check_target(db,p):
    p=Path(p).resolve()
    require(not p.is_relative_to(db.root) and not p.is_relative_to(db.cache),'Choose a folder outside the game and its cache.')
    return p
def templates(db):
    return db.cache.parent.parent/'Templates'
def safe_text(x,n,allow_empty=False):
    require(isinstance(x,str) and (allow_empty or x.strip()) and len(x)<=n and
            not re.search(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]',x),'Invalid template text.')
    return x.strip()
def file_stem(name):
    name=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',name).strip(' .')[:70].rstrip('. ')
    if not name or re.fullmatch(r'(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?',name):name='Senko '+name
    return name
def unique(folder,stem,ext=''):
    folder=Path(folder)
    dest=folder/(stem+ext)
    i=1
    while dest.exists():
        i+=1;dest=folder/(stem+' ('+str(i)+')'+ext)
    return dest
def keys_for(db,keys,*,allow_empty=False):
    keys=list(dict.fromkeys(keys))
    require((keys or allow_empty) and all(k in db.assets for k in keys),'Select at least one asset.')
    return keys
def export_many(db,keys,directory,progress,*,custom=False,cancel=None):
    """Publish a new directory only after all files have been copied. Preserve game subfolders."""
    keys=keys_for(db,keys)
    directory=check_target(db,directory)
    require(directory.is_dir(),'Choose a directory.')
    if custom:require(all(k in db.active_map for k in keys),'Some assets have no replacement.')
    used=set();kinds={db.assets[k]['kind'] for k in keys}
    label=next(iter(kinds)) if len(kinds)==1 else 'Assets'
    stem='Senko '+label+(' - Custom' if custom else ' - Original')
    with tempfile.TemporaryDirectory(prefix='.senko-export-',dir=directory) as tmp:
        work=Path(tmp)/'files';work.mkdir()
        for i,k in enumerate(keys):
            tick(cancel)
            a=db.assets[k];kind=a['kind']
            progress(1+int(98*i/len(keys)),f'{i+1} / {len(keys)}   ·   '+a['name'])
            rel=Path(a['path'].split('/Content/',1)[-1]).with_suffix(EXT[kind])
            require(not rel.is_absolute() and '..' not in rel.parts and not rel.drive and ':' not in str(rel),'Invalid game path.')
            if str(rel).casefold() in used:rel=rel.with_stem(rel.stem+'-'+k[:12])
            require(str(rel).casefold() not in used,'Duplicate asset path.')
            used.add(str(rel).casefold())
            target=work/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            src=db.preview(k,custom)
            require(src.is_file() and src.stat().st_size>0,'Missing media for '+a['name'])
            shutil.copyfile(src,target)
        tick(cancel)
        dest=unique(directory,stem)
        work.rename(dest)
    progress(100,'Ready')
    return dest
def member(key,kind):return 'media/'+key+EXT[kind]
def portable(db,k):
    kind=db.assets[k]['kind']
    folder=db.edits/db.active_map[k]['id']
    checks=lib.read(folder/'checks.json')
    name='portable'+EXT[kind]
    if name not in checks:name='view'+EXT[kind]
    path=folder/name
    require(name in checks and digest(path)==checks[name],'Cached replacement unavailable. Import '+db.assets[k]['name']+' again.')
    return path
def save_mod(db,keys,title,author,dst,progress,cancel=None,*,include_name=True):
    custom=db.character_name if include_name else None
    if custom is not None:character.canonical(custom)
    keys=keys_for(db,keys,allow_empty=custom is not None)
    require(all(k in db.active_map for k in keys),'Only installed replacements can be shared.')
    title=safe_text(title,72);author=safe_text(author,54,True)
    if dst is None:
        folder=templates(db);folder.mkdir(exist_ok=True,parents=True)
        dst=unique(folder,file_stem(title),SUFFIX)
    dst=check_target(db,dst)
    require(dst.suffix.lower()==SUFFIX,'Select a .senkomod file.')
    manifest={'format':MAGIC,'version':REV,'game':md.GAME,'build':db.build_id,'title':title,'author':author,
              'created':datetime.now().astimezone().isoformat(timespec='seconds'),'items':[]}
    if custom is not None:
        manifest.update(version=NAMED_REV,character_name=custom)
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        stage=Path(tmp)/'template.senkomod'
        with zipfile.ZipFile(stage,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
            for i,k in enumerate(keys):
                tick(cancel)
                a=db.assets[k];kind=a['kind']
                progress(1+int(75*i/len(keys)),f'{i+1} / {len(keys)}   ·   '+a['name'])
                src=portable(db,k)
                if kind=='Image' and src.name=='view.png':
                    # Legacy cached previews lack a normalized portable copy.
                    with Image.open(src) as legacy:
                        pixels=legacy.convert('RGBA')
                    pixels.info.clear()
                    src=Path(tmp)/'portable.png'
                    pixels.save(src,format='PNG',compress_level=3)
                name=file_stem(Path(db.active_map[k]['name']).stem)+EXT[kind]
                entry=dict(key=k,kind=kind,name=name,size=src.stat().st_size,sha256=digest(src))
                z.write(src,member(k,kind))
                manifest['items'].append(entry)
            z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
        tick(cancel);progress(83,'Checking template')
        check=inspect_mod(db,stage)
        with zipfile.ZipFile(stage) as z:
            for i,row in enumerate(check['items']):
                tick(cancel)
                with z.open(member(row['key'],row['kind'])) as f:
                    require(hashlib.file_digest(f,'sha256').hexdigest()==row['sha256'],'Template write verification failed.')
        tick(cancel)
        stage.replace(dst)
    progress(100,'Ready')
    return dst
def unique_fields(pairs):
    fields={}
    for key,value in pairs:
        require(key not in fields,'Duplicate field in template manifest.')
        fields[key]=value
    return fields
def manifest_of(db,z):
    entries=z.infolist()
    allowed={'manifest.json'}
    require(1<=len(entries)<=len(db.assets)+1 and len(set(z.namelist()))==len(entries),'Duplicate or missing template entries.')
    require(all(i.compress_type==zipfile.ZIP_STORED and i.file_size==i.compress_size and not i.flag_bits&1
                and (i.external_attr>>16)&0o170000 in (0,0o100000) and i.filename==i.orig_filename
                for i in entries),'Use a template exported by Senko Workshop.')
    require(sum(i.file_size for i in entries)<=MAX_TOTAL and 'manifest.json' in z.namelist()
            and z.getinfo('manifest.json').file_size<=MAX_JSON,'Template too large or incomplete.')
    obj=json.loads(z.read('manifest.json').decode('utf-8'),object_pairs_hook=unique_fields)
    require(isinstance(obj,dict) and obj.get('format')==MAGIC and type(obj.get('version')) is int
            and obj['version'] in (REV,NAMED_REV) and obj.get('game')==md.GAME,'Invalid .senkomod file.')
    if obj['version']==NAMED_REV:
        character.canonical(obj.get('character_name'))
    else:
        require('character_name' not in obj and len(entries)>1,'Invalid legacy template.')
    # The build is provenance. Every selected ID, kind, checksum and media format
    # must match the installed catalogue before making a new patch.
    require(valid_build(obj.get('build')) or obj.get('build')=='local','Invalid build identifier.')
    safe_text(obj.get('title'),72);safe_text(obj.get('author'),54,True)
    require(isinstance(obj.get('items'),list) and len(obj['items'])==len(entries)-1,'Invalid template list.')
    for row in obj['items']:
        require(isinstance(row,dict) and isinstance(row.get('key'),str) and row['key'] in db.assets,'Unknown game asset.')
        k=row['key'];a=db.assets[k]
        require(row.get('kind')==a['kind'] and re.fullmatch(r'[a-f0-9]{24}|[a-f0-9]{64}',k),'Asset type does not match.')
        f=member(k,a['kind'])
        title=safe_text(row.get('name'),96)
        require(not any(c in title for c in '/\\:<>*?"|') and title.endswith(EXT[a['kind']]),'Invalid media filename.')
        require(f not in allowed and f in z.namelist(),'Duplicate or missing media.')
        allowed.add(f)
        require(isinstance(row.get('sha256'),str) and re.fullmatch('[a-f0-9]{64}',row['sha256']) and
                type(row.get('size')) is int and 0<row['size']==z.getinfo(f).file_size<=4*1024**3,'Invalid media metadata.')
    require(set(z.namelist())==allowed,'Unexpected file in template.')
    return obj
def inspect_mod(db,path):
    require(Path(path).suffix.lower()==SUFFIX and Path(path).is_file() and Path(path).stat().st_size<=MAX_TOTAL+32*1024**2,'Select a .senkomod file.')
    try:
        with zipfile.ZipFile(path) as z:return manifest_of(db,z)
    except (KeyError,AttributeError,UnicodeError,TypeError,zipfile.BadZipFile,RecursionError,json.JSONDecodeError) as e:
        raise ValueError('Damaged or unsupported .senkomod file.') from e
def check_media(a,p):
    kind=a['kind']
    if kind=='Image':
        with Image.open(p,formats=['PNG']) as image:
            require(image.size==(a['w'],a['h']*a['depth']) and getattr(image,'n_frames',1)==1,'Wrong template image dimensions.')
            image.verify()
    elif kind=='Audio':
        with wave.open(str(p),'rb') as f:
            require((f.getnchannels(),f.getframerate(),f.getsampwidth(),f.getnframes())==(a['channels'],a['sr'],2,a['samples']),'Wrong template audio format.')
            f.setpos(a['samples']-1)
            require(len(f.readframes(1))==a['channels']*2,'Truncated template audio.')
    else:
        with md.av.open(str(p),format='mov',options={'protocol_whitelist':'file','enable_drefs':'0'}) as c:
            require(len(c.streams.video)==1 and len(c.streams.audio)==bool(a['channels']) and
                    len(c.streams)==1+bool(a['channels']),'Unexpected media tracks.')
            v=c.streams.video[0];v.thread_count=3
            require(v.codec_context.name=='h264' and v.format.name=='yuv420p' and
                    (v.width,v.height,str(v.average_rate),v.frames,v.time_base.denominator)==
                    (a['w'],a['h'],a['fps'],a['frames'],a['timescale']),'Incompatible video settings.')
            if a['channels']:
                audio=c.streams.audio[0]
                require(audio.codec_context.name=='aac' and (audio.channels,audio.rate)==(a['channels'],a['sr']),'Wrong video audio format.')
            n=samples=0;last=None
            for frame in c.decode():
                if isinstance(frame,md.av.VideoFrame):
                    n+=1
                    require(n<=a['frames'] and (frame.width,frame.height)==(a['w'],a['h']) and frame.pts is not None
                            and (last is None or frame.pts>last),'Invalid video timeline.')
                    last=frame.pts
                else:
                    samples+=frame.samples
                    require(samples<=round(a['seconds']*a['sr'])+2048,'Video audio too long.')
            require(n==a['frames'] and abs(samples-round(a['seconds']*a['sr']))<=2048,'Incomplete template video.')
def extract_checked(z,row,folder):
    k=row['key'];kind=row['kind']
    dest=folder/(k+EXT[kind])
    h=hashlib.sha256()
    with z.open(member(k,kind)) as source,dest.open('xb') as out:
        for block in iter(lambda:source.read(1<<20),b''):
            h.update(block);out.write(block)
    require(dest.stat().st_size==row['size'] and h.hexdigest()==row['sha256'],'Template checksum mismatch.')
    return dest
def copy_mod(db,src,dst=None):
    src=Path(src)
    obj=inspect_mod(db,src)
    if dst is None:
        directory=templates(db);directory.mkdir(exist_ok=True,parents=True)
        dst=unique(directory,file_stem(obj['title']),SUFFIX)
    dst=check_target(db,dst)
    require(dst.suffix.lower()==SUFFIX,'Select a .senkomod file.')
    if src.resolve()==dst:return dst
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        temp=Path(tmp)/'new.senkomod'
        shutil.copyfile(src,temp)
        require(digest(temp)==digest(src) and inspect_mod(db,temp)==obj,'Template copy failed.')
        with zipfile.ZipFile(temp) as z:
            for row in obj['items']:
                with z.open(member(row['key'],row['kind'])) as f:
                    require(hashlib.file_digest(f,'sha256').hexdigest()==row['sha256'],'Template checksum mismatch.')
        temp.replace(dst)
    return dst
def checkpoint(db):return db.cache/'before-template.json'
def can_undo(db):
    try:
        state=lib.read(checkpoint(db))
        before=state['before'],state.get('before_name')
        after=state['after'],state.get('after_name')
        return state['game']==str(db.root) and after==(db.active_map,db.character_name) and before!=after
    except (OSError,ValueError,KeyError,TypeError):return False
def apply_mod(db,path,expected,keys,progress,cancel=None,*,include_name=None):
    if include_name is None:include_name=db.character_name is None and 'character_name' in expected
    incoming=character.canonical(expected.get('character_name')) if include_name else db.character_name
    chosen=set(keys_for(db,keys,allow_empty=include_name))
    require(chosen.issubset({r['key'] for r in expected['items']}),'Selection changed. Open the template again.')
    prior=db.active_map.copy()
    prior_name=db.character_name
    def assemble(items):
        with zipfile.ZipFile(path) as z,tempfile.TemporaryDirectory(dir=db.cache) as tmp:
            obj=manifest_of(db,z)
            require(obj==expected,'Template changed. Reopen the file.')
            jobs=[r for r in obj['items'] if r['key'] in chosen]
            for i,row in enumerate(jobs):
                tick(cancel)
                k=row['key'];a=db.assets[k]
                progress(7+int(46*i/len(jobs)),f'{i+1} / {len(jobs)}   ·   '+a['name'])
                src=extract_checked(z,row,Path(tmp))
                check_media(a,src)
                entry=db.convert(a,src,lambda *_:None,ready=True)
                entry['name']=row['name']
                items[k]=entry
                src.unlink()
        tick(cancel)
        return items
    def remember(items):
        if (items,incoming)!=(prior,prior_name):
            lib.write(checkpoint(db),dict(game=str(db.root),before=prior,after=items,
                                         before_name=prior_name,after_name=incoming))
    return db.change(progress=progress,batch=assemble,before_commit=remember,character_name=incoming)
def undo_mod(db,progress):
    require(can_undo(db),'The installed set has changed. Cannot undo this template.')
    record=lib.read(checkpoint(db))
    def undo(items):
        require(can_undo(db) and lib.read(checkpoint(db))==record,'The installed set has changed. Cannot undo this template.')
        old=record['before']
        require(isinstance(old,dict) and all(k in db.assets and re.fullmatch('[a-f0-9]{64}',v['id']) for k,v in old.items()),'Invalid restore point.')
        return old
    return db.change(progress=progress,batch=undo,character_name=record.get('before_name'))

def migrate_layer(db,progress):
    """Repack from portable media for this catalogue. Never reuse stale UE chunks."""
    pending=db.pending_layer
    require(pending and (pending.get('items') or pending.get('character_name')) and not db.active_map
            and db.character_name is None,'No previous replacements to rebuild.')
    original=lib.cat.profile(lib.read(lib.PROFILE))
    previous=pending.get('profile',original)
    require(isinstance(previous,str) and re.fullmatch('[0-9a-f]{64}',previous),'Invalid cache profile.')
    folder=db.cache_base/(lib.BUILD if previous==original else 'profile-'+previous)/'edits'
    lib.plain(folder.parent);lib.plain(folder)
    def assemble(items):
        n=len(pending['items'])
        for i,(k,row) in enumerate(pending['items'].items()):
            require(k in db.assets and isinstance(row,dict) and isinstance(row.get('id'),str)
                    and re.fullmatch('[0-9a-f]{64}',row['id']),'Missing or incompatible replacement.')
            a=db.assets[k]
            progress(7+int(46*i/n),f'{i+1} / {n}   ·   '+a['name'])
            source=folder/row['id'];lib.plain(source)
            lib.plain(source/'checks.json')
            checks=lib.read(source/'checks.json')
            ext=EXT[a['kind']]
            name='portable'+ext if 'portable'+ext in checks else 'view'+ext
            p=source/name;lib.plain(p)
            require(p.is_file() and digest(p)==checks.get(name),'Replacement cache changed. Import the original preset.')
            check_media(a,p)
            entry=db.convert(a,p,lambda *_:None,ready=True)
            entry['name']=row.get('name',p.name)
            items[k]=entry
        return items
    return db.change(progress=progress,batch=assemble,migration=pending,character_name=pending.get('character_name'))

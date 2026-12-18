"""Senko Workshop. Read stock media, build only a separate, reversible patch."""
import hashlib, json, os, shutil, struct, sys, tempfile, uuid, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import psutil
from contextlib import contextmanager
from functools import wraps
import catalogue as cat
import character
import media as md
from media import require, GAME

BUILD='27263398'
CURRENT_PROFILE='e726d3dd6f0e74412fa997e7abe777a13ae8cf3e5ccc4ac7e92fddf74b31be99'
KEEP_NAME=object()
NAME='SenkoCustom_3_P'
CID='41870027c0e80925'
SEED=bytes.fromhex('6e436f490500000041870027c0e80925000000000000000000000000000000000000000000000000000000003c00000000000000040000000000000000000000')
ORIGINAL_HEADER='bcfa7591e0a374d900000006'
PROFILE=Path(__file__).with_name('build.json')
EXT={'Image':'.png','Audio':'.wav','Video':'.mp4'}
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p): return json.loads(p.read_text('utf-8-sig'))
def write(p,v):
    t=p.with_suffix('.tmp')
    t.write_text(json.dumps(v,ensure_ascii=False,indent=1),'utf-8');t.replace(p)
def idle():
    for p in psutil.process_iter(['name']):
        if (p.info['name'] or '').lower().startswith(GAME.lower()):
            raise RuntimeError('Close the game before changing assets.')
@contextmanager
def package_writer():
    """Serialize changes with the native launcher. Windows releases on crash."""
    if os.name != 'nt':
        yield
        return
    from ctypes import WinDLL, wintypes as w
    k = WinDLL('kernel32', use_last_error=True)
    k.CreateMutexW.argtypes = (w.LPVOID, w.BOOL, w.LPCWSTR)
    k.CreateMutexW.restype = w.HANDLE
    k.WaitForSingleObject.argtypes = (w.HANDLE, w.DWORD)
    k.WaitForSingleObject.restype = w.DWORD
    k.ReleaseMutex.argtypes = k.CloseHandle.argtypes = (w.HANDLE,)
    h = k.CreateMutexW(None, False, r'Local\Senko.PackageWrite.4150720.v1')
    if not h:
        raise RuntimeError('Could not lock game files. Close other Senko tools and retry.')
    try:
        if k.WaitForSingleObject(h, 0) not in (0, 0x80):
            raise RuntimeError('Senko Launcher is changing game files. Wait a moment and retry.')
        try:
            yield
        finally:
            k.ReleaseMutex(h)
    finally:
        k.CloseHandle(h)

def exclusive_change(fn):
    @wraps(fn)
    def call(self, *args, **kwargs):
        with package_writer():
            self.require_editable()
            return fn(self, *args, **kwargs)
    return call

def link(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    try:os.link(src,dst)
    except OSError:shutil.copyfile(src,dst)
def plain(p):
    require(not (p.is_symlink() or getattr(os.path,'isjunction',lambda x:False)(p)),'Unexpected link: '+str(p))
def container_header(original,keys):
    count=struct.unpack_from('<I',original,16)[0]
    ids={original[20+8*i:28+8*i]:i for i in range(count)}
    store_size=struct.unpack_from('<I',original,20+8*count)[0]
    store=original[24+8*count:24+8*count+store_size]
    keys=sorted((bytes.fromhex(k[:16]) for k in keys),key=lambda k:k[::-1])
    buf=bytearray(len(keys)*16)
    for i,key in enumerate(keys):
        require(key in ids,'Missing package entry in this game version.')
        for j,size in ((0,8),(8,20)):
            source=ids[key]*16+j
            n,delta=struct.unpack_from('<II',store,source)
            if n:
                require(source+delta+size*n<=len(store),'Unsupported package dependency table.')
                target=i*16+j
                struct.pack_into('<II',buf,target,n,len(buf)-target)
                buf+=store[source+delta:source+delta+size*n]
    table=b''.join(keys)
    return (SEED[:16]+struct.pack('<I',len(keys))+table+struct.pack('<I',len(buf))+buf+
            SEED[24:44]+struct.pack('<QQI',60+len(table)+len(buf),4,0))

class Library:
    def __init__(self,game,cache=None):
        self.root=Path(game).resolve()
        self.paks=self.root/GAME/'Content'/'Paks'
        self.active=self.paks/'SenkoCustom'
        self.lock=self.paks.parent/'.senko-open-write'
        self.cache_base=Path(cache or os.environ.get('SENKO_CACHE',md.HERE.parent.parent/'Cache' if getattr(sys,'frozen',False) else md.HERE.parent/'Cache')).resolve()
        require(not self.cache_base.is_relative_to(self.paks.resolve()),'Choose a cache outside Paks.')
        self.assets={};self.active_map={};self.character_name=None;self.stamp=None
        self.detail='';self.build_id=BUILD;self.layer_conflict=False;self.pending_layer=None
        self.hashes=read(PROFILE)
        self.profile=cat.profile(self.hashes)
        self.header=ORIGINAL_HEADER
        self.use_cache(BUILD)
    def use_cache(self,name):
        self.cache=self.cache_base/name
        plain(self.cache)
        self.raw=self.cache/'raw'/'chunks';self.movies=self.cache/'movies'
        self.edits=self.cache/'edits';self.orig=self.cache/'originals'
    def check(self,report=lambda *x:None):
        require(self.paks.is_dir(),'Select the folder containing '+GAME+'.exe')
        plain(self.paks)
        state=(cat.stamp(self.paks),cat.steam_build(self.root))
        if self.stamp is not None:
            require(state==self.stamp,'Game files changed. Reopen Workshop to scan the update.')
            return
        self.build_id=state[1] or '…'
        stock=read(PROFILE)
        self.hashes=cat.fingerprint(self.paks,state[0],report)
        require(state==(cat.stamp(self.paks),cat.steam_build(self.root)),'Steam changed the installation. Reopen Workshop.')
        self.profile=cat.profile(self.hashes)
        self.header,self.chunk_count=cat.layout(self.paks)
        self.updated=self.hashes!=stock
        self.build_id=state[1] or (BUILD if not self.updated else 'local')
        self.use_cache('profile-'+self.profile if self.updated else BUILD)
        self.stamp=state
    def load(self,progress=lambda *x:None,*,cancel=None):
        self.pending_layer=None
        self.layer_conflict=False
        try:
            return self._load(progress,cancel)
        except (OSError,ValueError,KeyError,RuntimeError):
            # An unsupported update can fail before the new catalogue exists.
            # A verified old layer must still be removable without that catalogue.
            if not self.layer_conflict and self.active.is_dir() and not (cancel and cancel.is_set()):
                try:
                    cat.steam_build(self.root)
                    self.verified_layer()
                except (OSError,ValueError,KeyError,TypeError,AttributeError):
                    pass
                else:
                    self.layer_conflict=True
            raise
    def _load(self,progress,cancel):
        def emit(n,stage,detail=''):
            if cancel is not None and cancel.is_set():raise RuntimeError('Cancelled')
            self.detail=detail
            progress(n,stage)
        emit(2,'Checking Steam files');self.check(emit)
        self.cache.mkdir(exist_ok=True,parents=True)
        with cat.index_lock(self.cache):
            for path in (self.edits,self.orig):
                plain(path);path.mkdir(exist_ok=True)
            emit(18,'Checking the cache')
            index=self.cache/'catalog-2.json'
            receipt=self.cache/'scan.json'
            for p in (index,receipt,self.raw.parent,self.movies,self.raw):plain(p)
            cached=False
            if index.is_file() and (self.raw.parent/'manifest.json').is_file():
                try:
                    paths=cat.validate(self.raw,read(self.raw.parent/'manifest.json'),self.header,self.chunk_count)
                    items=read(index)
                    if receipt.is_file():
                        rec=read(receipt)
                        require(rec['profile']==self.profile and rec['index']==digest(index),'Stale cache')
                    else:
                        require(not self.updated and len(items)==2012,'Incomplete legacy cache')
                    self.validate_items(items,paths,self.movies)
                    cached=True
                except (ValueError,KeyError,TypeError,OSError,AttributeError,struct.error):
                    cached=False
            if not cached:
                with tempfile.TemporaryDirectory(dir=self.cache,prefix='index-') as td:
                    stage=Path(td)
                    header,count=cat.unpack(self.paks,stage,self.updated,emit)
                    raw=stage/'raw'/'chunks';movies=stage/'movies'
                    paths=cat.validate(raw,read(raw.parent/'manifest.json'),header,count)
                    items=self.index_items(raw,movies,paths,emit)
                    self.validate_items(items,paths,movies)
                    emit(93,'Preparing the catalogue')
                    write(stage/index.name,items)
                    write(stage/receipt.name,{'profile':self.profile,'index':digest(stage/index.name)})
                    self.check()
                    # Publish the complete cache only after extraction and validation succeed.
                    # Only generated index files are retired. Preserve edits and undo history.
                    for name in ('raw','movies',index.name,receipt.name):
                        dst=self.cache/name
                        if dst.exists():dst.rename(self.cache/(name+'-old-'+uuid.uuid4().hex))
                        (stage/name).rename(dst)
            self.check()
            self.assets={a['key']:a for a in sorted(items,key=lambda a:a['name'].casefold())}
            emit(96,'Checking custom layer')
            self.layer_conflict=False
            try:self.active_map,self.character_name=self.installed()
            except (OSError,ValueError,KeyError):
                self.layer_conflict=True
                raise
        emit(100,'Ready')
        return self.assets
    def index_items(self,raw,movies,paths,report):
        def scan(k):
            n=paths[k];src=raw/k;bulk=raw/(k[:-2]+'02')
            a=md.inspect_media(k,n,src.read_bytes(),bulk.stat().st_size if bulk.exists() else 0)
            if a:return dict(a,key=k,path=n[9:],name=Path(n).stem,bulk=bulk.exists())
        keys=[k for k,v in paths.items() if v.startswith('../../../'+GAME+'/Content/') and v.endswith('.uasset')]
        items=[]
        with ThreadPoolExecutor(6) as pool:
            for base in range(0,len(keys),120):
                report(70+int(14*base/len(keys)),'Indexing media',f'{base:,} / {len(keys):,}')
                items.extend(a for a in pool.map(scan,keys[base:base+120]) if a)
        files=list(movies.rglob('*.mp4'))
        for i,p in enumerate(files):
            report(84+int(8*i/len(files)),'Checking video timelines',f'{i+1} / {len(files)}')
            n=p.relative_to(movies).as_posix()
            items.append(dict(md.video_info(p),key=hashlib.sha256(n.encode()).hexdigest(),kind='Video',name=p.stem,path=n))
        return items
    def validate_items(self,items,paths,movies):
        require(items and len({a['key'] for a in items})==len(items),'Invalid catalogue.')
        require({a['kind'] for a in items}==set(EXT),'Incomplete game catalogue.')
        clips=set()
        for a in items:
            k,n=a['key'],a['path']
            require(n.startswith(GAME+'/Content/') and '\\' not in n and ':' not in n and '..' not in Path(n).parts,'Invalid asset path')
            if a['kind']=='Video':
                require(n.startswith(cat.MOVIES) and hashlib.sha256(n.encode()).hexdigest()==k and n.lower().endswith('.mp4'),'Invalid clip')
                clips.add(n)
            else:require(re.fullmatch('[0-9a-f]{24}',k) and paths.get(k)=='../../../'+n,'Invalid chunk')
        require(clips=={p.relative_to(movies).as_posix() for p in movies.rglob('*.mp4')},'Incomplete video cache.')
        if not self.updated:require(len(items)==2012 and len(clips)==85,'Incomplete reference catalogue.')
    def verified_layer(self):
        plain(self.active)
        manifest=self.active/'workshop.json'
        plain(manifest)
        require(manifest.is_file(),'Unrecognized custom layer. No files changed.')
        m=read(manifest)
        files=[NAME+ext for ext in ('.pak','.utoc','.ucas')]
        expected=set(files)|{manifest.name}
        if 'profile' in m:expected.add(cat.PROOF)
        require(set(m['files'])==set(files) and {p.name for p in self.active.iterdir()}==expected,'Unexpected files in custom layer.')
        for name in files:
            p=self.active/name;plain(p)
            require(digest(p)==m['files'][name],'A patch file was changed externally. No files changed.')
        named='character_name' in m
        if named:
            require('profile' in m,'Unbound character name.')
            character.canonical(m['character_name'])
        if 'profile' in m:
            proof=self.active/cat.PROOF;plain(proof)
            rows=proof.read_text('ascii').splitlines()
            require(len(rows)==10 and rows[0]==('SenkoWorkshop/2' if named else 'SenkoWorkshop/1') and
                    cat.profile(dict(zip(cat.STOCK,rows[1:6])))==m['profile'] and
                    rows[6:]==[m['files'][f] for f in files]+[digest(manifest)],'Damaged compatibility record.')
        else:require(m.get('build')==BUILD,'Unknown patch. No changes.')
        return m
    def require_editable(self):
        # Reads/exports still use the base packages. Do not write during a story session.
        for path in (self.paks/'SenkoReel137', self.paks.parent/'.reel137-stage'):
            require(not os.path.lexists(path), 'Story episode is mounted or being prepared. Close PGST and let Senko Launcher finish, then retry.')
    @exclusive_change
    def park(self):
        """Recover our patch even after Steam updates. Preserve all bytes outside Paks."""
        idle();plain(self.paks);plain(self.active)
        build=cat.steam_build(self.root)
        require(not self.lock.exists(),'An operation is still pending.')
        self.verified_layer()
        idle()
        require(cat.steam_build(self.root)==build and not self.lock.exists(),'Game changed. Reopen Workshop.')
        dst=self.paks.parent/('Senko-backup-'+uuid.uuid4().hex)
        self.require_editable()
        self.active.rename(dst);self.active_map={};self.character_name=None
        self.pending_layer=None;self.layer_conflict=False
        return dst
    def current(self):
        return self.installed()[0]
    def installed(self):
        plain(self.active)
        if not self.active.exists():return {},None
        m=self.verified_layer()
        if m.get('profile',cat.profile(read(PROFILE)))!=self.profile:
            self.pending_layer=m
            raise ValueError('Steam packages have changed. Rebuild your replacements before playing.')
        for k,e in m['items'].items():
            require(k in self.assets and re.fullmatch('[a-f0-9]{64}',e['id']),'Unknown replacement.')
        return m['items'],m.get('character_name')
    def read_asset(self,a,where=None):
        k=a['key']
        return ((where/'data' if where else self.raw/k).read_bytes(),
                (where/'bulk' if where else self.raw/(k[:-2]+'02')).read_bytes() if a['bulk'] else b'')
    def render(self,a,folder=None):
        k=a['key'];kind=a['kind']
        if kind=='Video':return folder/'view.mp4' if folder else self.movies/a['path']
        out=(folder/'view' if folder else self.orig/k).with_suffix(EXT[kind])
        if not out.is_file():
            data,bulk=self.read_asset(a,folder)
            part=out.with_stem(out.stem+'-'+uuid.uuid4().hex)
            try:
                if kind=='Image':md.picture(a,data,bulk).save(part,compress_level=2)
                else:md.decode_audio(a,data,bulk,part)
                part.replace(out)
            finally:part.unlink(missing_ok=True)
        return out
    def preview(self,k,custom=False):
        a=self.assets[k]
        if custom:
            f=self.edits/self.active_map[k]['id']
            require(f.is_dir(),'Custom cache missing. Restore the original or import the file again.')
            return self.render(a,f)
        return self.render(a)
    def export(self,k,dst):
        src=self.preview(k)
        dst=Path(dst).resolve()
        require(not dst.is_relative_to(self.root) and not dst.is_relative_to(self.cache),'Choose a folder outside the game and cache.')
        require(dst.suffix.lower()==src.suffix,'Export to '+src.suffix)
        shutil.copyfile(src,dst)
        return dst
    def convert(self,a,src,progress,*,ready=False):
        kind=a['kind'];k=a['key']
        require(src.is_file() and 0<src.stat().st_size<=4*1024**3,'Select a local media file up to 4 GB.')
        identity=hashlib.sha256((self.cache.name+('-3-ready-' if ready else '-3-')+k+digest(src)).encode()).hexdigest()
        out=self.edits/identity
        if not out.exists():
            with tempfile.TemporaryDirectory(dir=self.edits) as temp:
                stage=Path(temp)/'edit';stage.mkdir()
                progress(14,{'Video':'Matching frame rate and duration','Image':'Rebuilding texture levels','Audio':'Matching sample rate and channels'}[kind])
                if kind=='Video':
                    if ready:shutil.copyfile(src,stage/'view.mp4')
                    else:md.movie(a,src,self.preview(k),stage/'view.mp4')
                else:
                    data,bulk=self.read_asset(a)
                    new,stream=(md.texture if kind=='Image' else md.encode_audio)(a,src,data,bulk,stage/('portable'+EXT[kind]))
                    (stage/'data').write_bytes(new)
                    if a['bulk']:(stage/'bulk').write_bytes(stream)
                progress(48,'Decoding the replacement')
                self.render(a,stage)
                write(stage/'checks.json',{p.name:digest(p) for p in stage.iterdir()})
                stage.rename(out)
        return dict(id=identity,name=src.name)
    def name_chunks(self,name):
        # A build label alone is not evidence that the text in a cache belongs
        # to this installation. Only use matching local packages.
        classic=self.profile==cat.profile(read(PROFILE))
        known=classic or self.profile==CURRENT_PROFILE
        paths=read(self.raw.parent/'manifest.json')['chunk_paths']
        if not known:
            toc=self.paks/(cat.STEM+'.utoc')
            for key in character.TABLES:
                actual=md.run('retoc','get',toc,key,'-')
                require(actual==(self.raw/key).read_bytes(),character.FORMAT_ERROR)
        return character.generate(self.raw,paths,name,classic if known else None)
    def build(self,items,temp,progress,*,character_name=None):
        dest=temp/'live';dest.mkdir()
        if not items and character_name is None:return dest
        raw=temp/'store';chunks=raw/'chunks';chunks.mkdir(parents=True)
        clips=temp/'clips';clips.mkdir()
        entries={};keys=[];videos={}
        progress(56,'Preparing the custom layer')
        for k,v in items.items():
            a=self.assets[k];src=self.edits/v['id']
            checks=read(src/'checks.json')
            def verified(name):
                f=src/name
                require(digest(f)==checks.get(name),'Cached file changed. Reimport '+a['name'])
                return f
            if a['kind']=='Video':
                link(verified('view.mp4'),clips/a['path'])
                videos[a['path']]=checks['view.mp4']
            else:
                keys.append(k)
                entries[k]='../../../'+a['path']
                link(verified('data'),chunks/k)
                if a['bulk']:
                    b=k[:-2]+'02'
                    entries[b]=entries[k][:-7]+'.ubulk'
                    link(verified('bulk'),chunks/b)
        if character_name is not None:
            progress(61,'Updating the character name')
            for key,path,body in self.name_chunks(character_name):
                require(key not in entries,'Duplicate character package.')
                entries[key]=path
                keys.append(key)
                with (chunks/key).open('xb') as out:out.write(body)
        (chunks/(CID+'00000006')).write_bytes(container_header(cat.header_data(self.raw,self.header),keys))
        write(raw/'manifest.json',dict(chunk_paths=entries,version='ReplaceIoChunkHashWithIoHash',mount_point='../../../'))
        progress(66,'Packing game assets')
        toc=dest/(NAME+'.utoc')
        md.run('retoc','pack-raw',raw,toc)
        progress(74,'Packing movie tracks')
        pak=dest/(NAME+'.pak')
        md.run('repak','pack',clips,pak,'--version','V11')
        progress(84,'Verifying game packages')
        md.run('retoc','verify',toc)
        md.run('retoc','unpack-raw',toc,temp/'check')
        for p in chunks.iterdir():
            require(digest(p)==digest(temp/'check'/'chunks'/p.name),'Chunk mismatch')
        if videos:
            md.run('repak','unpack',pak,'-q','-o',temp/'check-movies')
            for name,h in videos.items():
                require(digest(temp/'check-movies'/name)==h,'Movie mismatch')
        files={p.name:digest(p) for p in dest.iterdir()}
        manifest=dest/'workshop.json'
        metadata=dict(build=self.build_id,profile=self.profile,items=items,files=files)
        if character_name is not None:metadata['character_name']=character_name
        write(manifest,metadata)
        rows=['SenkoWorkshop/2' if character_name is not None else 'SenkoWorkshop/1']+[self.hashes[n] for n in cat.STOCK]
        rows.extend(files[NAME+ext] for ext in ('.pak','.utoc','.ucas'))
        (dest/cat.PROOF).write_bytes(('\n'.join(rows+[digest(manifest)])+'\n').encode('ascii'))
        return dest
    @exclusive_change
    def change(self,k=None,src=None,progress=lambda *x:None,*,batch=None,before_commit=None,migration=None,character_name=KEEP_NAME):
        if src is not None:require(k in self.assets,'Select an asset.')
        reset=k is None and batch is None and character_name is KEEP_NAME
        new_name=self.character_name if character_name is KEEP_NAME else character_name
        if reset:new_name=None
        if new_name is not None:character.canonical(new_name)
        idle();self.check()
        try:self.lock.mkdir()
        except FileExistsError:raise RuntimeError('Workshop is busy. Check for a pending operation in '+str(self.lock))
        try:
            progress(6,'Checking installed assets')
            def existing():
                if migration is None:return self.installed()
                require(self.verified_layer()==migration,'The installed layer changed. Reopen Workshop.')
                return {},None
            items,installed_name=existing()
            require((items,installed_name)==(self.active_map,self.character_name),'Assets changed. Reopen the workshop.')
            if batch is not None:items=batch(items)
            elif src is not None:items[k]=self.convert(self.assets[k],Path(src).resolve(),progress)
            elif reset:items.clear()
            elif k is not None:items.pop(k,None)
            stage=self.build(items,self.lock,progress,character_name=new_name)
            progress(95,'Activating custom layer')
            idle();self.check()
            require(existing()==(self.active_map,self.character_name),'Concurrent changes detected.')
            self.require_editable()
            old=self.lock/'previous'
            if self.active.exists():self.active.rename(old)
            published=False
            try:
                if items or new_name is not None:
                    stage.rename(self.active)
                    published=True
                # Publish the undo record only while the previous layer is recoverable.
                if before_commit is not None:before_commit(items)
                if migration is not None:
                    self.last_backup=self.paks.parent/('Senko-backup-'+uuid.uuid4().hex)
                    old.rename(self.last_backup)
                    self.pending_layer=None
                    self.layer_conflict=False
            except Exception:
                if published:self.active.rename(stage)
                if old.exists():old.rename(self.active)
                raise
            self.active_map=items;self.character_name=new_name
            if old.exists():old.rename(self.lock/'retired')
            progress(100,'Ready')
            return items
        finally:
            if not (self.lock/'previous').exists():shutil.rmtree(self.lock,ignore_errors=True)

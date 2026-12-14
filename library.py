"""Senko Workshop. Read stock media, build only a separate, reversible patch."""
import hashlib, json, os, shutil, struct, sys, tempfile, uuid, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import psutil
import media as md
from media import require, GAME

BUILD='27263398'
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
def link(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    try:os.link(src,dst)
    except OSError:shutil.copyfile(src,dst)
def plain(p):
    require(not (p.is_symlink() or getattr(os.path,'isjunction',lambda x:False)(p)),'Unexpected link: '+str(p))
def container_header(original,keys):
    count=struct.unpack_from('<I',original,16)[0]
    ids={original[20+8*i:28+8*i]:i for i in range(count)}
    store=original[24+8*count:]
    keys=sorted((bytes.fromhex(k[:16]) for k in keys),key=lambda k:k[::-1])
    buf=bytearray(len(keys)*16)
    for i,key in enumerate(keys):
        for j,size in ((0,8),(8,20)):
            source=ids[key]*16+j
            n,delta=struct.unpack_from('<II',store,source)
            if n:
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
        self.cache=Path(cache or os.environ.get('SENKO_CACHE',md.HERE.parent.parent/'Cache' if getattr(sys,'frozen',False) else md.HERE.parent/'Cache')).resolve()/BUILD
        require(not self.cache.is_relative_to(self.paks.resolve()),'Choose a cache outside Paks.')
        self.raw=self.cache/'raw'/'chunks';self.movies=self.cache/'movies'
        self.edits=self.cache/'edits';self.orig=self.cache/'originals'
        self.assets={};self.active_map={};self.stamp=None
    def check(self):
        require(self.paks.is_dir(),'Select the folder containing '+GAME+'.exe')
        plain(self.paks)
        hashes=read(PROFILE)
        stamp=[((self.paks/n).stat().st_size,(self.paks/n).stat().st_mtime_ns) for n in hashes]
        if self.stamp==stamp:return
        for name,h in hashes.items():
            require(digest(self.paks/name)==h,'Different Steam build. Custom assets require build '+BUILD+'.')
        self.stamp=stamp
    def load(self,progress=lambda *x:None):
        progress(3,'Checking Steam files');self.check()
        for path in (self.edits,self.orig):path.mkdir(exist_ok=True,parents=True)
        index=self.cache/'catalog-2.json'
        if not (self.raw.parent/'manifest.json').is_file() or len(list(self.movies.rglob('*.mp4')))!=85:
            progress(12,'Reading game content · first launch may take several minutes')
            with tempfile.TemporaryDirectory(dir=self.cache) as td:
                for name,missing,tool,args in [
                    ('raw',not (self.raw.parent/'manifest.json').is_file(),'retoc',['unpack-raw',self.paks/(GAME+'-Windows.utoc')]),
                    ('movies',len(list(self.movies.rglob('*.mp4')))!=85,'repak',['unpack',self.paks/(GAME+'-Windows.pak'),'-q','-i',GAME+'/Content/Bacchus/Movie','-o'])]:
                    if missing:
                        out=Path(td)/name;md.run(tool,*args,out)
                        dst=self.cache/name
                        if dst.exists():dst.rename(self.cache/(name+'-old-'+uuid.uuid4().hex))
                        out.rename(dst)
            index.unlink(missing_ok=True)
        progress(58,'Indexing media')
        paths=read(self.raw.parent/'manifest.json')['chunk_paths']
        if index.is_file():items=read(index)
        else:
            def scan(k):
                n=paths[k];src=self.raw/k;bulk=self.raw/(k[:-2]+'02')
                a=md.inspect_media(k,n,src.read_bytes(),bulk.stat().st_size if bulk.exists() else 0)
                if a:return dict(a,key=k,path=n[9:],name=Path(n).stem,bulk=bulk.exists())
            with ThreadPoolExecutor(8) as pool:
                items=[a for a in pool.map(scan,[k for k,v in paths.items() if v.startswith('../../../'+GAME+'/Content/') and v.endswith('.uasset')]) if a]
            progress(81,'Checking video timelines')
            for p in self.movies.rglob('*.mp4'):
                n=p.relative_to(self.movies).as_posix()
                items.append(dict(md.video_info(p),key=hashlib.sha256(n.encode()).hexdigest(),kind='Video',name=p.stem,path=n))
            require(len(items)==2012,f'Incomplete game cache ({len(items)}). Rebuild the cache.')
            write(index,items)
        for a in items:
            k,n=a['key'],a['path']
            require(n.startswith(GAME+'/Content/') and '\\' not in n and ':' not in n and '..' not in Path(n).parts,'Invalid asset path')
            if a['kind']=='Video': require(hashlib.sha256(n.encode()).hexdigest()==k and n.endswith('.mp4'),'Invalid clip')
            else: require(re.fullmatch('[0-9a-f]{24}',k) and paths.get(k)=='../../../'+n,'Invalid chunk')
        self.assets={a['key']:a for a in sorted(items,key=lambda a:a['name'].casefold())}
        progress(92,'Checking custom layer')
        self.active_map=self.current()
        progress(100,'Ready')
        return self.assets
    def park(self):
        """Recover our patch even after Steam updates. Preserve all bytes outside Paks."""
        idle();plain(self.paks);plain(self.active)
        require(not self.lock.exists(),'An operation is still pending.')
        expected={NAME+ext for ext in ('.pak','.utoc','.ucas')}
        require({p.name for p in self.active.iterdir()}==expected|{'workshop.json'},'Unknown contents. No changes.')
        m=read(self.active/'workshop.json')
        require(m['build']==BUILD and set(m['files'])==expected,'Unknown patch. No changes.')
        for f in expected:
            plain(self.active/f)
            require(digest(self.active/f)==m['files'][f],'Modified patch. No changes.')
        dst=self.paks.parent/('Senko-backup-'+uuid.uuid4().hex)
        self.active.rename(dst);self.active_map={}
        return dst
    def current(self):
        plain(self.active)
        if not self.active.exists():return {}
        manifest=self.active/'workshop.json'
        require(manifest.is_file(),'Unrecognized custom layer. No files changed.')
        m=read(manifest)
        files={NAME+ext for ext in ('.ucas','.utoc','.pak')}
        require(m['build']==BUILD and set(m['files'])==files and {p.name for p in self.active.iterdir()}==files|{manifest.name},'Unexpected files in custom layer.')
        for name in files:
            p=self.active/name;plain(p)
            require(digest(p)==m['files'][name],'A patch file was changed externally. No files changed.')
        for k,e in m['items'].items():
            require(k in self.assets and re.fullmatch('[a-f0-9]{64}',e['id']),'Unknown replacement.')
        return m['items']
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
        identity=hashlib.sha256((BUILD+('-3-ready-' if ready else '-3-')+k+digest(src)).encode()).hexdigest()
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
    def build(self,items,temp,progress):
        dest=temp/'live';dest.mkdir()
        if not items:return dest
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
        (chunks/(CID+'00000006')).write_bytes(container_header((self.raw/ORIGINAL_HEADER).read_bytes(),keys))
        write(raw/'manifest.json',dict(chunk_paths=entries,version='ReplaceIoChunkHashWithIoHash',mount_point='../../../'))
        progress(66,'Packing textures and sound')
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
        write(dest/'workshop.json',dict(build=BUILD,items=items,files={p.name:digest(p) for p in dest.iterdir()}))
        return dest
    def change(self,k=None,src=None,progress=lambda *x:None,*,batch=None,before_commit=None):
        if src is not None:require(k in self.assets,'Select an asset.')
        idle();self.check()
        try:self.lock.mkdir()
        except FileExistsError:raise RuntimeError('Workshop is busy. Check for a pending operation in '+str(self.lock))
        try:
            progress(6,'Checking installed assets')
            items=self.current()
            require(items==self.active_map,'Assets changed. Reopen the workshop.')
            if batch is not None:items=batch(items)
            elif src is not None:items[k]=self.convert(self.assets[k],Path(src).resolve(),progress)
            elif k is None:items.clear()
            else:items.pop(k,None)
            stage=self.build(items,self.lock,progress)
            progress(95,'Activating custom layer')
            idle();self.check()
            require(self.current()==self.active_map,'Concurrent changes detected.')
            old=self.lock/'previous'
            if self.active.exists():self.active.rename(old)
            published=False
            try:
                if items:
                    stage.rename(self.active)
                    published=True
                # Publish the undo record only while the previous layer is recoverable.
                if before_commit is not None:before_commit(items)
            except Exception:
                if published:self.active.rename(stage)
                if old.exists():old.rename(self.active)
                raise
            self.active_map=items
            if old.exists():old.rename(self.lock/'retired')
            progress(100,'Ready')
            return items
        finally:
            if not (self.lock/'previous').exists():shutil.rmtree(self.lock,ignore_errors=True)

"""Media converters for the cooked Windows data. Never change the dimensions or timeline."""
from pathlib import Path
import struct, subprocess as sp, os, sys, ctypes as ct, re, wave, tempfile, time
from fractions import Fraction
import av
import numpy as np
import ispc_texcomp as bc
from PIL import Image, ImageOps

HERE=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
TOOLS=Path(os.environ.get('SENKO_TOOLS', HERE/'tools'))
GAME='PUKEY_GODDESS_SHOT_TRICK'
def require(test,reason):
    if not test: raise ValueError(reason)
def run(tool,*args,timeout=1800,watch=None):
    exe=TOOLS/(tool+'.exe')
    if not exe.is_file(): raise FileNotFoundError(f'Missing local tool: {exe.name}')
    cmd=[str(exe),*map(str,args)]
    with sp.Popen(cmd,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,
                  creationflags=getattr(sp,'CREATE_NO_WINDOW',0)) as p:
        start=time.monotonic()
        try:
            while True:
                try:
                    output=p.communicate(timeout=.4 if watch else timeout)[0]
                    break
                except sp.TimeoutExpired:
                    if not watch or time.monotonic()-start>=timeout:raise
                    watch(p.pid)
        except BaseException:
            if p.poll() is None:p.kill()
            p.communicate()
            raise
        if p.returncode:raise RuntimeError(tool+' '+output.decode('utf-8','replace')[-500:])
        return output
def ff(*args):
    return run('ffmpeg','-nostdin','-hide_banner','-v','error','-y','-protocol_whitelist','file,pipe',*args)

def video_info(p):
    with av.open(str(p),options={'protocol_whitelist':'file,pipe'}) as c:
        s=c.streams.video[0]
        fps=s.average_rate or s.guessed_rate
        audio=c.streams.audio
        require(s.frames>0 and fps and fps>0,'Missing timeline')
        return dict(w=s.width,h=s.height,fps=str(fps),timescale=s.time_base.denominator,
            frames=s.frames,channels=audio[0].channels if audio else 0,sr=audio[0].rate if audio else 0,
            seconds=float(s.frames/fps),fmt='H.264')
def movie(a,src,original,out):
    fps=Fraction(a['fps']); n=a['frames'];duration=n/fps
    with av.open(str(src),options={'protocol_whitelist':'file,pipe'}) as c:
        st=c.streams.video[0]
        d=float(st.duration*st.time_base) if st.duration else float(c.duration or 0)/1e6
        if not d and st.frames and st.average_rate: d=float(st.frames/st.average_rate)
        require(0<d<=3600,'Choose a timed video up to one hour long.')
        audio=bool(c.streams.audio)
    # Strip sources' timestamps, match the shot length and pad a short last frame.
    scale=float(duration)/d
    vf=(f"setpts=(PTS-STARTPTS)*{scale:.12f},fps={fps},scale={a['w']}:{a['h']}:flags=lanczos,"
        f"setsar=1,tpad=stop_mode=clone:stop_duration={float(duration)+.1},trim=end_frame={n},setpts=N/({fps}*TB)")
    args=['-threads','4','-i',src]
    if not audio and a['channels']: args+=['-i',original]
    args+=['-map','0:v:0','-vf',vf,'-map_metadata','-1','-map_chapters','-1',
        '-c:v','libx264','-threads','6','-profile:v','main','-pix_fmt','yuv420p','-bf','0','-refs','2',
        '-crf','10','-preset','fast','-g',int(fps),'-x264-params','scenecut=0:open-gop=0:force-cfr=1',
        '-maxrate','44000k','-bufsize','46000k','-r',fps,'-video_track_timescale',a['timescale'],
        '-movie_timescale',a['timescale']]
    if a['channels']:
        tempo=1/scale if audio else 1
        filters=[f'aresample={a["sr"]}']
        while tempo<.5: filters.append('atempo=0.5');tempo*=2
        while tempo>2: filters.append('atempo=2');tempo/=2
        filters.extend([f'atempo={tempo:.12f}','apad',f'atrim=end_sample={round(duration*a["sr"])}','asetpts=N/SR/TB'])
        args+=['-map','0:a:0' if audio else '1:a:0','-af',','.join(filters),'-ar',a['sr'],'-ac',a['channels'],'-c:a','aac','-b:a','192k']
    else:args+=['-an']
    args+=['-movflags','+faststart',out]
    ff(*args)
    params=video_info(out)
    for k in ('w','h','frames','fps','channels','sr','timescale'):
        require(params[k]==a[k],f'Video mismatch: {k} {params[k]} vs {a[k]}')
    with av.open(str(out)) as c:
        s=c.streams.video[0];s.thread_count=4
        require(s.codec_context.profile=='Main' and not s.codec_context.has_b_frames and s.pix_fmt=='yuv420p','Unexpected video profile')
        require(sum(1 for _ in c.decode(s))==n,'Video decode mismatch')
    if a['channels']:
        with av.open(str(out)) as c:
            require(abs(sum(f.samples for f in c.decode(audio=0))-round(duration*a['sr']))<=2048,'Audio track length mismatch')

FMT=re.compile(rb'PF_(BC7|BC5|DXT1|DXT5|B8G8R8A8|FloatRGBA|G8)\x00')
def storage(fmt,w,h):
    if fmt in ('BC7','DXT5','DXT1','BC5'):
        return ((w+3)//4)*((h+3)//4)*(8 if fmt=='DXT1' else 16)
    return w*h*{'G8':1,'B8G8R8A8':4,'FloatRGBA':8}[fmt]
def inspect_media(key,path,data,bulk_size):
    i=data.rfind(b'ABEU')
    if i>0 and data[i+4:i+5]==b'\1' and bulk_size and len(data)-i>=60:
        ch=data[i+5];sr,n=struct.unpack_from('<II',data,i+8)
        require(ch in (1,2) and sr in (44100,48000) and n>0,'Invalid Bink header')
        blocks=(len(data)-i-40)//20;require(blocks>0 and blocks*20+i+40==len(data),'Stream layout')
        return dict(kind='Audio',fmt='Bink Audio',sr=sr,channels=ch,samples=n,seconds=n/sr,at=i,blocks=blocks)
    f=FMT.search(data)
    if not f:return None
    w,h,depth,n=struct.unpack_from('<4I',data,f.start()-16)
    if n!=len(f[0]) or not 0<w<=16384 or not 0<h<=16384:return None
    fmt=f[1].decode();p=f.end()
    skip,count=struct.unpack_from('<2I',data,p)
    if skip or not 1<=count<=16 or not 1<=depth<=128:return None
    p+=8;bulk=0;levels=[]
    for j in range(count):
        require(struct.unpack_from('<I',data,p)[0]==j,'Unexpected texture level')
        p+=4;cw=max(1,w>>j);ch=max(1,h>>j)
        size=storage(fmt,cw,ch)*depth
        external=bulk<bulk_size
        levels.append([external,bulk if external else p,size,cw,ch])
        if external:bulk+=size
        else:p+=size
        require(struct.unpack_from('<III',data,p)==(cw,ch,depth),f'Invalid mip level {j}')
        p+=12
    require(bulk==bulk_size and len(data)-p==16,'Extra texture data')
    return dict(kind='Image',fmt=fmt,w=w,h=h,depth=depth,levels=levels)
def picture(a,data,bulk):
    ext,at,length,w,h=a['levels'][0]
    fmt=a['fmt'];t=(bulk if ext else data)[at:at+length];h*=a['depth']
    if fmt=='G8':return Image.frombytes('L',(w,h),t).convert('RGBA')
    if fmt=='B8G8R8A8':return Image.frombytes('RGBA',(w,h),t,'raw','BGRA')
    if fmt=='FloatRGBA':return Image.fromarray(np.uint8(np.clip(np.frombuffer(t,'<f2').astype('f')*255,0,255).reshape(h,w,4)))
    mode='RGB' if fmt=='BC5' else 'RGBA'
    b={'BC5':5,'DXT1':1,'DXT5':3,'BC7':7}[fmt]
    return Image.frombytes(mode,(w,h),t,'bcn',(b,fmt)).convert('RGBA')
def compress(im,fmt):
    w,h=im.size
    if fmt=='G8':return im.convert('L').tobytes()
    if fmt=='B8G8R8A8':return im.tobytes('raw','BGRA')
    if fmt=='FloatRGBA':return (np.asarray(im,dtype='f')/255).astype('<f2').tobytes()
    pix=np.asarray(im)
    if w%4 or h%4:
        pix=np.pad(pix,((0,(-h)%4),(0,(-w)%4),(0,0)),mode='edge')
    hh,ww=pix.shape[:2]
    if fmt=='BC5':
        raw=pix[:,:,:2].tobytes()+bytes(hh*ww*2)
        return bc.compress_blocks_bc5(bc.RGBASurface(raw,ww,hh,ww*2))[:storage(fmt,w,h)]
    raw=pix.tobytes();surface=bc.RGBASurface(raw,ww,hh,ww*4)
    if fmt=='DXT1':return bc.compress_blocks_bc1(surface)[:storage(fmt,w,h)]
    if fmt=='DXT5':return bc.compress_blocks_bc3(surface)
    return bc.compress_blocks_bc7(surface,bc.BC7EncSettings.from_profile('alpha_basic'))
def texture(a,src,data,bulk,portable=None):
    w,h,d=a['w'],a['h'],a['depth']
    with Image.open(src) as pic:
        if d>1:require(pic.size==(w,h*d),f'Use the exported {w} x {h*d} contact sheet with {d} slices')
        original=ImageOps.exif_transpose(pic).convert('RGBA')
    if portable:
        if d==1 and original.size!=(w,h):original=original.resize((w,h),Image.Resampling.LANCZOS)
        original.info.clear()
        original.save(portable,format='PNG',compress_level=3)
    new=bytearray(data);stream=bytearray(bulk)
    for ext,at,length,x,y in a['levels']:
        if d==1:
            packed=compress(original.resize((x,y),Image.Resampling.LANCZOS),a['fmt'])
        else:
            packed=b''.join(compress(original.crop((0,h*i,w,h*(i+1))).resize((x,y),Image.Resampling.LANCZOS),a['fmt']) for i in range(d))
        require(len(packed)==length,'Compressed mip size mismatch')
        target=stream if ext else new
        target[at:at+length]=packed
    require(len(new)==len(data) and len(stream)==len(bulk),'Texture envelope mismatch')
    return bytes(new),bytes(stream)

def audio_copies(a,data,bulk):
    at=a['at']
    if a['blocks']!=1 or len(data)<at+56:return [(at,0,len(bulk),1)]
    size=struct.unpack_from('<I',data,at+44)[0]
    if size==len(bulk):return [(at,0,size,1)]
    first=data.find(b'ABEU')
    require(0<first<at and len(bulk)==2*size and size>15
            and data[first:first+40]==data[at:at+40]
            and struct.unpack_from('<4I',data,first+40)==(1,size,size,0)
            and struct.unpack_from('<4I',data,at+40)==(3,size,size,0)
            and bulk[:size]==bulk[size:],'Audio bulk size mismatch')
    return [(first,0,size,1),(at,size,size,3)]

def decode_audio(a,data,bulk,out):
    _,start,size,_=audio_copies(a,data,bulk)[-1]
    bulk=bulk[start:start+size]
    at=a['at']
    bink=out.with_suffix('.binka')
    try:
        segments=[];off=0
        for j in range(a['blocks']):
            size=struct.unpack_from('<I',data,at+44+20*j)[0]
            seg=bulk[off:off+size];off+=size
            require(seg[:4]==b'SEEK','Unknown audio index')
            count=struct.unpack_from('<I',seg,11)[0]
            segments.append(seg[15+2*count:])
        require(off==len(bulk),'Audio bulk size mismatch')
        bink.write_bytes(data[at:at+28]+b''.join(segments))
        run('vgmstream-cli','-i','-o',out,bink)
        with wave.open(str(out)) as wav:
            require((wav.getnchannels(),wav.getframerate(),wav.getnframes())==(a['channels'],a['sr'],a['samples']),'Decoded audio length mismatch')
    finally:bink.unlink(missing_ok=True)
def encode_audio(a,src,data,bulk,portable=None):
    ch=a['channels'];sr=a['sr'];n=a['samples']
    pcm=ff('-i',src,'-vn','-map','0:a:0','-af',f'aresample={sr},apad,atrim=end_sample={n}',
           '-ar',sr,'-ac',ch,'-c:a','pcm_s16le','-f','s16le','pipe:1')
    require(len(pcm)==n*ch*2,'Bad PCM sample count')
    copies=audio_copies(a,data,bulk)
    if portable:
        with wave.open(str(portable),'wb') as dest:
            dest.setparams((ch,2,sr,0,'NONE','not compressed'))
            dest.writeframes(pcm)
    encoder=ct.CDLL(str(TOOLS/'binka.dll')).prism_encode_binka
    encoder.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.c_int,ct.c_int,ct.c_int,ct.c_void_p,ct.c_int,ct.POINTER(ct.c_int)]
    encoder.restype=ct.c_int
    buf=ct.create_string_buffer(max(len(pcm)+16384,65536));size=ct.c_int()
    rc=encoder(pcm,len(pcm),sr,ch,4,1,buf,len(buf),ct.byref(size))
    require(rc==0 and 28<size.value<=len(buf),f'Bink encoder failed ({rc})')
    snd=buf.raw[:size.value]
    require(snd[:4]==b'ABEU' and snd[5]==ch and struct.unpack_from('<II',snd,8)==(sr,n),'Bink header mismatch')
    groups,step=struct.unpack_from('<HH',snd,24)
    require(step==1 and groups>0,'Unsupported seek stride')
    table=list(struct.unpack_from('<'+'H'*groups,snd,28));raw=snd[28+2*groups:]
    if sum(table)!=len(raw):
        require(table[0]==0,'Invalid seek table')
        table=table[1:]+[len(raw)-sum(table)]
    require(min(table)>0 and sum(table)==len(raw),'Invalid Bink frame table')
    new=bytearray(data);stream=bytearray()
    for at,old,size0,base in copies:
        new[at:at+28]=snd[:24]+b'\0\0'+snd[26:28]
        pos=first=0
        original_offset=old
        for i in range(a['blocks']):
            desc=at+36+20*i;flags,idx,size,sz,start=struct.unpack_from('<5I',data,desc)
            require((flags,idx,sz,bulk[old:old+4])==(3,i+base,size,b'SEEK'),'Unexpected sound chunk')
            field=data.find(struct.pack('<QQQI',old,2**64-1,size,0x10501),0,at)
            require(field>0,'Missing sound resource descriptor')
            count=struct.unpack_from('<I',bulk,old+11)[0] if i+1<a['blocks'] else groups-first
            lens=table[first:first+count];total=sum(lens)
            require(count>0 and len(lens)==count,'Incorrect block count')
            block=bulk[old:old+11]+struct.pack('<I',count)+struct.pack('<'+'H'*count,0,*lens[:-1])+raw[pos:pos+total]
            struct.pack_into('<Q',new,field,len(stream));struct.pack_into('<Q',new,field+16,len(block))
            struct.pack_into('<II',new,desc+8,len(block),len(block))
            stream+=block;old+=size;pos+=total;first+=count
        require(old-original_offset==size0 and pos==len(raw),'Incomplete audio stream')
    return bytes(new),bytes(stream)

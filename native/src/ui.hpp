#pragma once
#include "pack.hpp"
#include <cmath>
#include <functional>
#include <cstdio>
#define STBI_ONLY_PNG
#define STBI_NO_STDIO
#define STB_IMAGE_IMPLEMENTATION
#include "../third_party/stb_image.h"
using Color = uint32_t;
constexpr int W = 1152, H = 648, S = 2;
constexpr Color cream = 0xfff3dd, apricot = 0xffbc72, sand = 0xeacbb2, night = 0x211421;
enum Mark { Title = NWords * NumLang, GameName, Mod, Nick, Version, Res, Scenes, SteamLabel, Number };
constexpr int FamLabels = Number + 2 + 2 * NumLang;
constexpr int FamTotal = FamLabels + 4 * NumLang;
enum Notice { Verified, NewLabel, StockOnly, Updating, Conflict };
constexpr int DiscordLabel=FamTotal+1+NumLang*9+4+NumLang+1+NumLang*5;
enum Action {
    None,
    Play,
    Options,
    About,
    Lang,
    Minimize,
    Quit,
    Back,
    Rescan,
    Choose,
    OpenFolder,
    Revert,
    Vanilla,
    Authorize,
    Activate,
    SteamStore,
    Auto,
    VoiceToggle,
    TextureToggle,
    OpenFam,
    Guide,
    Donate,
    Social,
    NoticeTelegram,
    Discord,
    Workshop,
    Pick = 100
};
enum Page {
    Home,
    Settings,
    Info,
    Languages,
    First,
    Waiting,
    CloseGame,
    Confirm,
    Unsupported,
    Error,
    Busy,
    Playing,
    Instructions,
    Undo
};
struct ScreenState {
    Page page = Home;
    int lang = 0, manual = -1, hot = None, down = None, focus = None;
    bool installed = false, hasSteam = false, voice = true, textures = true;
    int notice=0;
    int opening=0;
    bool scenesActive = false, texturesActive = false;
    PackState state = Incompatible;
};
struct Hit {
    int a;
    float x, y, w, h;
    bool in(float X, float Y) const { return X >= x && X < x + w && Y >= y && Y < y + h; }
};
inline Color blend(Color a, Color b, int f) {
    if (f <= 0) return a;
    if (f >= 256) return b;
    auto m = 0x00ff00ffu;
    return ((((a & m) * (256 - f) + (b & m) * f) >> 8) & m) |
           ((((a & 0xff00) * (256 - f) + (b & 0xff00) * f) >> 8) & 0xff00);
}
inline float sat(float x) { return std::max(0.f, std::min(x, 1.f)); }
struct Mask {
    int w, h, em;
    const Byte *d;
};
struct Renderer {
    static constexpr int stride = W * S;
    vector<Color> img, base, displayPixels;
    vector<Byte> types;
    vector<Mask> labels;
    vector<Hit> hits;
    ScreenState u;
    Renderer(Block art, Block type) {
        int x, y, k;
        Byte *raw = stbi_load_from_memory(art.p, (int)art.n, &x, &y, &k, 4);
        if (!raw || type.n < 8) throw 1;
        base.resize(stride * H * S);
        displayPixels.resize(W * H);
        auto pix = [&](int i, int j) -> Color {
            auto p = raw + 4 * (i + j * x);
            return p[0] * 65536u + p[1] * 256u + p[2];
        };
        for (int j = 0; j < H * S; j++)
            for (int i = 0; i < stride; i++) {
                float a = float(i) / stride, b = float(j) / (H * S), X = a * (x - 1), Y = b * (y - 1);
                int ix = (int)X, iy = (int)Y, q = int(256 * (X - ix));
                Color c = blend(blend(pix(ix, iy), pix(ix + 1, iy), q),
                                blend(pix(ix, iy + 1), pix(ix + 1, iy + 1), q), int(256 * (Y - iy)));
                float shade = .14f*sat((.52f-a)/.21f)*sat((b-.34f)/.25f)+.04f*sat((b-.80f)/.2f);
                base[j * stride + i] = blend(c, 0x100c1a, int(256 * shade));
            }
        stbi_image_free(raw);
        uint32_t meta[2];
        memcpy(meta, type.p, 8);
        if (meta[0] > 80000000 || meta[1] != DiscordLabel + 1 + NumLang) throw 2;
        types.resize(meta[0]);
        if (stbi_zlib_decode_buffer((char *)types.data(), int(types.size()), (const char *)type.p + 8,
                                    int(type.n - 8)) != (int)types.size())
            throw 3;
        size_t off = 0;
        for (uint32_t i = 0; i < meta[1]; i++) {
            if (off + 6 > types.size()) throw 4;
            uint16_t dim[3];
            memcpy(dim, types.data() + off, 6);
            off += 6;
            labels.push_back({dim[0], dim[1], dim[2], types.data() + off});
            off += size_t(dim[0]) * dim[1];
            if (off > types.size()) throw 5;
        }
        img = base;
    }
    void pixel(int x, int y, Color c, int a = 256) {
        if ((unsigned)x < stride && (unsigned)y < H * S) {
            auto &t = img[y * stride + x];
            t = blend(t, c, a);
        }
    }
    void box(float x, float y, float w, float h, float r, Color c, int alpha = 256, float stroke = 0,
             Color end = 0) {
        float cx = x + w / 2, cy = y + h / 2;
        for (int j = int(y * S) - 1; j <= (y + h) * S; j++)
            for (int i = int(x * S) - 1; i <= (x + w) * S; i++) {
                float u = (i + .5f) / S, v = (j + .5f) / S;
                float dx = fabsf(u - cx) - w / 2 + r, dy = fabsf(v - cy) - h / 2 + r;
                float d = (dx > 0 && dy > 0 ? sqrtf(dx * dx + dy * dy) : std::max(dx, dy)) - r;
                float a = sat(.5f - d * S);
                if (stroke) a -= sat(.5f - (d + stroke) * S);
                if (a > 0) pixel(i, j, end ? blend(c, end, int(256 * (u - x) / w)) : c, int(alpha * a));
            }
    }
    void circ(float x, float y, float r, Color c, int a = 256, float stroke = 0) {
        box(x - r, y - r, 2 * r, 2 * r, r, c, a, stroke);
    }
    void seg(float x1, float y1, float x2, float y2, float thick, Color c, int a = 256) {
        float dx = x2 - x1, dy = y2 - y1, L = std::max(.01f, dx * dx + dy * dy);
        for (int y = int((std::min(y1, y2) - thick) * S); y < (std::max(y1, y2) + thick) * S; y++)
            for (int x = int((std::min(x1, x2) - thick) * S); x < (std::max(x1, x2) + thick) * S; x++) {
                float u = (x + .5f) / S - x1, v = (y + .5f) / S - y1, t = sat((u * dx + v * dy) / L);
                u -= dx * t;
                v -= dy * t;
                pixel(x, y, c, int(a * sat(.5f + S * (thick * .5f - sqrtf(u * u + v * v)))));
            }
    }
    using P = std::pair<float, float>;
    void shape(float x, float y, float r, std::initializer_list<P> list, Color c, int a = 256) {
        vector<P> points;
        float lo = 99999, hi = -9999;
        for (auto q : list) {
            points.push_back({(x + r * q.first) * S, (y + r * q.second) * S});
            lo = std::min(lo, points.back().second);
            hi = std::max(hi, points.back().second);
        }
        for (int j = int(lo); j <= hi; j++) {
            vector<float> cross;
            auto prev = points.back();
            float v = j + .5f;
            for (auto f : points) {
                if ((f.second > v) != (prev.second > v))
                    cross.push_back(f.first +
                                    (v - f.second) * (prev.first - f.first) / (prev.second - f.second));
                prev = f;
            }
            std::sort(cross.begin(), cross.end());
            for (size_t z = 0; z + 1 < cross.size(); z += 2)
                for (int i = int(cross[z] + .5f); i < cross[z + 1]; ++i)
                    pixel(i, j, c, a);
        }
    }
    void glint(float x, float y, float s, Color c, int a = 256) {
        shape(x, y, s,
              {{0.f, -1.f}, {.2f, -.24f}, {1.f, 0.f}, {.2f, .24f}, {0.f, 1.f}, {-.2f, .24f}, {-1.f, 0.f}, {-.2f, -.24f}}, c, a);
    }
    void fox(float x, float y, float r, Color c) {
        for (int side : {-1, 1}) {
            auto u = [&](float i) { return x + side * r * i; };
            shape(x, y, r,
                  {{0.f, -.43f},
                   {.39f * side, -.52f},
                   {.94f * side, -1.f},
                   {.82f * side, -.02f},
                   {side * 1.01f, .18f},
                   {side * .65f, .31f},
                   {side * .83f, .43f},
                   {.35f * side, .61f},
                   {0.f, .96f}},
                  c);
            shape(x, y, r, {{side * .48f, -.35f}, {.8f * side, -.72f}, {.68f * side, -.12f}}, 0x9b4829);
            seg(u(.22f), y + .22f * r, u(.56f), y + .09f * r, r * .113f, night);
        }
        shape(x, y, r, {{-.13f, .52f}, {.13f, .52f}, {0.f, .68f}}, night);
        glint(x, y - r * .19f, r * .22f, 0xb95431);
    }
    void flower(float x, float y, float r, Color c) {
        for (int i = 0; i < 5; i++) {
            float a = 6.283185f * i / 5;
            circ(x + r * .55f * sinf(a), y - r * .55f * cosf(a), r * .385f, c);
        }
        circ(x, y, r * .205f, 0xc6432d);
    }
    float txt(int id, float x, float y, float em, Color col, float limit = 1000, int align = 0,
              int opacity = 256) {
        const Mask &m = labels.at(id);
        float scale = std::min(em / m.em, limit / m.w);
        float width = m.w * scale;
        if (align == 0)
            x -= width / 2;
        else if (align == 1)
            x -= width;
        float ratio = scale * S;
        int dx = int(x * S + .5f), dy = int(y * S - m.h * ratio / 2 + .5f);
        for (int j = 0; j < m.h * ratio; j++) {
            float v = std::max(0.f, (j + .5f) / ratio - .5f);
            int iy = std::min(m.h - 1, int(v)), jy = std::min(m.h - 1, iy + 1);
            float fy = v - iy;
            for (int i = 0; i < m.w * ratio; i++) {
                float f = std::max(0.f, (i + .5f) / ratio - .5f);
                int ix = std::min(m.w - 1, int(f)), jx = std::min(m.w - 1, ix + 1);
                float fx = f - ix;
                auto aa = m.d + iy * m.w, bb = m.d + jy * m.w;
                float a = (aa[ix] * (1 - fx) + aa[jx] * fx) * (1 - fy) + (bb[ix] * (1 - fx) + bb[jx] * fx) * fy;
                if (a > 0) pixel(dx + i, dy + j, col, int(a * opacity / 255));
            }
        }
        return width;
    }
    int t(Word key) const { return u.lang * NWords + key; }
    bool hot(int a) const { return a && (u.hot == a || u.focus == a); }
    void hit(int id, float x, float y, float w, float h) {
        if (!id) return;
        hits.push_back({id, x, y, w, h});
        if (u.focus == id && u.page != Busy) diamond(x-6,y+h*.5f,4,apricot);
    }
    int find(int x, int y) const {
        for (auto it = hits.rbegin(); it != hits.rend(); ++it)
            if (it->in(x, y)) return it->a;
        return 0;
    }
    void glyph(int action, float x, float y, Color col) {
        auto l = [&](float a, float b, float d, float e, float s = 1.75f) {
            seg(x + a, y + b, x + d, y + e, s, col);
        };
        if (action == Minimize) l(-6, 3, 6, 3);
        if (action == Back || action == Quit) {
            l(-5.5f, -5.5f, 5.5f, 5.5f);
            l(-5.5f, 5.5f, 5.5f, -5.5f);
        }
        if (action == About) {
            circ(x, y, 9, col, 256, 1.6f);
            l(0, 0, 0, 4, 2);
            circ(x, y - 4, 1.25f, col);
        }
        if (action == Options) {
            for (int j = -1; j <= 1; j++) {
                float cy = 6 * j, cx = j == 0 ? 3 : -3;
                l(-9, cy, cx - 2, cy, 1.6f);
                l(cx + 2, cy, 9, cy, 1.6f);
                circ(x + cx, y + cy, 2.6f, col, 256, 1.6f);
            }
        }
        if (action == Lang) {
            circ(x, y, 8.5f, col, 256, 1.4f);
            l(-7.5, 0, 7.5, 0, 1.3f);
            for (int i = 0; i < 24; i++) {
                float a = i * 6.283185f / 24, b = (i + 1) * 6.283185f / 24;
                l(cosf(a) * 3.6f, sinf(a) * 8, cosf(b) * 3.6f, sinf(b) * 8, 1.3f);
            }
        }
        if (action == Play) shape(x, y, 1, {{-6.f, -10.f}, {10.f, 0.f}, {-6.f, 10.f}}, col);
    }
    // The dry brush is deterministic. It stays fixed while the mouse moves.
    static unsigned speck(int x,int y){
        unsigned n=unsigned(x)*0x1f123bb5u+unsigned(y)*0xc9b03a49u;
        n^=n>>15;n*=0x7feb352du;n^=n>>16;return n;
    }
    void brush(float x,float cy,float w,float h,Color c,Color edge,float tilt=0,int a=256){
        for (int j=0;j<int(h*S);++j){
            float f=j/(S*h), dy=(f-.5f)*h;
            unsigned n=speck(j/3,71);
            float l=x+3+float(n%12)*.75f+5*(1-f);
            float r=x+w-18+float(speck(j/4,90)%19)+f*2;
            if (j%13<3) r-=float(n%29);
            if (j%17<2) l+=float(n%16);
            if (f<.08f||f>.92f) {l+=float(n%26);r-=float(n%28);}
            for(int k=int(l*S);k<r*S;++k){
                int t=int(cy*S+dy*S-tilt*(k-x*S)/w);
                unsigned seed=speck(k,j);
                float worn=std::min(float(k)/S-l,r-float(k)/S);
                int opacity=a;
                if ((seed%117)==0 || worn<12 && n%13<3) opacity=opacity/3;
                if (worn<9 && (seed%7)==0)continue;
                int grade=int(116*f+66*(k/S-x)/w+int(seed%20));
                pixel(k,t,blend(c,edge,grade),opacity);
            }
        }
    }
    void diamond(float x,float y,float s,Color c,int a=256) {
        shape(x,y,s,{{0.f,-1.f},{1.f,0.f},{0.f,1.f},{-1.f,0.f}},c,a);
    }
    void button(int action, int id, int x, int y, int w, int h, bool primary=false, int icon=0,bool available=true) {
        bool hi=hot(action)&&available;
        float mid=y+h*.5f+(u.down==action?2:0);
        if(available)hit(action,x,y,w,h);
        Color ink=available?(hi?0xffdfa0:cream):0x876b70;
        if(primary){
            brush(float(x-6),mid+1,float(w+12),float(h-4),hi?0xff6c27:0xeb2930,hi?0xe72b18:0xa7002d,2);
            txt(id,x+w*.5f,mid,20,cream,w-45);
        } else {
            if(hi)brush(float(x-4),mid,float(w+8),float(h-3),0x942135,0x580f20,1,228);
            seg(x+8,y+h-1,x+w-9,y+h-2,1,hi?0xffbc78:0xe6a575,hi?230:80);
            diamond(x+10,mid,3,hi?cream:0xdb6249);
            if(icon)glyph(icon,x+32,mid,apricot);
            txt(id,x+(icon?51.f:26.f),mid,17,ink,w-(icon?60:36),-1);
        }
    }
    // Restore the still image before each pulse, even after a menu change.
    void lantern(float phase) {
        if(u.page!=Home)return;
        auto pool=[&](int x,int y,int r,Color light,float strength){
            for(int j=std::max(0,y-r);j<std::min(y+r,H);++j)
            for(int i=std::max(0,x-r);i<std::min(x+r,W);++i){
                float d=1.f-float((i-x)*(i-x)+(j-y)*(j-y))/(r*r);
                if(d<=0)continue;
                const auto* p=&img[j*S*stride+i*S];
                auto c=blend(blend(p[0],p[1],128),blend(p[stride],p[stride+1],128),128);
                displayPixels[j*W+i]=blend(c,light,int(d*d*strength));
            }
        };
        pool(641,380,65,0x68f6ff,23+14*sinf(phase*2.8f)+7*cosf(phase*5.3f));
        pool(1090,129,102,0xffca66,12+9*sinf(phase*1.65f));
        pool(563,591,48,0xff6e2c,11+10*sinf(phase*1.65f));
    }
    void menu();
    void dialog();
    void render(ScreenState model) {
        u = model;
        hits.clear();
        img = base;
        menu();
        if (u.page != Home) {
            hits.clear();
            dialog();
        }
        for (int j = 0; j < H; j++)
            for (int i = 0; i < W; i++) {
                const Color *v = &img[j * S * stride + i * S];
                Color ll = blend(v[0], v[1], 128), rr = blend(v[stride], v[stride + 1], 128);
                displayPixels[j * W + i] = blend(ll, rr, 128);
            }
    }
};

inline void Renderer::menu(){
    const Color amber=0xffbf75, rice=0xffebca, carmine=0xe62736;
    auto loaded=u.installed;
    // Upper-right hanging shop tags.
    for (int i=0; i<3;++i) {
        int id=i==0?Lang:i==1?Minimize:Quit;
        float x=i==0?987.f:i==1?1056.f:1105.f;
        float r=i==0?39.f:21.f;
        bool hi=hot(id);
        shape(x,0,1,{{-r,0.f},{r,0.f},{r,54.f},{0.f,48.f},{-r,54.f}},hi?0xb7232d:0x1a0d1e,239);
        seg(x-r+3,0,x-r+3,49,.8,amber,100);
        seg(x+r-3,0,x+r-3,49,.8,amber,100);
        if(!i) {
            glyph(Lang,x-17,25,rice);
            txt(t(W_id),x+11,25,15,rice,34);
        } else glyph(id,x,25,rice);
        hit(id,x-r,0,r*2,54);
    }
    float name=txt(GameName,137,243,12,0xffdbb0,256,-1);
    diamond(148+name,243,3,carmine);txt(Mod,161+name,243,12,rice,65,-1);
    auto play=loaded?Play:SteamStore;
    float nudge=hot(play)?10.f:0.f;
    float cy=323+(u.down==play?2.f:0.f);
    hit(play,40,280,393,81);
    brush(25+nudge,cy+5,414,64,0x580923,0x7b071f,6);
    brush(24+nudge,cy+2,426,66,hot(play)?0xff7327:0xfd3532,hot(play)?0xff3927:0xc30834,7);
    seg(52+nudge,cy-30,285+nudge,cy-36,1,0xffcb7b,150);
    seg(163+nudge,cy+35,390+nudge,cy+27,1,0x9b1925,175);
    fox(87+nudge,cy-1,17,rice);
    txt(t(loaded?W_play:W_store),128+nudge,cy-1,34,0xfff1d3,250,-1);
    auto entry=[&](int act,int label,float yy){
        bool hi=hot(act);
        float x=hi?88:78;
        hit(act,55,yy-15,343,30);
        if(hi)brush(36,yy,344,30,0xa41a26,0x6f051e,4,205);
        diamond(x,yy,hi?7:5,hi?rice:carmine);
        diamond(x,yy,2,hi?carmine:rice);
        txt(label,x+26,yy,19,hi?0xffd199:(act==Workshop?amber:rice),315,-1);
    };
    if(u.opening){
        brush(36,379,344,30,0x722123,0x532024,5,208);
        txt(DiscordLabel+1+u.lang,77,379,17,amber,140,-1);
        txt(t(W_working),230,379,14,rice,132,-1);
        float x=61+float(u.opening%10)*27;
        seg(60,393,365,393,1,amber,90);
        seg(x,393,x+55,393,2,amber,245);
        hit(Workshop,55,364,343,30);
    }else entry(Workshop,DiscordLabel+1+u.lang,379);
    entry(Options,t(W_settings),410);
    entry(Guide,FamTotal+1+9*u.lang,441);
    entry(About,t(W_about),472);
    // Tapered rule and seals, like the open/closed markers at the bar.
    auto rule=[&](float y){
        seg(57,y,368,y-1,.85f,0xffbf78,114);
        diamond(56,y,3,amber);diamond(374,y-1,2,amber);
    };
    rule(493);
    auto note=[&](float x,float y,int label,bool live,float limit){
        Color color=live?0x9ff1e9:0xe7a36f;
        diamond(x,y,5,color);diamond(x,y,2,0x2a101b);
        if(live)diamond(x,y,1.4f,cream);
        txt(label,x+15,y,14.5,live?rice:0xdcb5a5,limit,-1);
    };
    if(loaded && u.notice) {
        const int langBase=FamTotal+1+NumLang*9+4+NumLang+1+u.lang*5;
        diamond(62,515,5,amber); diamond(62,515,2,night);
        txt(langBase+u.notice-1,77,515,15.5f,0xffcb93,377,-1);
        hit(NoticeTelegram,52,529,414,28);
        const auto c=hot(NoticeTelegram)?cream:0xadeae8;
        shape(62,542,1,{{-8.f,0.f},{8.f,-7.f},{5.f,8.f},{-1.f,4.f},{3.f,-3.f},{-4.f,2.f}},c,245);
        auto tw=txt(langBase+4,77,542,15.5f,c,377,-1);
        if(hot(NoticeTelegram))seg(77,553,77+tw,553,.7f,c,180);
    }else{
    note(62,516,t(loaded?W_found:u.hasSteam?W_missing:W_noSteam),loaded,148);
    if (u.hasSteam)note(238,516,loaded&&u.state==On?t(W_enabled):loaded&&u.state==Off?t(W_disabled):SteamLabel,loaded&&u.state==On,162);
    if (loaded) {
        note(62,541,FamLabels+4*u.lang+1,u.scenesActive,146);
        note(238,541,FamLabels+4*u.lang,u.texturesActive,172);
    }
    }
    const int supportLabel = FamTotal+1+NumLang*9+4;
    const int links[]={Social,Discord,Donate};
    const int marks[]={supportLabel+NumLang,DiscordLabel,supportLabel+u.lang};
    const float left[]={62,183,295}, widths[]={116,108,185};
    const Color colors[]={0xb6e9ea,0xb9baff,0xffbf81};
    for(int i=0;i<3;i++){
        const int id=links[i];
        const float x=left[i], y=579.f,width=widths[i];
        const bool hover=hot(id);
        const Color c=hover?cream:colors[i];
        hit(id,x-12,y-17,width,35);
        if(hover)brush(x-17,y,width+5,32,0xb21830,0x68142c,2,210);
        if(id==Donate){
            flower(x,y,9,hover?0xffc469:0xf65554);
            diamond(x,y,2.6,cream);
        }else if(id==Discord){
            shape(x,y,1,{{-10.f,4.f},{-9.f,-1.f},{-6.f,-6.f},{-3.f,-7.f},{-2.f,-5.f},
                {2.f,-5.f},{3.f,-7.f},{6.f,-6.f},{9.f,-1.f},{10.f,4.f},{5.f,7.f},{3.f,5.f},
                {5.f,4.f},{0.f,5.f},{-5.f,4.f},{-3.f,5.f},{-5.f,7.f}},c);
            for(int j:{-1,1})circ(x+j*3.5f,y,1.8f,night);
        }else{
            shape(x,y,1,{{-10.f,0.f},{9.f,-8.f},{5.f,9.f},{-2.f,4.f},{4.f,-4.f},{-5.f,2.f}},c,249);
        }
        float len=txt(marks[i],x+15,y,15.f,c,width-49,-1);
        float end=x+len+22;
        seg(end,y+2,end+6,y-4,1.2f,c);seg(end,y-4,end+6,y-4,1.2f,c);seg(end+6,y-4,end+6,y+2,1.2f,c);
    }
    float by=txt(t(W_author),57,618,13,0xe4ae99,135,-1);
    txt(Nick,67+by,618,15,amber,170,-1);
    txt(Version,402,618,13,rice,55,1,193);
}
inline void Renderer::dialog(){
    Page page=u.page;
    const bool side=page==Settings||page==Instructions;
    box(0,0,W,H,0,0x0d0713,side?75:152);
    int w=page==Languages?820:(side?592:560);
    int h=page==Languages?452:(side?588:(page==Info?398:320));
    float x=(W-w)/2,y=(H-h)/2;
    if(side)x=34;
    if(side)box(0,0,610,H,0,0x110814,250);
    box(x+9,y+10,w,h,1,0x050414,158);
    box(x,y,w,h,0,0x20101e,256,0,0x100917);
    box(x+1,y+1,w-2,h-2,0,0x9f4350,229,1.5f);
    box(x+7,y+7,w-14,h-14,0,0xe5a76c,136,1);
    for(int sx:{-1,1})for(int sy:{-1,1}){
        float a=x+(sx>0?w-8:8),b=y+(sy>0?h-8:8);
        diamond(a,b,8,0x9d1830);diamond(a,b,4,0xffc891);
        seg(a-sx*12,b,a-sx*46,b,2,0xedab78);
        seg(a,b-sy*12,a,b-sy*46,2,0xedab78);
    }
    int heading = t(W_about);
    bool dismiss = true;
    switch (page) {
    case Instructions:
        heading = FamTotal + 1 + 9*u.lang;
        break;
    case Settings:
        heading = t(W_settings);
        break;
    case Languages:
        heading = t(W_language);
        break;
    case First:
        heading = t(W_first);
        break;
    case Waiting:
        heading = SteamLabel;
        break;
    case CloseGame:
        heading = t(W_running);
        break;
    case Confirm:
        heading = GameName;
        break;
    case Unsupported:
        heading = t(W_mismatch);
        break;
    case Error:
        heading = t(W_error);
        break;
    case Busy:
        heading = t(W_working);
        dismiss = false;
        break;
    case Playing:
        heading = t(W_running);
        break;
    case Undo:
        heading = t(W_restore);
        break;
    default:
        break;
    }
    if (dismiss) {
        int cx = x + w - 38, cy = y + 37;
        circ(cx, cy, 16, hot(Back) ? 0xd12737 : 0x4a1e2b);
        glyph(Back, cx, cy, cream);
        hit(Back, cx - 17, cy - 17, 34, 34);
    }
    brush(x+18,y+44,w-86,50,0xc42232,0x661023,3);fox(x+51,y+43,13,cream);
    txt(heading, x + 79, y + 43, 25, cream, w - 174, -1);
    seg(x + 33, y + 81, x + w - 33, y + 81, 1, apricot, 72);
    if (page == Languages) {
        for (int i = 0; i < NumLang; i++) {
            int col = i % 3, row = i / 3, bx = x + 31 + col * 256, by = y + 105 + row * 52, id = Pick + i;
            bool chosen = u.lang == i;
            if (chosen || hot(id)) {
                box(bx, by, 243, 44, 8, chosen ? 0xa31f32 : 0x462838);
                if (chosen) box(bx, by, 243, 44, 8, apricot, 190, 1.2f);
            }
            txt(i * NWords + W_name, bx + 15, by + 22, 16.5f, chosen ? apricot : cream, 195, -1);
            if (chosen) {
                seg(bx + 214, by + 22, bx + 218, by + 26, 2, apricot);
                seg(bx + 218, by + 26, bx + 227, by + 17, 2, apricot);
            }
            hit(id, bx, by, 243, 44);
        }
        button(Auto, t(W_auto), W / 2 - 125, y + h - 66, 250, 42, u.manual < 0);
        return;
    }
    if(page==Instructions){
        for(int j=0;j<4;++j){
            float cy=y+142+110*j;
            diamond(x+64,cy,25,0x71132a);
            diamond(x+64,cy,23,0xffb172);
            diamond(x+64,cy,21,0x9a1931);
            txt(FamTotal+1+NumLang*9+j,x+64,cy,18,cream,24);
            txt(heading+1+2*j,x+103,cy-15,19,cream,w-142,-1);
            txt(heading+2+2*j,x+103,cy+16,16,sand,w-142,-1);
            if(j<3)seg(x+42,cy+55,x+w-42,cy+55,1,apricot,52);
        }
        seg(x+33,y+h-61,x+w-33,y+h-61,1,apricot,72);
        txt(t(W_only),x+w/2,y+h-35,14,sand,w-70);
        return;
    }
    if(page==Settings){
        int l=int(x)+38,r=int(x)+w-38;
        const bool canModify=u.installed&&(u.notice==Verified||u.notice==NewLabel);
        const bool editable=canModify&&(u.state==On||u.state==Off);
        auto option=[&](int act,int label,int yy,bool on,int width){
            if(editable)hit(act,l,yy-26,width,52);
            if(hot(act)&&editable)brush(l-9,yy,width+17,45,0x932531,0x440c24,2,168);
            float cx=l+width-36;
            txt(label,l+2,yy,19,editable?cream:0xb48e87,width-92,-1);
            box(cx-30,yy-12,60,24,12,on?0xcb1733:0x39212e,252);
            box(cx-30,yy-12,60,24,12,on?0xf47450:0x936a67,225,1);
            circ(cx+(on?17:-17),yy,10,on?0xffdec0:0x967b83);
            if(on)flower(cx+17,yy,6.6,0xe33233);
            seg(l,yy+26,l+width,yy+26,1,0xe4b37d,48);
        };
        option(VoiceToggle,Number+1+2*u.lang+(u.voice?0:1),int(y)+122,u.voice,516);
        option(TextureToggle,FamLabels+4*u.lang+(u.textures?2:3),int(y)+182,u.textures,516);
        txt(SteamLabel,l,y+248,19,apricot,120,-1);
        txt(t(u.installed?W_found:u.hasSteam?W_missing:W_noSteam),r,y+248,16,u.installed?0x9ff1e9:apricot,315,1);
        button(Rescan,t(W_search),l,y+271,246,43);
        button(Choose,t(W_select),l+270,y+271,246,43);
        button(OpenFolder,t(W_folder),l,y+321,246,43,false,0,u.installed);
        button(SteamStore,t(W_store),l+270,y+321,246,43);
        txt(GameName,l,y+401,12,apricot,256,-1);
        if (u.installed && !canModify) {
            const int line=FamTotal+1+NumLang*9+4+NumLang+1+u.lang*5+u.notice-1;
            txt(line,r,y+401,15,apricot,270,1);
        } else {
            txt(t(u.state==On?W_enabled:u.state==Off?W_disabled:u.installed?W_mismatch:W_missing),r,y+401,15,u.state==On?0x9ff1e9:apricot,230,1);
        }
        button(Lang,t(W_language),l,y+424,246,43,false,Lang);
        button(OpenFam,Number+1+2*NumLang,l+270,y+424,246,43);
        button(Revert,t(W_restore),l,y+474,516,43,false,0,canModify&&(u.state==On||u.state==Recover));
        txt(t(W_only),x+w/2,y+549,14,sand,w-70);
        return;
    }
    if (page == Info) {
        txt(GameName, W / 2, y + 122, 18, cream, w - 54);
        txt(Scenes, W / 2 - 142, y + 172, 16, apricot, 126);
        txt(FamTotal, W / 2, y + 172, 16, apricot, 126);
        txt(Res, W / 2 + 142, y + 172, 16, cream);
        txt(t(W_author), W / 2, y + 210, 15, sand, 260);
        txt(Nick, W / 2, y + 240, 23, apricot);
        constexpr int sl = FamTotal+1+NumLang*9+4;
        button(Social,sl+NumLang,x+32,y+268,136,40);
        button(Discord,DiscordLabel,x+177,y+268,130,40);
        button(Donate,sl+u.lang,x+320,y+268,208,40,true);
        txt(t(W_only), W / 2, y + 333, 15, cream, w - 65);
        txt(Version, W / 2, y + 361, 14, sand);
        return;
    }
    auto row = [&](Word k, int yy, float sz = 18, Color c = cream) { txt(t(k), W / 2, y + yy, sz, c, w - 56); };
    auto primary = [&](int id, Word k) { button(id, t(k), x + 39, y + h - 86, w - 78, 54, true); };
    if (page == First) {
        row(W_note1, 125);
        row(W_note2, 166, 17, sand);
        primary(Authorize, W_verify);
    } else if (page == Waiting || page == CloseGame) {
        row(page == Waiting ? W_wait : W_quit, 133);
        row(W_only, 173, 16, sand);
        primary(Back, W_cancel);
    } else if (page == Confirm) {
        txt(GameName, W / 2, y + 130, 17, cream, 432);
        row(W_only, 174, 16, sand);
        primary(Activate, W_enable);
    } else if (page == Playing) {
        row(W_only, 150);
        primary(Back, W_exit);
    } else if (page == Undo) {
        txt(GameName, W / 2, y + 127, 17, apricot, 432);
        row(u.state == Recover ? W_mismatch : W_enabled, 174, 16, sand);
        primary(Revert, W_restore);
    } else if (page == Unsupported) {
        row(W_help, 127);
        row(W_only, 170, 16, sand);
        if (u.state == Recover)
            primary(Revert, W_restore);
        else
            primary(Vanilla, W_original);
    } else if (page == Error) {
        row(W_help, 149);
        primary(Rescan, W_search);
    } else if (page == Busy) {
        for (int i = -1; i <= 1; i++)
            glint(W / 2 + 28 * i, y + 155, 9, apricot, 256 - abs(i) * 110);
        row(W_only, 233, 16, sand);
    }
}

#pragma once
#include "ui.hpp"

// Startup is rendered offscreen while the normal file scan is running.
// Draw only the wordmark on true black, then uncover the real menu.
struct Studio {
    static constexpr float duration=2.34f, revealAt=1.81f;
    Mask font[7]{};
    vector<Color> frame;
    float paintTime=0;
    static float rise(float t,float a,float b){
        float x=sat((t-a)/(b-a));
        return x*x*(3-2*x);
    }
    static float edgeAt(float t,int y){
        return (W+426.f)*rise(t,revealAt,duration)-358.f+y*.52f;
    }
    static int bounded(int x,int max){return std::max(0,std::min(x,max));}
    static float randv(int x,int y){return (Renderer::speck(x,y)&65535)/65535.f;}
    static Color mix(Color a,Color b,float k){return blend(a,b,int(k*256));}
    explicit Studio(Block words){
        if(!words.p)throw 10;
        size_t offset=0;
        for(auto &g:font){
            uint16_t dim[3];
            if(offset+6>words.n)throw 11;
            memcpy(dim,words.p+offset,6);offset+=6;
            g={dim[0],dim[1],dim[2],words.p+offset};
            offset+=size_t(g.w)*g.h;
            if(!g.w||!g.h||g.w>W||g.h>H||offset>words.n)throw 12;
        }
        frame.resize(W*H);
    }
    // Pre-rasterized at double size. Interpolate vertically for subpixel motion.
    void label(int n,int cx,float cy,float visibility){
        if(visibility<=0)return;
        auto &m=font[n];int w=(m.w+1)/2,h=(m.h+1)/2;
        float top=cy-h*.5f;
        int x0=cx-w/2, y0=int(top);
        float f=top-y0;
        for(int j=0;j<=h;j++){
            if((unsigned)(j+y0)>=H)continue;
            auto at=[&](int i,int v){
                if((unsigned)v>=m.h || (unsigned)i>=m.w)return 0;
                auto p=m.d+v*m.w+i;
                return p[0]+(i+1<m.w?p[1]:0);
            };
            for(int i=0;i<w;i++){
                if((unsigned)(i+x0)>=W)continue;
                int q=2*j, u=2*i;
                float v=(at(u,q)+at(u,q+1))*(1-f)+(at(u,q-2)+at(u,q-1))*f;
                if(v==0)continue;
                // The dot on the "i" in the 136-em wordmark echoes the gold edge.
                bool point=n==0 && u>=238 && u<276 && q<24;
                Color ink=n?0xd4d2d0:(point?0xffac50:0xf8f7f5);
                frame[(y0+j)*W+x0+i]=blend(0,ink,int(v*visibility*(64.f/255)+.5f));
            }
        }
    }
    void draw(float t,const vector<Color>&menu){
        if(t>=duration){frame=menu;paintTime=t;return;}
        if(t>=.8f && t<=revealAt && paintTime>=.8f && paintTime<=revealAt){
            paintTime=t;return;
        }
        paintTime=t;
        std::fill(frame.begin(),frame.end(),0);
        float first=rise(t,.035f,.51f);
        label(0,W/2,306+8*(1-first)*(1-first),first);
        float second=rise(t,.31f,.79f);
        for(int i=0;i<6;i++)
            label(i+1,W/2+int((i-2.5f)*22),368+5*(1-second)*(1-second),second);
        if(t<=revealAt)return;
        // Deterministic dry-brush edge stays locked to the wipe, not the frame rate.
        for(int y=0;y<H;y++){
            float edge=edgeAt(t,y)+13*randv(y/4,2)+7*randv(y,4)+9*sinf(.026f*y);
            int limit=bounded(int(edge-43),W),end=bounded(int(edge+35),W);
            std::copy_n(menu.data()+y*W,limit,frame.data()+y*W);
            for(int x=limit;x<end;x++){
                float d=(x-edge)+randv(x/16,y/2)*8;
                auto &c=frame[y*W+x];
                c=mix(c,menu[y*W+x],sat(.5f-d*.025f));
                c=mix(c,0xc41a29,.81f*sat(1-fabsf(d+4)/18.f));
                if(d>7&&d<11)c=mix(c,0xffbd56,.79f);
            }
        }
    }
};

#pragma once
// Slow path for re-packed or localized builds. An unknown executable, a changed
// gameplay chunk or an unverifiable tool must never enable a native overlay.
namespace senko_profile {
#include "profile.inc"

#ifdef _WIN32
struct Handle {
    HANDLE h=nullptr;
    Handle()=default;
    Handle(const Handle&)=delete;
    Handle& operator=(const Handle&)=delete;
    void reset() { if(h&&h!=INVALID_HANDLE_VALUE)CloseHandle(h);h=nullptr; }
    ~Handle(){reset();}
};
inline bool shaMatches(const string& bytes,const char* signature) {
    BCRYPT_ALG_HANDLE provider=nullptr;
    BCRYPT_HASH_HANDLE h=nullptr;
    std::array<Byte,32> out{};
    bool ok=BCryptOpenAlgorithmProvider(&provider,BCRYPT_SHA256_ALGORITHM,nullptr,0)>=0 &&
        BCryptCreateHash(provider,&h,nullptr,0,nullptr,0,0)>=0 &&
        BCryptHashData(h,(PUCHAR)bytes.data(),ULONG(bytes.size()),0)>=0 &&
        BCryptFinishHash(h,out.data(),ULONG(out.size()),0)>=0;
    if(h)BCryptDestroyHash(h);
    if(provider)BCryptCloseAlgorithmProvider(provider,0);
    if(!ok)return false;
    constexpr char hex[]="0123456789abcdef";
    for(size_t i=0;i<out.size();i++)
        if(signature[2*i]!=hex[out[i]>>4]||signature[2*i+1]!=hex[out[i]&15])return false;
    return true;
}
inline bool sameCatalogue(const string& report,bool classic=false) {
    if(report.empty() || report.size()>4*1024*1024 || report.find('\0')!=string::npos)return false;
    std::map<string,string> rows;
    std::istringstream input(report);
    const string letters="0123456789abcdef";
    const string loc="../../../PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Text/DA_LocalizeTextData_";
    string line;
    size_t localized=0;
    while(std::getline(input,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        if(line.empty()||line.size()>2048 || rows.size()>=cookedCount)return false;
        string stem,id,hash,kind,size,path;
        std::istringstream r(line);
        if(!(r>>stem>>id>>hash>>kind>>size) || !std::getline(r>>std::ws,path))return false;
        if(stem!="PUKEY_GODDESS_SHOT_TRICK-Windows" || id.size()!=24 ||
           hash.size()!=64 || id.find_first_not_of(letters)!=string::npos ||
           hash.find_first_not_of(letters)!=string::npos || hash.substr(40)!=string(24,'0') ||
           hash.substr(0,40)==string(40,'0') || size.empty() || size.size()>10 ||
           size.find_first_not_of("0123456789")!=string::npos || rows.count(id))return false;
        const bool text=(kind=="ExportBundleData" && path.rfind(loc,0)==0 &&
                         path.size()>7 && path.substr(path.size()-7)==".uasset");
        if(text) {
            unsigned long long bytes=0;
            auto end=size.data()+size.size();
            if(std::from_chars(size.data(),end,bytes).ec!=std::errc{} || bytes<256 || bytes>16777216)return false;
            ++localized;
        }
        rows.emplace(id,id+" "+kind+" "+path+" "+(text?"translation":hash.substr(0,40)+" "+size)+"\n");
    }
    if(rows.size()!=cookedCount||localized!=17)return false;
    string canonical;
    canonical.reserve(report.size());
    for(const auto& row:rows)canonical+=row.second;
    return shaMatches(canonical,classic?classicSHA:profileSHA);
}
// No shell or user-supplied options. Capture stdout in memory, limit both time
// and size and treat errors as an incompatible build, including a partial list.
inline bool inspect(const Path& reader,const Path& toc,bool verify,string& output) {
    output.clear();
    if(toc.wstring().find(L'"')!=std::wstring::npos||reader.wstring().find(L'"')!=std::wstring::npos)return false;
    SECURITY_ATTRIBUTES sa{sizeof(sa),nullptr,TRUE};
    Handle in,out,dev,process,thread;
    if(!CreatePipe(&in.h,&out.h,&sa,0)||!SetHandleInformation(in.h,HANDLE_FLAG_INHERIT,0))return false;
    dev.h=CreateFileW(L"NUL",GENERIC_READ|GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE,&sa,OPEN_EXISTING,0,nullptr);
    if(dev.h==INVALID_HANDLE_VALUE)return false;
    STARTUPINFOEXW si{};si.StartupInfo.cb=sizeof(si);
    si.StartupInfo.dwFlags=STARTF_USESTDHANDLES|STARTF_USESHOWWINDOW;
    si.StartupInfo.wShowWindow=SW_HIDE;
    si.StartupInfo.hStdOutput=out.h;si.StartupInfo.hStdError=dev.h;si.StartupInfo.hStdInput=dev.h;
    SIZE_T bytes=0;
    InitializeProcThreadAttributeList(nullptr,1,0,&bytes);
    if(!bytes)return false;
    vector<Byte> memory(bytes);
    si.lpAttributeList=reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(memory.data());
    if(!InitializeProcThreadAttributeList(si.lpAttributeList,1,0,&bytes))return false;
    HANDLE handles[]={out.h,dev.h};
    auto command=L"\""+reader.wstring()+(verify?L"\" verify \"":L"\" list --hash --size --path \"")+toc.wstring()+L"\"";
    PROCESS_INFORMATION pi{};
    bool ok=UpdateProcThreadAttribute(si.lpAttributeList,0,PROC_THREAD_ATTRIBUTE_HANDLE_LIST,handles,sizeof(handles),nullptr,nullptr) &&
      CreateProcessW(reader.c_str(),command.data(),nullptr,nullptr,TRUE,EXTENDED_STARTUPINFO_PRESENT|CREATE_NO_WINDOW,
                     nullptr,reader.parent_path().c_str(),&si.StartupInfo,&pi);
    DeleteProcThreadAttributeList(si.lpAttributeList);
    if(!ok)return false;
    process.h=pi.hProcess;thread.h=pi.hThread;out.reset();
    const ULONGLONG until=GetTickCount64()+(verify?180000:45000);
    bool done=false;
    for(;;){
        DWORD avail=0,got=0;
        if(GetTickCount64()>=until){ok=false;break;}
        if(PeekNamedPipe(in.h,nullptr,0,nullptr,&avail,nullptr)){
            if(avail){
                char buf[16384];
                if(!ReadFile(in.h,buf,std::min<DWORD>(avail,sizeof(buf)),&got,nullptr) || !got ||
                   output.size()+got>4u*1024*1024){ok=false;break;}
                output.append(buf,got);continue;
            }
        } else if(GetLastError()!=ERROR_BROKEN_PIPE){ok=false;break;}
        if(done)break;
        auto result=WaitForSingleObject(process.h,4);
        if(result==WAIT_FAILED){ok=false;break;}
        done=(result==WAIT_OBJECT_0);
    }
    if(!ok){
        if(WaitForSingleObject(process.h,0)==WAIT_TIMEOUT){
            TerminateProcess(process.h,1);WaitForSingleObject(process.h,3000);
        }
        return false;
    }
    DWORD code=1;
    return GetExitCodeProcess(process.h,&code)&&code==0;
}
inline bool localizedVariant(const Game&g,const Path&app) {
    try {
        const auto packs=contentDir(g)/L"Paks";
        const auto bin=app/L"Workshop"/L"tools";
        const auto reader=bin/L"retoc.exe",dll=bin/L"oo2core_9_win64.dll";
        const auto toc=packs/L"PUKEY_GODDESS_SHOT_TRICK-Windows.utoc";
        const auto data=packs/L"PUKEY_GODDESS_SHOT_TRICK-Windows.ucas";
        if(!under(app,reader)||!under(app,dll)||!file(reader)||!file(dll))return false;
        std::array<Handle,7> locks;
        size_t j=0;
        for(const auto& p:{reader,dll,toc,data}){
            if((p==toc||p==data)&&(!under(g.root,p)||!file(p)))return false;
            auto& handle=locks[j++];
            handle.h=CreateFileW(p.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,0,nullptr);
            if(handle.h==INVALID_HANDLE_VALUE)return false;
        }
        if(fs::file_size(toc)>16*1024*1024||fs::file_size(data)>2048ull*1024*1024 ||
           digest(reader)!=readerSHA || digest(dll)!=oodleSHA)return false;
        for(const auto& f:stockFiles(g)){
            const auto p=packs/f.name;
            if(p==toc || p==data)continue;
            if(!under(g.root,p)||!file(p))return false;
            if(j>=locks.size())return false;
            auto& handle=locks[j++];
            handle.h=CreateFileW(p.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,0,nullptr);
            if(handle.h==INVALID_HANDLE_VALUE || digest(p)!=f.hash)return false;
        }
        string out;
        if(!inspect(reader,toc,false,out) || !sameCatalogue(out,g.classic))return false;
        // The index alone does not authenticate any bytes of the .ucas file.
        return inspect(reader,toc,true,out) && (out=="verified\n" || out=="verified\r\n");
    }catch(...){return false;}
}
#else
inline bool localizedVariant(const Game&,const Path&){return false;}
#endif
} // namespace senko_profile

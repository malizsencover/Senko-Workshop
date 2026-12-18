#pragma once
// Build labels can change without altering either the cooked game or its runtime.
inline constexpr char testedBuild[]="27430232";
inline constexpr char previousBuild[]="27263398";
inline constexpr char classicExe[]="aae6cb98ba6a8cc109ca9708174995a997b34c9e2d7ad2c29d2068f2975ae1b7";
inline constexpr char testedExe[]="9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082";
inline bool pending(const Game &g) {
    return g.flags!="4" || (!g.target.empty() && g.target!="0" && g.target!=g.build);
}
inline bool sameRelease(const Game &a, const Game &b) {
    return a.found() && b.found() && equalPath(a.root,b.root) && equalPath(a.steam,b.steam)
        && a.build==b.build && a.target==b.target && a.flags==b.flags && !pending(b);
}
inline bool stableManifest(const Game &g) {
    return sameRelease(g,atLibrary(g.root.parent_path().parent_path().parent_path(),g.steam));
}
inline Notice classify(const Game &g, bool matches) {
    if(pending(g))return Updating;
    if(!matches)return StockOnly;
    return g.build==(g.classic?previousBuild:testedBuild)?Verified:NewLabel;
}
inline Path shipping(const Game& g){
    return g.root/L"PUKEY_GODDESS_SHOT_TRICK"/L"Binaries"/L"Win64"/L"PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe";
}
#include "profile.hpp"
inline Notice checkContent(Game &g,const string&sum,const Path&app){
    g.textVariant=false;
    if(pending(g))return Updating;
    g.classic=sum==classicExe;
    if(!g.classic && sum!=testedExe)return StockOnly;
    if(baseOK(g))return classify(g,true);
    if(!senko_profile::localizedVariant(g,app))return StockOnly;
    // Leave localized packages alone on a verified translation-only variant.
    g.textVariant=true;
    return NewLabel;
}
inline Notice checkRelease(Game &g){
    g.textVariant=false;
    g.classic=false;
    if(!g.found())return Verified;
    if(pending(g))return Updating;
    auto path=shipping(g);
    if(!under(g.root,path)||!file(path)||!dir(contentDir(g)/L"Paks"))return Conflict;
    auto sum=digest(path);
    if(sum.empty())return Conflict;
    return checkContent(g,sum,launcherDir());
}
inline Path parkedDir(const Game &g,Patch p){
    return contentDir(g)/(std::wstring(L".senko-suspended-")+patchDirectories[p]);
}
inline bool hasParked(const Game&g){
    for(auto p:{ScenesPatch,VoicePatch,MouthPatch,FamPatch,NamesPatch})
        if(existsAt(parkedDir(g,p)))return true;
    return false;
}
inline bool recognized(const Installation &s){
    return std::find(s.groups.begin(),s.groups.end(),Foreign)==s.groups.end();
}
// A custom layer is built against the current packages, independent of the bundled
// Senko payload. Recheck both sides before handing it to Steam after an update.
inline bool workshopMatches(const Game& g, bool *hasName=nullptr) {
    if(hasName)*hasName=false;
    const auto packs=contentDir(g)/L"Paks", layer=packs/L"SenkoCustom";
    if(!under(g.root,layer)||!dir(layer))return false;
    const auto manifest=layer/L"workshop.json", proof=layer/L"workshop.check";
    if(!file(manifest))return false;
    const bool legacy=!existsAt(proof);
    if(legacy)return false; // Rebuild unbound 1.5.0 layers in Workshop first.
    if(std::distance(fs::directory_iterator(layer),fs::directory_iterator())!=5)return false;
    // Workshop writes an indented top-level character_name only for named
    // layers. Bind the receipt version to that hashed manifest. Old launchers
    // reject version 2 instead of mounting two competing name overrides.
    const string metadata=readSmall(manifest);
    if(metadata.empty())return false;
    const bool named=metadata.find("\n \"character_name\": \"")!=string::npos;
    string expected=named?"SenkoWorkshop/2\n":"SenkoWorkshop/1\n";
    for(const auto &f:baseFiles){
        const auto sum=digest(packs/f.name);
        if(sum.empty())return false;
        expected+=sum+"\n";
    }
    size_t baseCount=0;
    for(const auto& entry:fs::directory_iterator(packs)){
        const auto ext=lower(entry.path().extension().u8string());
        if(ext!=".pak" && ext!=".ucas" && ext!=".utoc")continue;
        bool stock=false;
        for(const auto &f:baseFiles)
            if (equalPath(entry.path().filename(),Path(f.name)) && fs::equivalent(entry.path(),packs/f.name)) stock=true;
        if(!stock || ++baseCount>std::size(baseFiles))return false;
    }
    if(baseCount!=std::size(baseFiles))return false;
    for(auto name:{"SenkoCustom_3_P.pak","SenkoCustom_3_P.utoc","SenkoCustom_3_P.ucas","workshop.json"}){
        const auto sum=digest(layer/name);
        if(sum.empty())return false;
        expected+=sum+"\n";
    }
    if(readSmall(proof)!=expected)return false;
    if(hasName)*hasName=named;
    return true;
}
// Park only fully identified payloads outside Paks. Never follow junctions, merge
// directories or touch third party mounts. Roll back in reverse order on errors.
template<typename Ready> bool moveManaged(const Game& g,bool park,Ready ready){
    using Step=std::pair<Path,Path>;
    std::vector<Step> moves;
    const auto packs=contentDir(g)/L"Paks";
    if(!under(g.root,packs)||!dir(packs)||existsAt(packs/L"SenkoFamMod"))return false;
    for(auto p:{ScenesPatch,VoicePatch,MouthPatch,FamPatch,NamesPatch}){
        auto a=groupDir(g,p),b=parkedDir(g,p);
        if(!park)std::swap(a,b);
        auto state=groupStatus(g,p,a);
        if(state==Foreign||groupStatus(g,p,b)==Foreign)return false;
        if(state==Missing)continue;
        if(existsAt(b))return false;
        moves.push_back({a,b});
    }
    size_t moved=0;
    try{
        for(auto &s:moves){
            if(!ready()||!under(g.root,s.first)||!under(g.root,s.second)||existsAt(s.second))
                throw std::runtime_error("game changed");
            fs::rename(s.first,s.second);
            moved++;
        }
        for(auto p:{ScenesPatch,VoicePatch,MouthPatch,FamPatch,NamesPatch}){
            auto a=groupDir(g,p),b=parkedDir(g,p);
            if(!park)std::swap(a,b);
            if(existsAt(a)||groupStatus(g,p,b)==Foreign)throw std::runtime_error("verify parked files");
        }
        if(ready())return true;
    }catch(...){}
    while(moved){
        auto &s=moves[--moved];
        std::error_code ec;
        if(!existsAt(s.first)&&under(g.root,s.first)&&under(g.root,s.second))fs::rename(s.second,s.first,ec);
    }
    return false;
}

// Previous serialization layout. Never mount a script from the other family.
inline constexpr PatchFile classicFiles[] = {
    {"global.ucas", "40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412", ScenesPatch, 0, 0},
    {"global.utoc", "df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada", ScenesPatch, 0, 0},
    {"PUKEY_GODDESS_SHOT_TRICK-Windows.pak", "ca7d011bf31c0a6f2dbc0bf3ceec4f860f0b932edf7d51c80855aa8f20b9090d", ScenesPatch, 0, 0},
    {"PUKEY_GODDESS_SHOT_TRICK-Windows.ucas", "fdfec74b607ebe003a5fb0a2b02e4a540f3f6fb59353af36120ddcb2974dd293", ScenesPatch, 0, 0},
    {"PUKEY_GODDESS_SHOT_TRICK-Windows.utoc", "00c693216ea657fa7c85bc3e63359ff469732ec37c39747533037f641e71d212", ScenesPatch, 0, 0},
};
inline constexpr PatchFile classicNames[] = {
    {"SenkoNames_P.ucas", "677148dffe72910b3128955abd50d69420ba96d2ba8bce66cda64bde4778e414", NamesPatch, 222, 0},
    {"SenkoNames_P.utoc", "49c5e74fb17b6af4b4af209363375b6bc78379c76d1a11ea7884afd2da2efe1b", NamesPatch, 223, 0},
};
static_assert(std::size(classicFiles)==std::size(baseFiles));
inline constexpr auto& stockFiles(const Game& g){return g.classic?classicFiles:baseFiles;}
inline const PatchFile& payloadFor(const Game& g,const PatchFile& f){
    if(g.classic&&f.patch==NamesPatch)
        for(const auto& p:classicNames)if(!std::strcmp(p.name,f.name))return p;
    return f;
}

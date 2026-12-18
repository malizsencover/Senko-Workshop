enum Patch { ScenesPatch, VoicePatch, MouthPatch, FamPatch, NamesPatch, PatchCount };
struct PatchFile { const char *name; const char *hash; Patch patch; int resource; unsigned unpacked; };
inline constexpr PatchFile overlayFiles[] = {
    {"SenkoNames_P.utoc", "c4bed82bffaabeac83730653592eedc7eaf0e6026c907703de3ec9c337b5f246", NamesPatch, 221, 0},
    {"SenkoNames_P.ucas", "35a9a7e2da895e9d86b6e76f63bce43d025d49bae3533c407dee55ec84cf341b", NamesPatch, 220, 0},
    {"SenkoNames_P.pak", "75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd", NamesPatch, 219, 0},
    {"SenkoFam_2_P.pak", "75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd", FamPatch, 210, 0},
    {"SenkoFam_2_P.ucas", "42bab090012d2d1318ba7bc16a8ea70955048c4d9eb781d8424ce8513959073f", FamPatch, 211, 0},
    {"SenkoFam_2_P.utoc", "2d8ce85ca9d26fb8f7e69b66ec2e3090628f262762b221a1bff13293ab76c56f", FamPatch, 212, 0},
    {"SenkoScenes_P.pak", "0f1fad051a442e553a19895f0bbaa29f20584e01d5e283d42bb4495ae8942042", ScenesPatch, 213, 0},
    {"SenkoScenes_P.ucas", "5dd30e9c35e11f46a9bf3e3f6a5363f0954dab3c0dcf92f2cdd41b61166ac04a", ScenesPatch, 214, 0},
    {"SenkoScenes_P.utoc", "9d3d48570df03e5ae1ff0507f638fd4005a09c0286f1ea8ccf7f69aa89ff004f", ScenesPatch, 215, 0},
    {"SenkoVoice_P.pak", "75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd", VoicePatch, 216, 0},
    {"SenkoVoice_P.ucas", "2b368474534e6b465f1a7fcfccbcbf9164d2d3b0d38a9d69a46a886477905d0a", VoicePatch, 217, 0},
    {"SenkoVoice_P.utoc", "eb4623cf111c6263532bc74e2f833328dadd5c2fb6fa7b0e3297a3e8adb31179", VoicePatch, 218, 0},
    {"SenkoMouth_P.pak", "75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd", MouthPatch, 0, 0},
    {"SenkoMouth_P.ucas", "f433eceb7f6b580ece89b50d3eb55c42f9da5a1112f8c6b0b1d07ea6b1abacce", MouthPatch, 0, 0},
    {"SenkoMouth_P.utoc", "f9e01663daa26f68a516000ad610378dc6238b223e761cb6a84c348608058af1", MouthPatch, 0, 0},
};
inline constexpr PatchFile baseFiles[] = {
    {"global.ucas", "40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412", ScenesPatch, 0, 0},
    {"global.utoc", "df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada", ScenesPatch, 0, 0},
    {"PUKEY_GODDESS_SHOT_TRICK-Windows.pak", "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb", ScenesPatch, 0, 0},
    {"PUKEY_GODDESS_SHOT_TRICK-Windows.ucas", "03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b", ScenesPatch, 0, 0},
    {"PUKEY_GODDESS_SHOT_TRICK-Windows.utoc", "6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0", ScenesPatch, 0, 0},
};

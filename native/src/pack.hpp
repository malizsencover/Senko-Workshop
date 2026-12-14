#pragma once
#include "steam.hpp"
#include <memory>
#ifdef _WIN32
#include <bcrypt.h>
#else
#include <openssl/evp.h>
#endif
struct Block {
    const Byte *p;
    size_t n;
};
inline string digest(const Path &p) {
    if (!file(p)) return {};
    std::error_code ec;
    auto n = fs::file_size(p, ec);
    if (ec || !n || n > 4096ull * 1024 * 1024) return {};
    std::ifstream f(p, std::ios::binary);
    if (!f) return {};
    vector<Byte> buffer(128 * 1024);
    std::array<Byte, 32> out{};
#ifdef _WIN32
    struct SHA {
        BCRYPT_ALG_HANDLE provider = nullptr;
        BCRYPT_HASH_HANDLE h = nullptr;
        ~SHA() {
            if (h) BCryptDestroyHash(h);
            if (provider) BCryptCloseAlgorithmProvider(provider, 0);
        }
    } sha;
    if (BCryptOpenAlgorithmProvider(&sha.provider, BCRYPT_SHA256_ALGORITHM, nullptr, 0) < 0 ||
        BCryptCreateHash(sha.provider, &sha.h, nullptr, 0, nullptr, 0, 0) < 0)
        return {};
#else
    std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)> h(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    if (!h || !EVP_DigestInit_ex(h.get(), EVP_sha256(), nullptr)) return {};
#endif
    while (n) {
        auto len = (uint32_t)std::min<uint64_t>(n, buffer.size());
        if (!f.read(reinterpret_cast<char *>(buffer.data()), len)) return {};
#ifdef _WIN32
        if (BCryptHashData(sha.h, buffer.data(), len, 0) < 0) return {};
#else
        if (!EVP_DigestUpdate(h.get(), buffer.data(), len)) return {};
#endif
        n -= len;
    }
    if (f.peek() != EOF) return {};
#ifdef _WIN32
    if (BCryptFinishHash(sha.h, out.data(), 32, 0) < 0) return {};
#else
    if (!EVP_DigestFinal_ex(h.get(), out.data(), nullptr)) return {};
#endif
    string result;
    for (Byte b : out) {
        auto d = "0123456789abcdef";
        result += d[b >> 4];
        result += d[b & 15];
    }
    return result;
}
enum PackState { Off, On, Incompatible, Recover };
inline bool under(const Path &root, const Path &p) {
    if (!local(root) || !dir(root)) return false;
    auto rel = p.lexically_relative(root);
    if (rel.empty() || rel.is_absolute()) return false;
    Path d = root;
    for (auto &part : rel) {
        if (part == ".." || part == ".") return false;
        d /= part;
        if (linkAt(d)) return false;
    }
    return d == p;
}

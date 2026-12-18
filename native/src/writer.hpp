#pragma once
// Workshop and the launcher share a nonblocking write lock. It is released by
// Windows if either owner goes away, including after a power loss.
class PackageWriter {
    HANDLE token = nullptr;
    bool owned = false;
public:
    PackageWriter() {
        token = CreateMutexW(nullptr, FALSE, L"Local\\Senko.PackageWrite.4150720.v1");
        if (token) {
            const auto result = WaitForSingleObject(token, 0);
            owned = result == WAIT_OBJECT_0 || result == WAIT_ABANDONED;
        }
    }
    ~PackageWriter() {
        if (owned) ReleaseMutex(token);
        if (token) CloseHandle(token);
    }
    PackageWriter(const PackageWriter&) = delete;
    PackageWriter& operator=(const PackageWriter&) = delete;
    explicit operator bool() const { return owned; }
};

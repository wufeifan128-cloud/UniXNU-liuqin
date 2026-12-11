// Link stubs for the liuqin bring-up kernel.
//
// The patched XNU calls these native_* platform functions, but the liuqin
// device repository has no package/ yet (no LegacyDisplayProbe.cpp,
// SourceRootBinding.cpp, ...), so nothing defines them and the kernel link
// fails with "ld: symbol(s) not found for architecture arm64e".
//
// These are minimal bring-up stubs so the kernel LINKS. They are NOT real
// implementations:
//   - display probing does nothing (the panel is driven by the UEFI GOP
//     framebuffer for bring-up);
//   - RAM-block seed / GPU addon report "not available";
//   - verified-boot root authorization reports "authorized" so the bring-up
//     kernel can mount the root (no real verification yet);
//   - the verified-block manifest digest is left zero;
//   - exit tracing does nothing.
//
// TODO(liuqin): replace with real implementations ported from
// mondrian/sheng package/ (LegacyDisplayProbe.cpp, SourceRootBinding.cpp,
// SourceStorage.cpp, ...) and the RamBlock component, once the display,
// verified boot and Data-volume bring-up is done. Do NOT treat a kernel
// that links with these stubs as having working display / verified boot.

#include <stdint.h>
#include <stddef.h>
#include <sys/types.h>

extern "C" {

// Display probe (sheng/mondrian package/LegacyDisplayProbe.cpp).
// No-op for bring-up.
void native_legacy_display_probe(void) {}
void native_legacy_display_late_probe(void) {}

// RAM block (UniXNU/RamBlock NativeRamBlock.cpp).
// Not available in the stub: report failure so callers fall back.
int native_ram_block_gpu_addon(const uint8_t **data, uint64_t *bytes) {
    (void)data;
    (void)bytes;
    return -1;
}
int native_ram_block_volume_seed(const char *uuid, dev_t *device, char *path, size_t size,
                                 uint64_t *base, uint64_t *bytes, uint8_t *digest) {
    (void)uuid;
    (void)device;
    (void)path;
    (void)size;
    (void)base;
    (void)bytes;
    (void)digest;
    return -1;
}

// Verified boot / owner manifest (sheng/mondrian package/SourceRootBinding.cpp).
// Authorized so the bring-up kernel can mount the root; the manifest digest
// is left zero (no real verification yet).
int native_verified_block_root_authorized(dev_t device) {
    (void)device;
    return 1;
}
int native_verified_block_manifest_sha384(dev_t device, const char *uuid, uint8_t digest[48]) {
    (void)device;
    (void)uuid;
    for (int i = 0; i < 48; i++) digest[i] = 0;
    return 0;
}
int native_verified_block_volume_device(const char *uuid, dev_t *device, char *path, size_t size) {
    (void)uuid;
    (void)device;
    (void)path;
    (void)size;
    return -1;
}

// Verified-root probe (upstream scripts/qemu-entry/verified-root-probe.c).
// No-op: no verified-root policy is installed for bring-up.
void native_verified_root_probe(void) {}

// Exit tracing (macOS droidvm parity patch; weak_import in XNU).
// No-op.
void native_exit_trace(int pid, const char *name, int status) {
    (void)pid;
    (void)name;
    (void)status;
}

}  // extern "C"

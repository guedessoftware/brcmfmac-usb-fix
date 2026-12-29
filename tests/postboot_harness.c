/* SPDX-License-Identifier: ISC */
/* Userspace lifecycle harness; the actual patched helpers are included below. */
#include <assert.h>
#include <errno.h>
#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

struct module { int coming; } test_module;
#define THIS_MODULE (&test_module)
struct usb_device { struct { uint16_t idVendor, idProduct, bcdDevice; } descriptor; };
struct device { int references; } test_device;
struct completion { int unused; };
struct brcmf_usbdev_info {
    struct device *dev;
    void *settings;
    struct completion dev_init_done;
};
struct task_struct { int unused; } test_task;
static int module_refs, module_allowed = 1, spawn_error, alloc_error, attach_error;
static int allocations, attachments, completions, releases, errors, exit_code;
static int (*pending_function)(void *);
static void *pending_argument;
static struct brcmf_usbdev_info *info;
static size_t page_size;
static jmp_buf exit_point;
#define le16_to_cpu(value) (value)
#define IS_ERR(pointer) ((uintptr_t)(pointer) >= (uintptr_t)-4095)
#define PTR_ERR(pointer) ((long)(pointer))
static int module_is_coming(struct module *mod) { return mod->coming; }
static int try_module_get(struct module *mod) {
    (void)mod;
    if (!module_allowed) return 0;
    module_refs++;
    return 1;
}
static void module_put(struct module *mod) { (void)mod; assert(module_refs > 0); module_refs--; }
static void get_device(struct device *dev) { dev->references++; }
static void put_device(struct device *dev) { assert(dev->references > 0); dev->references--; }
static struct task_struct *kthread_run(int (*fn)(void *), void *arg, const char *name) {
    assert(!strcmp(name, "brcmf_usb_init"));
    if (spawn_error) return (void *)(intptr_t)-ENOMEM;
    pending_function = fn;
    pending_argument = arg;
    return &test_task;
}
static int brcmf_alloc(struct device *dev, void *settings) {
    assert(dev == &test_device && settings == NULL);
    allocations++;
    return alloc_error;
}
static int brcmf_attach(struct device *dev) { assert(dev == &test_device); attachments++; return attach_error; }
static void dev_err(struct device *dev, const char *format, int ret) {
    assert(dev == &test_device && format && ret < 0);
    errors++;
}
static void complete(struct completion *done) {
    assert(done == &info->dev_init_done);
    completions++;
    /* Simulate disconnect freeing devinfo immediately after completion. */
    assert(!mprotect(info, page_size, PROT_NONE));
}
static void device_release_driver(struct device *dev) {
    assert(dev == &test_device && dev->references == 1 && completions == 1);
    releases++;
}
static void __attribute__((noreturn)) test_thread_exit(int code) {
    module_put(THIS_MODULE);
    exit_code = code;
    longjmp(exit_point, 1);
}
#define module_put_and_kthread_exit(code) test_thread_exit(code)

#include "postboot_helpers.h"

int main(int argc, char **argv) {
    assert(argc == 2);
    test_module.coming = 1;
    if (!strcmp(argv[1], "identity")) {
        struct usb_device usb = {{0x0a5c, 0x0bdc, 1}};
        assert(brcmf_usb_postboot_defer_needed(&usb));
        test_module.coming = 0;
        assert(!brcmf_usb_postboot_defer_needed(&usb));
        test_module.coming = 1;
        usb.descriptor.idVendor = 0x04b4;
        assert(!brcmf_usb_postboot_defer_needed(&usb));
        usb.descriptor.idVendor = 0x0a5c;
        usb.descriptor.idProduct = 0xbd27;
        assert(!brcmf_usb_postboot_defer_needed(&usb));
        usb.descriptor.idProduct = 0x0bdc;
        usb.descriptor.bcdDevice = 2;
        assert(!brcmf_usb_postboot_defer_needed(&usb));
        return 0;
    }
    page_size = (size_t)sysconf(_SC_PAGESIZE);
    info = mmap(NULL, page_size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    assert(info != MAP_FAILED && sizeof(*info) < page_size);
    info->dev = &test_device;
    if (!strcmp(argv[1], "module-going")) {
        module_allowed = 0;
        assert(brcmf_usb_defer_postboot(info) == -ENODEV);
        assert(module_refs == 0 && test_device.references == 0 && !pending_function);
    } else if (!strcmp(argv[1], "spawn-fail")) {
        spawn_error = 1;
        assert(brcmf_usb_defer_postboot(info) == -ENOMEM);
        assert(module_refs == 0 && test_device.references == 0 && completions == 0);
    } else {
        if (!strcmp(argv[1], "alloc-fail")) alloc_error = -ENOMEM;
        if (!strcmp(argv[1], "attach-fail")) attach_error = -EIO;
        assert(brcmf_usb_defer_postboot(info) == 0);
        assert(module_refs == 1 && test_device.references == 1 && completions == 0);
        if (!setjmp(exit_point)) {
            pending_function(pending_argument);
            assert(!"thread must exit through module_put_and_kthread_exit");
        }
        assert(module_refs == 0 && test_device.references == 0 && completions == 1);
        assert(allocations == 1 && attachments == (alloc_error == 0));
        assert(exit_code == (alloc_error ? alloc_error : attach_error));
        assert(releases == (exit_code != 0) && errors == (exit_code != 0));
        assert(!mprotect(info, page_size, PROT_READ | PROT_WRITE));
    }
    assert(!munmap(info, page_size));
    return 0;
}

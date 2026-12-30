/* SPDX-License-Identifier: ISC */
/* Compile the actual helper block and probe callback, with injected failures. */
#include <errno.h>
#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(condition) do { if (!(condition)) { \
    fprintf(stderr, "check failed at line %d: %s\n", __LINE__, #condition); \
    exit(1); } } while (0)
#define IS_MODULE(config) TEST_MODULE
#define CONFIG_BRCMFMAC 1
#define CONFIG_PM 1
#define GFP_ATOMIC 0
#define BRCMF_USB_NRXQ 50
#define BRCMF_USB_NTXQ 50
#define BRCMF_PROTO_BCDC 0
#define BRCMF_BUSTYPE_USB 0
#define USB 0
#define le16_to_cpu(value) (value)
#define IS_ERR(pointer) ((uintptr_t)(pointer) >= (uintptr_t)-4095)
#define PTR_ERR(pointer) ((long)(pointer))
#define PTR_ERR_OR_ZERO(pointer) (IS_ERR(pointer) ? PTR_ERR(pointer) : 0)
#define brcmf_dbg(...) ((void)0)
#define brcmf_err(...) ((void)0)
#define mutex_init(lock) ((void)(lock))

enum brcmf_fwvendor { BRCMF_FWVENDOR_WCC };
struct module { bool coming; } test_module;
#define THIS_MODULE (&test_module)
struct usb_device { struct { uint16_t idVendor, idProduct, bcdDevice; } descriptor; } usb;
struct device { void *driver_data; int references; } device;
struct completion { int unused; };
struct brcmf_bus;
struct brcmf_usbdev { struct brcmf_bus *bus; unsigned int devid, chiprev; };
struct brcmf_usbdev_info {
    struct device *dev;
    struct usb_device *usbdev;
    void *settings;
    struct completion dev_init_done;
    struct brcmf_usbdev bus_pub;
} info;
struct brcmf_bus {
    struct device *dev;
    int bus_reset_lock;
    struct { struct brcmf_usbdev *usb; } bus_priv;
    const void *ops;
    int proto_type;
    enum brcmf_fwvendor fwvid;
    bool always_use_fws_queue, wowl_supported;
    unsigned int chip, chiprev;
};
struct brcmf_fw_request { int unused; };
static const int brcmf_usb_bus_ops;
static struct brcmf_bus *allocated_bus;
static int usb_resources, bus_resources, driver_resources;
static int allocations, attachments, free_calls, detach_calls, completions;
static int module_refs, firmware_requests, alloc_error, attach_error, firmware_error;
static bool download_needed;
static char cleanup_order[8];
static unsigned int cleanup_count;
int module_allowed = 1, spawn_error;

static void record(char event) { CHECK(cleanup_count < 7); cleanup_order[cleanup_count++] = event; }
static struct brcmf_usbdev *brcmf_usb_attach(struct brcmf_usbdev_info *arg, int rx, int tx) {
    CHECK(arg == &info && rx == BRCMF_USB_NRXQ && tx == BRCMF_USB_NTXQ);
    usb_resources++;
    return &arg->bus_pub;
}
static void *test_kzalloc(size_t size) {
    CHECK(size == sizeof(*allocated_bus) && !allocated_bus);
    allocated_bus = calloc(1, size);
    CHECK(allocated_bus);
    bus_resources++;
    return allocated_bus;
}
#define kzalloc_obj(object, flags) test_kzalloc(sizeof(object))
static void dev_set_drvdata(struct device *dev, void *data) { dev->driver_data = data; }
static void *brcmf_get_module_param(struct device *dev, int type, unsigned int chip, unsigned int rev) {
    CHECK(dev == &device && type == BRCMF_BUSTYPE_USB && chip == 43569 && rev == 2);
    return &test_module;
}
static bool brcmf_usb_dlneeded(struct brcmf_usbdev_info *arg) { CHECK(arg == &info); return download_needed; }
static int brcmf_alloc(struct device *dev, void *settings) {
    CHECK(dev == &device && settings == &test_module);
    allocations++;
    if (!alloc_error) driver_resources++;
    return alloc_error;
}
static int brcmf_attach(struct device *dev) { CHECK(dev == &device); attachments++; return attach_error; }
static void complete(struct completion *done) { CHECK(done == &info.dev_init_done); completions++; }
static void brcmf_free(struct device *dev) {
    CHECK(dev == &device && dev->driver_data == allocated_bus && bus_resources == 1);
    free_calls++;
    driver_resources = 0;
    record('F');
}
static void kfree(void *pointer) {
    if (!pointer) return;
    if (pointer == allocated_bus) { CHECK(bus_resources == 1); bus_resources--; allocated_bus = NULL; record('B'); }
    free(pointer);
}
static void brcmf_usb_detach(struct brcmf_usbdev_info *arg) {
    CHECK(arg == &info && usb_resources == 1);
    usb_resources--;
    detach_calls++;
    record('U');
}
static struct brcmf_fw_request *brcmf_usb_prepare_fw_request(struct brcmf_usbdev_info *arg) {
    CHECK(arg == &info);
    return calloc(1, sizeof(struct brcmf_fw_request));
}
static void brcmf_usb_probe_phase2(struct device *dev, int ret, struct brcmf_fw_request *request) {
    (void)dev; (void)ret; (void)request;
}
static int brcmf_fw_get_firmwares(struct device *dev, struct brcmf_fw_request *request,
        void (*callback)(struct device *, int, struct brcmf_fw_request *)) {
    CHECK(dev == &device && request && callback == brcmf_usb_probe_phase2);
    firmware_requests++;
    if (!firmware_error) free(request); /* Mock async request takes ownership. */
    return firmware_error;
}

#if TEST_MODULE
struct task_struct { int unused; } task;
static int (*pending_function)(void *);
static void *pending_argument;
static jmp_buf exit_point;
static int module_is_coming(struct module *mod) { return mod->coming; }
static int try_module_get(struct module *mod) { (void)mod; if (!module_allowed) return 0; module_refs++; return 1; }
static void module_put(struct module *mod) { (void)mod; CHECK(module_refs == 1); module_refs--; }
static void get_device(struct device *dev) { dev->references++; }
static void put_device(struct device *dev) { CHECK(dev->references == 1); dev->references--; }
static struct task_struct *kthread_run(int (*function)(void *), void *arg, const char *name) {
    CHECK(!strcmp(name, "brcmf_usb_init"));
    if (spawn_error) return (void *)(intptr_t)-ENOMEM;
    pending_function = function;
    pending_argument = arg;
    return &task;
}
static void dev_err(struct device *dev, const char *format, int ret) { CHECK(dev == &device && format && ret < 0); }
static void device_release_driver(struct device *dev) { CHECK(dev == &device && completions == 1); }
static void __attribute__((noreturn)) test_thread_exit(int ret) {
    CHECK(ret == 0);
    module_put(THIS_MODULE);
    longjmp(exit_point, 1);
}
#define module_put_and_kthread_exit(ret) test_thread_exit(ret)
#endif

#include "postboot_probe.h"

int main(int argc, char **argv) {
    int ret, expected = 0;
    CHECK(argc == 2);
    test_module.coming = true;
    usb.descriptor.idVendor = 0x0a5c;
    usb.descriptor.idProduct = 0x0bdc;
    usb.descriptor.bcdDevice = 1;
    info.dev = &device;
    info.usbdev = &usb;
    info.bus_pub.devid = 43569;
    info.bus_pub.chiprev = 2;
    if (!strcmp(argv[1], "spawn-fail")) { spawn_error = 1; expected = -ENOMEM; }
    if (!strcmp(argv[1], "pin-fail")) { module_allowed = 0; expected = -ENODEV; }
    if (!strcmp(argv[1], "live-sync")) test_module.coming = false;
    if (!strcmp(argv[1], "other-sync")) usb.descriptor.idProduct = 0xbd27;
    if (!strcmp(argv[1], "cold")) download_needed = true;
    if (!strcmp(argv[1], "cold-fail")) { download_needed = true; firmware_error = -EIO; expected = -EIO; }
    if (!strcmp(argv[1], "sync-alloc-fail")) { test_module.coming = false; alloc_error = -ENOMEM; expected = -ENOMEM; }
    if (!strcmp(argv[1], "sync-attach-fail")) { test_module.coming = false; attach_error = -EIO; expected = -EIO; }
    ret = brcmf_usb_probe_cb(&info, BRCMF_FWVENDOR_WCC);
    CHECK(ret == expected);
    if (expected) {
        CHECK(usb_resources == 0 && bus_resources == 0 && driver_resources == 0);
        CHECK(free_calls == 1 && detach_calls == 1 && !strcmp(cleanup_order, "FBU"));
        CHECK(module_refs == 0 && device.references == 0 && completions == 0);
        if (spawn_error || !module_allowed) CHECK(allocations == 0 && attachments == 0);
    } else {
        CHECK(usb_resources == 1 && bus_resources == 1 && free_calls == 0 && detach_calls == 0);
        if (download_needed) {
            CHECK(firmware_requests == 1 && allocations == 0 && attachments == 0 && completions == 0);
        } else {
#if TEST_MODULE
            if (test_module.coming && usb.descriptor.idProduct == 0x0bdc) {
                CHECK(pending_function && module_refs == 1 && device.references == 1);
                CHECK(allocations == 0 && attachments == 0 && completions == 0);
                if (!setjmp(exit_point)) pending_function(pending_argument);
            }
#endif
            CHECK(allocations == 1 && attachments == 1 && completions == 1);
        }
        CHECK(module_refs == 0 && device.references == 0);
        brcmf_free(&device);
        kfree(allocated_bus);
        brcmf_usb_detach(&info);
    }
    CHECK(usb_resources == 0 && bus_resources == 0 && driver_resources == 0);
    return 0;
}

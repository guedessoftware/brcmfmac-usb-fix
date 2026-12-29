// SPDX-License-Identifier: ISC
/* Read-only probe for the observed BCM43569 operational USB personality.
 * No endpoint fabrication, firmware modification, reset, or driver replacement.
 */
#include <linux/module.h>
#include <linux/slab.h>
#include <linux/usb.h>

#include "bcm43569_desc.h"

static int bcm43569_diag_probe(struct usb_interface *intf,
			      const struct usb_device_id *id)
{
	struct usb_device *udev = interface_to_usbdev(intf);
	unsigned char *buf;
	int ret;

	if (le16_to_cpu(udev->descriptor.bcdDevice) != 0x0001 ||
	    udev->speed != USB_SPEED_SUPER ||
	    intf->cur_altsetting->desc.bInterfaceNumber != 0)
		return -ENODEV;

	buf = kmalloc(BCM43569_FULL_CONFIG, GFP_KERNEL);
	if (!buf)
		return -ENOMEM;

	ret = usb_get_descriptor(udev, USB_DT_CONFIG, 0, buf,
				 BCM43569_SHORT_CONFIG);
	if (ret != BCM43569_SHORT_CONFIG ||
	    !bcm43569_matches_cached(buf, ret)) {
		dev_info(&intf->dev, "BCM43569 diag: short response %d, signature differs; no further read\n",
			 ret);
		goto out;
	}
	ret = usb_get_descriptor(udev, USB_DT_CONFIG, 0, buf,
				 BCM43569_FULL_CONFIG);
	dev_info(&intf->dev, "BCM43569 diag: GET_DESCRIPTOR requested 57, returned %d\n",
		 ret);
	if (ret > 0) {
		print_hex_dump(KERN_INFO, "BCM43569 config: ",
			       DUMP_PREFIX_OFFSET, 16, 1, buf, ret, false);
		dev_info(&intf->dev, "BCM43569 diag: complete candidate layout %s\n",
			 bcm43569_complete_response(buf, ret) ? "yes" : "no");
	}
out:
	kfree(buf);
	/* Intentionally leave the interface unbound. This is not a Wi-Fi driver. */
	return -ENODEV;
}

static void bcm43569_diag_disconnect(struct usb_interface *intf)
{
}

static const struct usb_device_id bcm43569_diag_ids[] = {
	{ USB_DEVICE(0x0a5c, 0x0bdc) },
	{ }
};
/* No MODULE_DEVICE_TABLE: opt-in loading only, no automatic modalias. */
static struct usb_driver bcm43569_diag_driver = {
	.name = "brcmfmac_usb_diag",
	.id_table = bcm43569_diag_ids,
	.probe = bcm43569_diag_probe,
	.disconnect = bcm43569_diag_disconnect,
};
module_usb_driver(bcm43569_diag_driver);

MODULE_LICENSE("Dual BSD/GPL");
MODULE_DESCRIPTION("Read-only BCM43569 short SuperSpeed configuration diagnostic");

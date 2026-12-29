/* SPDX-License-Identifier: ISC */
/* Descriptor validation shared by the diagnostic module and host tests. */
#ifndef BCM43569_DESC_H
#define BCM43569_DESC_H

#define BCM43569_SHORT_CONFIG 39
#define BCM43569_FULL_CONFIG 57

/* These 38 bytes are the real cached configuration, not a template
 * for inventing missing endpoints. Never use this to configure the HCD.
 */
static const unsigned char bcm43569_cached_config[] = {
	0x09, 0x02, 0x27, 0x00, 0x01, 0x01, 0x00, 0xa0, 0x70,
	0x09, 0x04, 0x00, 0x00, 0x03, 0xff, 0x02, 0xff, 0x02,
	0x07, 0x05, 0x81, 0x03, 0x40, 0x00, 0x04,
	0x06, 0x30, 0x00, 0x00, 0x40, 0x00,
	0x07, 0x05, 0x82, 0x02, 0x00, 0x04, 0x00,
};

static inline int bcm43569_matches_cached(const unsigned char *buf,
					 unsigned int len)
{
	unsigned int i;

	if (len < sizeof(bcm43569_cached_config))
		return 0;
	for (i = 0; i < sizeof(bcm43569_cached_config); i++)
		if (buf[i] != bcm43569_cached_config[i])
			return 0;
	return 1;
}

/* Require a complete, real response: three endpoint/companion pairs.
 * The missing TX endpoint address must come from the hardware response.
 * Returns 1 only for the captured 57-byte layout, otherwise 0.
 */
static inline int bcm43569_complete_response(const unsigned char *buf,
					    unsigned int len)
{
	unsigned int i, off, addr, packet, addresses = 0;
	unsigned int bulk_in = 0, bulk_out = 0, intr_in = 0;

	if (len != BCM43569_FULL_CONFIG || !bcm43569_matches_cached(buf, len))
		return 0;
	for (i = 0, off = 18; i < 3; i++, off += 13) {
		if (buf[off] != 7 || buf[off + 1] != 5 ||
		    buf[off + 7] != 6 || buf[off + 8] != 0x30)
			return 0;
		addr = buf[off + 2];
		if ((addr & 0x70) || !(addr & 0x0f))
			return 0;
		addr = (addr & 0x0f) + ((addr & 0x80) ? 16 : 0);
		if (addresses & (1U << addr))
			return 0;
		addresses |= 1U << addr;
		packet = buf[off + 4] | (buf[off + 5] << 8);
		if ((buf[off + 3] & 3) == 2) {
			if (packet != 1024 || (buf[off + 10] & 0xe0) ||
			    (buf[off + 10] & 0x1f) > 16 ||
			    buf[off + 11] || buf[off + 12])
				return 0;
			if (buf[off + 2] & 0x80)
				bulk_in++;
			else
				bulk_out++;
		} else if ((buf[off + 3] & 3) == 3 &&
			   (buf[off + 2] & 0x80) && packet && packet <= 1024) {
			intr_in++;
		} else {
			return 0;
		}
		if (buf[off + 9] > 15)
			return 0;
	}
	return bulk_in == 1 && bulk_out == 1 && intr_in == 1;
}
#endif

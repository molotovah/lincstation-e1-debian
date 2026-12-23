// SPDX-License-Identifier: GPL-2.0
/*
 * LincStation E1: let the RTL8822CS Wi-Fi card use its fast SDIO mode.
 *
 * The card's I/O lines are wired to a fixed 1.8 V supply. The SDIO specification says that a card
 * already at 1.8 V answers CMD5 with S18A = 0. This card answers S18A = 1, so the kernel asks for a
 * voltage switch (CMD11), which fails, and the bus falls back to 50 MHz. This clears S18A in the
 * answer of the SDIO-only host fe2c0000.mmc. The kernel then skips CMD11 and goes on to SDR104.
 */
#include <linux/kprobes.h>
#include <linux/mmc/host.h>
#include <linux/module.h>

#define S18A BIT(24)

struct call { struct mmc_host *host; u32 *rocr; };

static int on_entry(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	struct call *c = (struct call *)ri->data;

	c->host = (struct mmc_host *)regs_get_kernel_argument(regs, 0);
	c->rocr = (u32 *)regs_get_kernel_argument(regs, 2);
	return 0;
}

static int on_return(struct kretprobe_instance *ri, struct pt_regs *regs)
{
	struct call *c = (struct call *)ri->data;

	if (regs_return_value(regs) || !c->rocr || !c->host || !c->host->parent)
		return 0;
	if (strcmp(dev_name(c->host->parent), "fe2c0000.mmc") || !(*c->rocr & S18A))
		return 0;
	*c->rocr &= ~S18A;
	return 0;
}

static struct kretprobe probe = {
	.kp.symbol_name = "mmc_send_io_op_cond",
	.entry_handler = on_entry,
	.handler = on_return,
	.data_size = sizeof(struct call),
	.maxactive = 4,
};

static int __init e1_init(void) { return register_kretprobe(&probe); }
static void __exit e1_exit(void) { unregister_kretprobe(&probe); }
module_init(e1_init);
module_exit(e1_exit);
MODULE_DESCRIPTION("LincStation E1: skip the SDIO voltage switch of the 1.8 V Wi-Fi card");
MODULE_LICENSE("GPL");

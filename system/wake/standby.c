// SPDX-License-Identifier: MIT
// Network standby for the LincStation E1. A real power-off cuts the supply of the network card, so nothing can wake the NAS.
// Instead, systemd starts this program as the very last one, when every service is stopped and every disk is unmounted.
// It stops the hard disks, the fan, the lights and three processor cores, and waits. Then it restarts the NAS after:
//   a magic packet on the cable, a press on the power button, or the time of the clock alarm.
//   standby check  IFACE     is Wake-on-LAN switched on for this card? (exit code 0: yes)
//   standby listen IFACE     wait for a magic packet, say so and stop: a test that changes nothing
//   /shutdown poweroff       used by systemd
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/ethtool.h>
#include <linux/if_ether.h>
#include <linux/if_packet.h>
#include <linux/input.h>
#include <linux/sockios.h>
#include <linux/watchdog.h>
#include <net/if.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <unistd.h>

static void put(const char *path, const char *text) {
    int f = open(path, O_WRONLY | O_CLOEXEC);
    if (f >= 0) { if (write(f, text, strlen(text)) < 0) {} close(f); }
}
static int get(const char *path, char *text, int size) {
    int f = open(path, O_RDONLY | O_CLOEXEC), n = f < 0 ? -1 : (int)read(f, text, size - 1);
    if (f >= 0) close(f);
    text[n > 0 ? n : 0] = 0; text[strcspn(text, "\n")] = 0;
    return n > 0;
}
static void say(const char *text) { char line[200]; snprintf(line, sizeof line, "<5>lincstation-standby: %s\n", text); put("/dev/kmsg", line); }
// Do something with every entry of a folder whose name starts with a prefix.
static void each(const char *folder, const char *prefix, void (*act)(const char *path)) {
    DIR *d = opendir(folder); struct dirent *e; char path[600];
    while (d && (e = readdir(d))) if (!strncmp(e->d_name, prefix, strlen(prefix)) && e->d_name[0] != '.') { snprintf(path, sizeof path, "%s/%s", folder, e->d_name); act(path); }
    if (d) closedir(d);
}
static void in(const char *path, const char *name, const char *text) { char p[700]; snprintf(p, sizeof p, "%s/%s", path, name); put(p, text); }
static void allow_stop(const char *path) { in(path, "manage_system_start_stop", "1"); }
static void stop_disk(const char *path) { // the kernel empties the cache, then stops the motor
    char p[700]; snprintf(p, sizeof p, "%s/device/scsi_disk", path); each(p, "", allow_stop); in(path, "device/delete", "1");
}
static void light(const char *path) { in(path, "trigger", "none"); in(path, "brightness", strstr(path, "standby") ? "40" : "0"); }
static void slow(const char *path) { in(path, "scaling_governor", "powersave"); }
static void cool(const char *path) {
    // The fan stops, and the kernel starts it again from 60 C. Highest first: the steps must stay in order.
    char p[700], text[40]; int trip[3], n = 0;
    snprintf(p, sizeof p, "%s/type", path);
    if (!get(p, text, sizeof text) || strcmp(text, "cpu-thermal")) return;
    for (int i = 0; i < 12 && n < 3; i++) { snprintf(p, sizeof p, "%s/trip_point_%d_type", path, i); if (get(p, text, sizeof text) && !strcmp(text, "active")) trip[n++] = i; }
    int temp[3];
    for (int i = 0; i < n; i++) { snprintf(p, sizeof p, "%s/trip_point_%d_temp", path, trip[i]); temp[i] = get(p, text, sizeof text) ? atoi(text) : 0; }
    for (int step = 0; step < n; step++) { // the highest remaining step
        int best = 0; for (int i = 1; i < n; i++) if (temp[i] > temp[best]) best = i;
        snprintf(p, sizeof p, "%s/trip_point_%d_temp", path, trip[best]); snprintf(text, sizeof text, "%d", 66000 - 3000 * step); put(p, text); temp[best] = -1;
    }
}
static int ethtool(const char *card, void *data) {
    struct ifreq r = {0}; int s = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0), ok;
    strncpy(r.ifr_name, card, IFNAMSIZ - 1); r.ifr_data = data; ok = ioctl(s, SIOCETHTOOL, &r); close(s); return ok;
}
static int wanted(const char *card) { struct ethtool_wolinfo w = {.cmd = ETHTOOL_GWOL}; return !ethtool(card, &w) && (w.wolopts & WAKE_MAGIC); }
static unsigned char mac[2][6]; // the address in use, and the one from the factory
static int listen_on(const char *card) {
    struct ifreq r = {0}; int s = socket(AF_PACKET, SOCK_RAW | SOCK_CLOEXEC, htons(ETH_P_ALL));
    if (s < 0) return -1;
    strncpy(r.ifr_name, card, IFNAMSIZ - 1);
    if (ioctl(s, SIOCGIFHWADDR, &r)) { close(s); return -1; }
    memcpy(mac[0], r.ifr_hwaddr.sa_data, 6); memcpy(mac[1], mac[0], 6);
    struct { struct ethtool_perm_addr h; unsigned char a[32]; } p = {.h = {.cmd = ETHTOOL_GPERMADDR, .size = 32}};
    static const unsigned char none[6];
    if (!ethtool(card, &p) && p.h.size == 6 && memcmp(p.a, none, 6)) memcpy(mac[1], p.a, 6);
    if (!ioctl(s, SIOCGIFFLAGS, &r) && !(r.ifr_flags & IFF_UP)) { r.ifr_flags |= IFF_UP; ioctl(s, SIOCSIFFLAGS, &r); }
    ioctl(s, SIOCGIFINDEX, &r);
    struct sockaddr_ll a = {.sll_family = AF_PACKET, .sll_protocol = htons(ETH_P_ALL), .sll_ifindex = r.ifr_ifindex};
    if (bind(s, (struct sockaddr *)&a, sizeof a)) { close(s); return -1; }
    return s;
}
static int magic(const unsigned char *data, int size) { // six bytes FF, then sixteen times the address, anywhere in the frame
    for (int i = 0; i + 102 <= size; i++) {
        int n = 0; while (n < 6 && data[i + n] == 0xff) n++;
        if (n < 6) continue;
        for (int m = 0; m < 2; m++) { for (n = 0; n < 16 && !memcmp(data + i + 6 + 6 * n, mac[m], 6); n++) {} if (n == 16) return 1; }
    }
    return 0;
}
static long number(const char *path) { char t[40]; return get(path, t, sizeof t) ? atol(t) : 0; }
static const char *wait_for(const char *card, int all) {
    struct pollfd f[34]; int n = 1, dog = -1; long alarm[2] = {0}; char path[80]; unsigned char data[2048];
    f[0] = (struct pollfd){.fd = listen_on(card), .events = POLLIN};
    if (all) {
        for (int i = 0; i < 32; i++) { snprintf(path, sizeof path, "/dev/input/event%d", i); int e = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC); if (e >= 0) f[n++] = (struct pollfd){.fd = e, .events = POLLIN}; }
        for (int i = 0; i < 2; i++) { snprintf(path, sizeof path, "/sys/class/rtc/rtc%d/wakealarm", i); alarm[i] = number(path); }
        // The watchdog restarts the NAS if this program ever stops answering.
        dog = open("/dev/watchdog", O_WRONLY | O_CLOEXEC); int seconds = 40; if (dog >= 0) ioctl(dog, WDIOC_SETTIMEOUT, &seconds);
        if (f[0].fd < 0 && n == 1) return "nothing to wait for";
    } else if (f[0].fd < 0) return NULL;
    for (;;) {
        if (dog >= 0) ioctl(dog, WDIOC_KEEPALIVE, 0);
        if (poll(f, n, 5000) < 0 && errno != EINTR) sleep(1);
        if (f[0].fd >= 0 && f[0].revents) { int size = (int)recv(f[0].fd, data, sizeof data, MSG_DONTWAIT); if (size > 0 && magic(data, size)) return "magic packet"; if (size < 0 && errno != EAGAIN) sleep(1); }
        for (int i = 1; i < n; i++) {
            struct input_event e; ssize_t size = 0;
            while (f[i].revents && (size = read(f[i].fd, &e, sizeof e)) == sizeof e) if (e.type == EV_KEY && e.code == KEY_POWER && e.value == 1) return "power button";
            if (f[i].revents & (POLLHUP | POLLERR)) f[i].fd = -1;
        }
        for (int i = 0; i < 2; i++) if (alarm[i]) { snprintf(path, sizeof path, "/sys/class/rtc/rtc%d/since_epoch", i); if (number(path) >= alarm[i]) return "clock alarm"; }
    }
}
int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "check")) return !wanted(argv[2]);
    if (argc == 3 && !strcmp(argv[1], "listen")) { const char *why = wait_for(argv[2], 0); if (!why) { perror(argv[2]); return 1; } puts(why); return 0; }
    if (getpid() != 1) { fputs("usage: standby check|listen INTERFACE\n", stderr); return 2; }
    // From here on, this is the last program of the NAS. The old system is read-only already.
    sync(); umount2("/oldroot", MNT_DETACH);
    if (argc > 1 && strcmp(argv[1], "poweroff")) { reboot(RB_AUTOBOOT); for (;;) pause(); }
    each("/sys/block", "sd", stop_disk); each("/sys/class/leds", "", light); each("/sys/class/thermal", "thermal_zone", cool);
    each("/sys/devices/system/cpu/cpufreq", "policy", slow);
    for (int i = 1; i < 4; i++) { char p[60]; snprintf(p, sizeof p, "/sys/devices/system/cpu/cpu%d/online", i); put(p, "0"); }
    say("network standby"); say(wait_for("eth0", 1)); sync(); reboot(RB_AUTOBOOT);
    for (;;) pause();
}

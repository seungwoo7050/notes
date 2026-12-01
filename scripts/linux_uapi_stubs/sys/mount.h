#ifndef _STUB_SYS_MOUNT_H
#define _STUB_SYS_MOUNT_H
#ifndef MS_RDONLY
#define MS_RDONLY      1
#endif
#ifndef MS_NOSUID
#define MS_NOSUID      2
#endif
#ifndef MS_NODEV
#define MS_NODEV       4
#endif
#ifndef MS_NOEXEC
#define MS_NOEXEC      8
#endif
#ifndef MS_BIND
#define MS_BIND        4096
#endif
#ifndef MS_REC
#define MS_REC         16384
#endif
#ifndef MS_PRIVATE
#define MS_PRIVATE     (1 << 18)
#endif
#ifndef MNT_DETACH
#define MNT_DETACH     2
#endif
int mount(const char *source, const char *target, const char *filesystemtype, unsigned long mountflags, const void *data);
int umount2(const char *target, int flags);
#endif

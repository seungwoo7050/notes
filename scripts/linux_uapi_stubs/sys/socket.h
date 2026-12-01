#ifndef _STUB_SYS_SOCKET_H
#define _STUB_SYS_SOCKET_H
#define sendfile _darwin_sendfile_unused
#include_next <sys/socket.h>
#undef sendfile
#ifndef MSG_ZEROCOPY
#define MSG_ZEROCOPY 0x4000000
#endif
#ifndef SO_ZEROCOPY
#define SO_ZEROCOPY 60
#endif
#ifndef SOCK_CLOEXEC
#define SOCK_CLOEXEC 02000000
#endif
#ifndef SOCK_NONBLOCK
#define SOCK_NONBLOCK 00004000
#endif
#endif

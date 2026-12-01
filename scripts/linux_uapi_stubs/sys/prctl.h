#ifndef _STUB_SYS_PRCTL_H
#define _STUB_SYS_PRCTL_H
#define PR_SET_NO_NEW_PRIVS 38
#define PR_GET_NO_NEW_PRIVS 39
#define PR_CAPBSET_READ     23
#define PR_CAPBSET_DROP     24
#define PR_SET_SECCOMP      22
#define PR_SET_DUMPABLE     4
#define PR_SET_KEEPCAPS     8
int prctl(int option, ...);
#endif

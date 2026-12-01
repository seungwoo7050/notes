#ifndef _STUB_SYS_SYSCALL_H
#define _STUB_SYS_SYSCALL_H
#include_next <sys/syscall.h>
#ifndef SYS_futex
#define SYS_futex 202
#endif
#ifndef __NR_futex
#define __NR_futex SYS_futex
#endif
#ifndef __NR_read
#define __NR_read 0
#endif
#ifndef __NR_write
#define __NR_write 1
#endif
#ifndef __NR_openat
#define __NR_openat 257
#endif
#ifndef __NR_close
#define __NR_close 3
#endif
#ifndef __NR_fstat
#define __NR_fstat 5
#endif
#ifndef __NR_mmap
#define __NR_mmap 9
#endif
#ifndef __NR_brk
#define __NR_brk 12
#endif
#ifndef __NR_exit
#define __NR_exit 60
#endif
#ifndef __NR_exit_group
#define __NR_exit_group 231
#endif
#ifndef __NR_execve
#define __NR_execve 59
#endif
#ifndef __NR_clone
#define __NR_clone 56
#endif
#ifndef __NR_ptrace
#define __NR_ptrace 101
#endif
#ifndef __NR_pivot_root
#define __NR_pivot_root 155
#endif
#ifndef __NR_seccomp
#define __NR_seccomp 317
#endif
#ifndef __NR_io_uring_setup
#define __NR_io_uring_setup 425
#endif
#ifndef __NR_io_uring_enter
#define __NR_io_uring_enter 426
#endif
#ifndef __NR_io_uring_register
#define __NR_io_uring_register 427
#endif
#ifndef __NR_landlock_create_ruleset
#define __NR_landlock_create_ruleset 444
#endif
#ifndef __NR_landlock_add_rule
#define __NR_landlock_add_rule 445
#endif
#ifndef __NR_landlock_restrict_self
#define __NR_landlock_restrict_self 446
#endif
#endif

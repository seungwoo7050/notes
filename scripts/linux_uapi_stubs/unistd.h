#ifndef _STUB_UNISTD_H
#define _STUB_UNISTD_H
#include_next <unistd.h>
#include <sys/types.h>
#ifndef SPLICE_F_MOVE
#define SPLICE_F_MOVE     1
#define SPLICE_F_NONBLOCK 2
#define SPLICE_F_MORE     4
#endif
ssize_t splice(int fd_in, off_t *off_in, int fd_out, off_t *off_out, size_t len, unsigned int flags);
int pivot_root(const char *new_root, const char *put_old);
#endif

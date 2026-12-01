#ifndef _STUB_LIBURING_H
#define _STUB_LIBURING_H
#include <stdint.h>
#include <sys/uio.h>
#include <linux/io_uring.h>
struct io_uring_sq { unsigned *khead, *ktail, *kring_mask, *kring_entries, *kflags, *kdropped, *array; struct io_uring_sqe *sqes; };
struct io_uring_cq { unsigned *khead, *ktail, *kring_mask, *kring_entries, *koverflow; struct io_uring_cqe *cqes; };
struct io_uring { struct io_uring_sq sq; struct io_uring_cq cq; unsigned flags; int ring_fd; };
int io_uring_queue_init(unsigned entries, struct io_uring *ring, unsigned flags);
int io_uring_queue_init_params(unsigned entries, struct io_uring *ring, struct io_uring_params *p);
void io_uring_queue_exit(struct io_uring *ring);
struct io_uring_sqe *io_uring_get_sqe(struct io_uring *ring);
void io_uring_prep_read(struct io_uring_sqe *sqe, int fd, void *buf, unsigned nbytes, uint64_t offset);
void io_uring_prep_write(struct io_uring_sqe *sqe, int fd, const void *buf, unsigned nbytes, uint64_t offset);
void io_uring_prep_read_fixed(struct io_uring_sqe *sqe, int fd, void *buf, unsigned nbytes, uint64_t offset, int buf_index);
void io_uring_sqe_set_data(struct io_uring_sqe *sqe, void *data);
int io_uring_submit(struct io_uring *ring);
int io_uring_wait_cqe(struct io_uring *ring, struct io_uring_cqe **cqe_ptr);
int io_uring_peek_cqe(struct io_uring *ring, struct io_uring_cqe **cqe_ptr);
void io_uring_cqe_seen(struct io_uring *ring, struct io_uring_cqe *cqe);
void *io_uring_cqe_get_data(const struct io_uring_cqe *cqe);
int io_uring_register_buffers(struct io_uring *ring, const struct iovec *iovecs, unsigned nr_iovecs);
int io_uring_register_files(struct io_uring *ring, const int *files, unsigned nr_files);
#endif

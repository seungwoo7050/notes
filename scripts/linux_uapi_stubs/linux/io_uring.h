#ifndef _STUB_LINUX_IO_URING_H
#define _STUB_LINUX_IO_URING_H
#include <stdint.h>
#define IORING_SETUP_SQPOLL (1U << 1)
#define IORING_SETUP_IOPOLL (1U << 0)
#define IORING_OFF_SQ_RING  0ULL
#define IORING_OFF_CQ_RING  0x8000000ULL
#define IORING_OFF_SQES     0x10000000ULL
#define IORING_ENTER_GETEVENTS (1U << 0)
#define IORING_ENTER_SQ_WAKEUP (1U << 1)
#define IORING_OP_NOP   0
#define IORING_OP_READV 1
#define IORING_OP_READ  22
#define IORING_OP_WRITE 23
#define IORING_REGISTER_BUFFERS 0
#define IORING_REGISTER_FILES   2

struct io_sqring_offsets {
    uint32_t head, tail, ring_mask, ring_entries, flags, dropped, array, resv1;
    uint64_t user_addr;
};
struct io_cqring_offsets {
    uint32_t head, tail, ring_mask, ring_entries, overflow, cqes, flags, resv1;
    uint64_t user_addr;
};
struct io_uring_params {
    uint32_t sq_entries, cq_entries, flags, sq_thread_cpu, sq_thread_idle, features, wq_fd;
    uint32_t resv[3];
    struct io_sqring_offsets sq_off;
    struct io_cqring_offsets cq_off;
};
struct io_uring_sqe {
    uint8_t  opcode, flags;
    uint16_t ioprio;
    int32_t  fd;
    uint64_t off, addr;
    uint32_t len;
    uint32_t op_flags;
    uint64_t user_data;
    uint16_t buf_index, personality;
    int32_t  splice_fd_in;
    uint64_t pad2[2];
};
struct io_uring_cqe {
    uint64_t user_data;
    int32_t  res;
    uint32_t flags;
};
#endif

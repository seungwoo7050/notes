#ifndef _STUB_LINUX_ERRQUEUE_H
#define _STUB_LINUX_ERRQUEUE_H
#include <stdint.h>
struct sock_extended_err {
    uint32_t ee_errno;
    uint8_t  ee_origin;
    uint8_t  ee_type;
    uint8_t  ee_code;
    uint8_t  ee_pad;
    uint32_t ee_info;
    uint32_t ee_data;
};
#define SO_EE_ORIGIN_ZEROCOPY 5
#define SO_EE_CODE_ZEROCOPY_COPIED 1
#define SOL_IP 0
#define IP_RECVERR 11
#endif

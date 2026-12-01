#ifndef _STUB_SYS_CAPABILITY_H
#define _STUB_SYS_CAPABILITY_H
#include <stdint.h>
typedef int cap_value_t;
typedef struct _cap_struct *cap_t;
typedef enum { CAP_EFFECTIVE = 0, CAP_PERMITTED = 1, CAP_INHERITABLE = 2 } cap_flag_t;
typedef enum { CAP_CLEAR = 0, CAP_SET = 1 } cap_flag_value_t;
#define CAP_NET_BIND_SERVICE 10
#define CAP_NET_ADMIN        12
#define CAP_SYS_CHROOT       18
#define CAP_SYS_PTRACE       19
#define CAP_SYS_ADMIN        21
#define CAP_SETUID           7
#define CAP_SETGID           6
cap_t cap_get_proc(void);
cap_t cap_init(void);
int cap_set_proc(cap_t cap_p);
int cap_clear(cap_t cap_p);
int cap_set_flag(cap_t cap_p, cap_flag_t flag, int ncap, const cap_value_t *caps, cap_flag_value_t value);
int cap_drop_bound(cap_value_t cap);
int cap_free(void *obj_d);
#endif

#ifndef _STUB_BPF_HELPERS_H
#define _STUB_BPF_HELPERS_H
#include <stdint.h>
#include <linux/bpf.h>
#ifdef __APPLE__
#define SEC(name) __attribute__((used))
#else
#define SEC(name) __attribute__((section(name), used))
#endif
#define __uint(name, val) int (*name)[val]
#define __type(name, val) typeof(val) *name
static void *(*bpf_map_lookup_elem)(void *map, const void *key) = (void *)1;
static long (*bpf_map_update_elem)(void *map, const void *key, const void *value, uint64_t flags) = (void *)2;
static uint64_t (*bpf_ktime_get_ns)(void) = (void *)5;
static uint32_t (*bpf_get_smp_processor_id)(void) = (void *)8;
static uint64_t (*bpf_get_current_pid_tgid)(void) = (void *)14;
static void *(*bpf_ringbuf_reserve)(void *ringbuf, uint64_t size, uint64_t flags) = (void *)131;
static void (*bpf_ringbuf_submit)(void *data, uint64_t flags) = (void *)132;
static void (*bpf_ringbuf_discard)(void *data, uint64_t flags) = (void *)133;
static long (*bpf_redirect_map)(void *map, uint32_t key, uint64_t flags) = (void *)51;
#endif

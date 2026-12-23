; A program on a Mac is slower to start for every function it takes from the system, by about 4
; microseconds each, whether it calls it or not. bsed takes a hundred, and most runs never call two
; thirds of them: those that start threads or programs, for example. The ones below are looked up when
; they are first called instead, which makes a short run about a quarter faster.
;
; build.sh links this file in, and the linker takes these instead of the system's own.

    .section __TEXT,__text,regular,pure_instructions

; x16 points to the slot of a function: where it is, once that is known, and its name. All that can hold
; an argument is kept. Two threads may both do this, and then store the same.
    .p2align 2
find:
    stp x29, x30, [sp, #-16]!
    mov x29, sp
    sub sp, sp, #208
    stp x0, x1, [sp]
    stp x2, x3, [sp, #16]
    stp x4, x5, [sp, #32]
    stp x6, x7, [sp, #48]
    stp x8, x16, [sp, #64]
    stp q0, q1, [sp, #80]
    stp q2, q3, [sp, #112]
    stp q4, q5, [sp, #144]
    stp q6, q7, [sp, #176]
    ldr x1, [x16, #8]
    mov x0, #-2                 ; RTLD_DEFAULT
    bl _dlsym
    cbz x0, missing
    mov x17, x0
    ldp x8, x16, [sp, #64]
    str x17, [x16]
    ldp x0, x1, [sp]
    ldp x2, x3, [sp, #16]
    ldp x4, x5, [sp, #32]
    ldp x6, x7, [sp, #48]
    ldp q0, q1, [sp, #80]
    ldp q2, q3, [sp, #112]
    ldp q4, q5, [sp, #144]
    ldp q6, q7, [sp, #176]
    mov sp, x29
    ldp x29, x30, [sp], #16
    br x17
missing:
    brk #1

.macro lazy name
    .section __TEXT,__cstring,cstring_literals
name_\name:
    .asciz "\name"
    .section __DATA,__data
    .p2align 3
slot_\name:
    .quad 0, name_\name
    .section __TEXT,__text,regular,pure_instructions
    .private_extern _\name
    .globl _\name
    .p2align 2
_\name:
    adrp x16, slot_\name@PAGE
    add x16, x16, slot_\name@PAGEOFF
    ldr x17, [x16]
    cbz x17, find
    br x17
.endmacro

; Not here: functions that every run calls, and __error, as finding it could change the error it tells.
    lazy __ulock_wait
    lazy __ulock_wake
    lazy atexit
    lazy btowc
    lazy clock_gettime
    lazy clock_gettime_nsec_np
    lazy dprintf
    lazy fchmod
    lazy fchown
    lazy fcntl
    lazy fstatat
    lazy ftruncate
    lazy getentropy
    lazy getpid
    lazy getppid
    lazy getrlimit
    lazy iswctype
    lazy kevent64
    lazy kill
    lazy lseek
    lazy mbrtowc
    lazy mprotect
    lazy nanosleep
    lazy open
    lazy pipe
    lazy poll
    lazy posix_memalign
    lazy posix_spawn_file_actions_addchdir_np
    lazy posix_spawn_file_actions_adddup2
    lazy posix_spawn_file_actions_addopen
    lazy posix_spawn_file_actions_destroy
    lazy posix_spawn_file_actions_init
    lazy posix_spawnattr_destroy
    lazy posix_spawnattr_init
    lazy posix_spawnattr_setflags
    lazy posix_spawnattr_setpgroup
    lazy posix_spawnattr_setsigdefault
    lazy posix_spawnattr_setsigmask
    lazy posix_spawnp
    lazy pread
    lazy pthread_atfork
    lazy pthread_attr_destroy
    lazy pthread_attr_init
    lazy pthread_attr_set_qos_class_np
    lazy pthread_attr_setguardsize
    lazy pthread_attr_setstacksize
    lazy pthread_create
    lazy pthread_detach
    lazy pthread_join
    lazy pthread_self
    lazy raise
    lazy readlinkat
    lazy renameat
    lazy sched_yield
    lazy setlogmask
    lazy signal
    lazy sigprocmask
    lazy strerror
    lazy sysconf
    lazy sysctl
    lazy sysctlbyname
    lazy time
    lazy towlower
    lazy towupper
    lazy unlinkat
    lazy usleep
    lazy waitpid
    lazy wcrtomb
    lazy wctype

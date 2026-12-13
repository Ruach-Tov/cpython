/* Linux x86-64, disposable one-thread benchmark process only. */
#define _GNU_SOURCE
#include <stdint.h>
#include <signal.h>
#include <sys/time.h>
#include <ucontext.h>
#include <string.h>

static uintptr_t base, copy_start;
volatile sig_atomic_t copies;
volatile sig_atomic_t hits[1<<20], samples;
static void tick(int signo, siginfo_t *info, void *context)
{
    uintptr_t pc = ((ucontext_t *)context)->uc_mcontext.gregs[REG_RIP];
    samples++;
    if (pc-copy_start < 1024) copies++;
    if (pc-base < (1<<20)) hits[pc-base]++;
}
int start_samples(uintptr_t address, uintptr_t copy)
{
    base = address;
    copy_start = copy;
    copies = 0;
    memset((void *)hits,0,sizeof(hits));
    samples = 0;
    struct sigaction sa = {.sa_sigaction=tick,.sa_flags=SA_SIGINFO|SA_RESTART};
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGPROF,&sa,NULL)) return -1;
    struct itimerval timer = {{0,1000},{0,1000}};
    return setitimer(ITIMER_PROF,&timer,NULL);
}
int stop_samples(void)
{
    struct itimerval timer = {0};
    return setitimer(ITIMER_PROF,&timer,NULL);
}

#define _GNU_SOURCE
#include <signal.h>
#include <stdint.h>
#include <sys/time.h>
#include <ucontext.h>

/* Single-threaded, isolated benchmark process only. */
static volatile sig_atomic_t count;
static uintptr_t pcs[100000];
static void tick(int sig, siginfo_t *info, void *ctx) {
    if (count < 100000)
        pcs[count++] = ((ucontext_t *)ctx)->uc_mcontext.gregs[REG_RIP];
}
int begin(void) {
    struct sigaction action = {.sa_sigaction = tick, .sa_flags = SA_SIGINFO|SA_RESTART};
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGPROF, &action, NULL)) return -1;
    count = 0;
    struct itimerval t = {{0,1000},{0,1000}};
    return setitimer(ITIMER_PROF, &t, NULL);
}
int stop(uintptr_t *out) {
    struct itimerval t = {0};
    if (setitimer(ITIMER_PROF, &t, NULL)) return -1;
    int n = count;
    for (int i=0; i<n; i++) out[i]=pcs[i];
    return n;
}

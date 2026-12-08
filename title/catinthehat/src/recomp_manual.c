/**
 * Manual function overrides and ICALL diagnostics
 *
 * This file provides:
 *   - recomp_lookup_manual()  : intercept specific Xbox VAs with hand-written code
 *   - recomp_icall_fail_log() : log when an indirect call target can't be resolved
 *   - ICALL trace ring buffer  : globals used by the RECOMP_ICALL macro
 *
 * The recomp pipeline generates an auto-dispatch table (recomp_lookup) that
 * resolves most function addresses. recomp_lookup_manual() is called FIRST,
 * giving you a chance to override any function with a custom implementation.
 *
 * Common reasons to add manual overrides:
 *   - Trace a function to understand call flow (wrap the generated version)
 *   - Fix a function the lifter translated incorrectly
 *   - Stub out a function that crashes (return early, set eax to a safe value)
 *   - Redirect a function to a native implementation (e.g., skip CRT init)
 *   - Intercept D3D/audio calls for custom rendering or sound
 */

#include <stdio.h>
#include <stdint.h>
#include <stddef.h>   /* ptrdiff_t: not in stdlib.h off MSVC */
#include <stdlib.h>   /* getenv, exit: the spin verdict below */
#include <string.h>   /* strcmp: RECOMP_ICALL_FATAL */

/* One diagnostic report, one piece.
 *
 * Each report below is a dozen fprintf calls and the CRT takes its lock per
 * call, so with more than one guest thread running the lines interleave in
 * the middle of a report. Dino Crisis 3 runs six workers once it is past its
 * menus, and its log came out like this:
 *
 *   callers: 0x004DB424 <- 0x002705B4 <- 0x002705B4[ICALL] unresolved jump
 *   target 0x41B0B870 -- 1 time(s) (total calls: 6930990)
 *
 * -- two threads' reports spliced together, with a caller list that stops
 * mid-sentence and an address that belongs to neither line as read. These
 * diagnostics exist to be read during exactly the multi-threaded bring-up
 * that breaks them.
 *
 * The CRT exposes the lock these calls were already taking one at a time, so
 * hold it across the whole report instead. */
#if defined(_MSC_VER)
#  define RECOMP_DIAG_LOCK()   _lock_file(stderr)
#  define RECOMP_DIAG_UNLOCK() _unlock_file(stderr)
#elif defined(__unix__) || defined(__APPLE__)
#  define RECOMP_DIAG_LOCK()   flockfile(stderr)
#  define RECOMP_DIAG_UNLOCK() funlockfile(stderr)
#else
#  define RECOMP_DIAG_LOCK()   ((void)0)
#  define RECOMP_DIAG_UNLOCK() ((void)0)
#endif

/* ── ICALL trace ring buffer ───────────────────────────────── */

/*
 * These globals are written by the RECOMP_ICALL macro (defined in
 * recomp_types.h) every time an indirect call is dispatched. When a
 * crash occurs, the VEH handler or recomp_icall_fail_log() can dump
 * the last 16 call targets to help you trace what happened.
 *
 * The runtime owns them: xbox_kernel defines all three in
 * src/kernel/xbox_memory_layout.c, and recomp_types.h declares them extern.
 * Declare, do not define -- a definition here as well is a duplicate symbol,
 * and a project copied from this template failed to link on all three:
 *
 *   xbox_memory_layout.obj : error LNK2005: g_icall_count already defined
 *                            in recomp_manual.obj
 */
extern volatile uint32_t g_icall_trace[16];
extern volatile uint32_t g_icall_trace_idx;
extern volatile uint64_t g_icall_count;

typedef void (*recomp_func_t)(void);

/* ── Register state (defined in xbox_memory_layout.c) ──────── */

/* The guest registers (g_eax, g_esp, g_icall_saved_esp, ...) are fields of
 * one thread-local struct, declared once in recomp_cpu.h, which the lifter
 * copies into gen/ beside the code it describes. Take them from there; never
 * redeclare one here. They used to be redeclared by hand, and a declaration
 * without the thread-local storage class linked and silently read other
 * storage, so every read got 0 -- which is why the log below once reported
 * no call site: not because the guest esp was stale, but because this file
 * was not reading the guest esp at all. The names are macros now, so a
 * redeclaration no longer compiles. */
#include "recomp/gen/recomp_cpu.h"

/* g_eax: recomp_cpu.h. */
/* The guest stack pointer. At the moment an indirect call is refused, the
 * caller has already pushed its guest return address, so the top of the
 * guest stack is the call site -- the one thing the old log did not say. */
/* g_esp: recomp_cpu.h. */
extern ptrdiff_t g_xbox_mem_offset;
/* The lifted code sections, so a value on the guest stack can be told
 * apart from data when naming the callers of a refused call. */
extern uint32_t g_xbox_code_lo;
extern uint32_t g_xbox_code_hi;
/* The esp the dispatch macro captured. Not g_esp, which is stale by the time
 * a refused call is reported. Zero when the title's generated header predates
 * this, and the log then says it has no callers rather than inventing them. */
/* g_icall_saved_esp: recomp_cpu.h. */
/* Which dispatch form was refused: 0 unknown, 1 call, 2 jump. Unknown
 * means this title was lifted before the macros published it. */
/* g_icall_dispatch_form: recomp_cpu.h. */

/* ── Manual function overrides ─────────────────────────────── */

/*
 * Return a function pointer to override the given Xbox VA, or NULL
 * to fall through to the auto-generated dispatch table.
 *
 * This is called on every indirect call (RECOMP_ICALL) and every
 * direct call through the dispatch table, so keep it fast. A chain
 * of if-statements on uint32_t compiles to a simple comparison
 * sequence; for large override tables, consider a sorted array
 * with binary search.
 *
 * Examples of common override patterns:
 *
 *   // Trace wrapper: log entry/exit around the generated function
 *   extern void sub_00012345(void);
 *   static void traced_sub_00012345(void) {
 *       fprintf(stderr, "[TRACE] sub_00012345 entered, eax=0x%08X\n", g_eax);
 *       sub_00012345();
 *       fprintf(stderr, "[TRACE] sub_00012345 returned, eax=0x%08X\n", g_eax);
 *   }
 *
 *   // Stub: skip a function entirely (return 0 in eax)
 *   static void stub_00067890(void) {
 *       g_eax = 0;
 *   }
 *
 *   // Fix: replace a broken lifted function with correct C
 *   static void fixed_sub_000ABCDE(void) {
 *       // Read arguments from stack/registers per calling convention
 *       uint32_t arg1 = g_ecx;
 *       uint32_t arg2 = MEM32(g_esp + 4);
 *       // ... correct implementation ...
 *       g_eax = result;
 *   }
 */
recomp_func_t recomp_lookup_manual(uint32_t xbox_va)
{
    /*
     * TODO: Add your overrides here. Examples:
     *
     * if (xbox_va == 0x00012345) return traced_sub_00012345;
     * if (xbox_va == 0x00067890) return stub_00067890;
     * if (xbox_va == 0x000ABCDE) return fixed_sub_000ABCDE;
     */

    (void)xbox_va;
    return (recomp_func_t)0;
}

/* ── ICALL failure logging ─────────────────────────────────── */

/*
 * Called when RECOMP_ICALL cannot resolve a target address.
 * This usually means one of:
 *   - A vtable dispatch to an address not in the dispatch table
 *   - A function pointer loaded from uninitialized or corrupt memory
 *   - A kernel thunk address that the bridge doesn't handle
 *
 * During early bring-up you will see many of these. Most are harmless
 * (the ICALL macro pops the dummy return address and continues).
 * Focus on the ones that cause crashes or incorrect behavior.
 */
void recomp_icall_fail_log(uint32_t va)
{
    /*
     * Rate-limited per target, reporting at 1, 10, 100 ...
     *
     * An unresolved target inside a loop is the normal case, not the rare
     * one: Mortal Kombat: Deadly Alliance produced 46843 of these for a
     * single address in one 30-second run, seventeen lines each. That buries
     * every other diagnostic in the log and says nothing the first report did
     * not. The progression is the useful part -- one line says a target was
     * never identified, a run of them says the title is stuck on it.
     */
    enum { SLOTS = 16 };
    static uint32_t seen[SLOTS];
    static uint64_t hits[SLOTS];
    static int count;
    int i;

    for (i = 0; i < count; i++)
        if (seen[i] == va)
            break;
    if (i == count) {
        if (count == SLOTS)
            return;
        seen[count] = va;
        hits[count] = 0;
        count++;
    }
    hits[i]++;
    {
        uint64_t n = hits[i];
        while (n >= 10 && n % 10 == 0)
            n /= 10;
        if (n != 1)
            return;
    }

    RECOMP_DIAG_LOCK();
    fprintf(stderr, "[ICALL] unresolved %starget 0x%08X -- %llu time(s) "
                    "(total calls: %llu)\n",
            g_icall_dispatch_form == 1 ? "call " :
            g_icall_dispatch_form == 2 ? "jump " : "",
            va, (unsigned long long)hits[i],
            (unsigned long long)g_icall_count);
    if (g_icall_dispatch_form == 2 && hits[i] == 1)
        fprintf(stderr, "  a jump, not a call: if this address is inside a "
                        "function rather than at its start, the guest is doing "
                        "its own control flow (a coroutine, a longjmp, or a "
                        "switch arm) and seeding it as a function will not "
                        "help\n");

    /*
     * Who called it. The lifted caller pushed its return address on the guest
     * stack, so code-range values above esp name the chain -- the same scan
     * the memory watchpoints use. It is a heuristic: stale return addresses
     * from earlier frames show up too, and the first entry is the reliable
     * one. It is still the difference between an address with no context and
     * a function to open, which is what an unresolved target needs.
     */
    {
        const uint8_t *stack = (const uint8_t *)g_xbox_mem_offset
                             + g_icall_saved_esp;
        int shown = 0;
        fprintf(stderr, "  callers:");
        for (i = 0; g_xbox_mem_offset && g_icall_saved_esp
                    && i < 160 && shown < 6; i++) {
            uint32_t v;
            memcpy(&v, stack + (size_t)i * 4, sizeof v);
            if (v >= g_xbox_code_lo && v < g_xbox_code_hi) {
                fprintf(stderr, "%s 0x%08X", shown ? " <-" : "", v);
                shown++;
            }
        }
        if (!shown)
            fprintf(stderr, " (none on the stack)");
        fprintf(stderr, "\n");
    }

    /* The recent-target ring buffer, once per address. What ran just before
     * an unresolved call is context for the first report and noise after. */
    if (hits[i] == 1) {
        fprintf(stderr, "  Recent ICALL targets:\n");
        for (i = 0; i < 16; i++) {
            int idx = (g_icall_trace_idx - 16 + i) & 15;
            if (g_icall_trace[idx])
                fprintf(stderr, "    [%2d] 0x%08X\n", i, g_icall_trace[idx]);
        }
    }
    RECOMP_DIAG_UNLOCK();
    fflush(stderr);
}
/* An indirect call whose target is not code: a null or wild function pointer.
 *
 * Skipping these is right -- calling a data address is worse -- but skipping
 * them *silently* is not. They almost always arrive inside a loop, so the
 * symptom is a hang with no output rather than a diagnosable null vtable call.
 *
 * Rate-limited per address: a spin can produce millions of these, and the
 * useful information is which addresses occur, not how often.
 */
void recomp_icall_not_code_log(uint32_t va, uint32_t saved_esp)
{
    /* A power of ten, because the rate limiter above only reaches this
     * function body at 1, 10, 100 ... and the verdict has to land on one of
     * those. A hundred thousand skips of one target is unambiguous: no title
     * makes progress through that. */
    enum { SLOTS = 16, SPIN_VERDICT = 100000 };
    static uint32_t seen[SLOTS];
    static uint64_t hits[SLOTS];
    static int count;
    static int said_it;   /* the verdict below is said once, not once per target */
    int i;

    for (i = 0; i < count; i++)
        if (seen[i] == va)
            break;
    if (i == count) {
        if (count == SLOTS)
            return;
        seen[count] = va;
        hits[count] = 0;
        count++;
    }
    hits[i]++;
    /* Report at 1, 10, 100, 1000 ... rather than once. A single line says a
     * wild pointer was skipped; the progression says it is being skipped in a
     * loop, which is the difference between a curiosity and the reason the
     * title is hung. */
    {
        uint64_t n = hits[i];
        while (n >= 10 && n % 10 == 0)
            n /= 10;
        if (n != 1)
            return;
    }
    {
        /* The call site, read off the guest stack. Without it the log
         * says a wild pointer was skipped but not by whom, and the
         * caller is the only thing that leads anywhere.
         *
         * It comes from the esp the dispatch macro captured, not from
         * g_esp. The lifted call site pushes its return address onto the
         * *local* esp and only syncs g_esp at certain points, so g_esp is
         * stale here -- it read 0 exactly when a null target most needed
         * explaining, which sent three rounds of Jet Set Radio Future
         * chasing inferences instead of a call site. saved_esp is the value
         * before that push, so the return address is the dword below it.
         *
         * Only for the call form. A tail jump pushes no return address, so
         * that dword is whatever the frame happened to leave there: Tony
         * Hawk's Pro Skater 2X reported "from 0x00000008" and then "from
         * 0x00000004" for the same million skipped calls, and both are
         * plainly not code. Printing a number that cannot be an address as
         * though it were the caller is worse than printing nothing, because
         * it is the one field a reader goes to next.
         *
         * So: name the form, and where the top of the stack cannot answer,
         * scan for code-range values the way the unresolved-target logger
         * above does. Stale return addresses from earlier frames come back
         * too and the first is the reliable one, but a list of real code
         * addresses is a place to start and 0x00000008 is not. */
        uint32_t caller = 0;
        if (g_icall_dispatch_form != 2 && saved_esp >= 4 && g_xbox_mem_offset)
            caller = *(const uint32_t *)((const uint8_t *)g_xbox_mem_offset
                                         + (saved_esp - 4));
        if (caller < g_xbox_code_lo || caller >= g_xbox_code_hi)
            caller = 0;
        RECOMP_DIAG_LOCK();
    fprintf(stderr, "[ICALL] target 0x%08X is not code -- skipped "
                        "%llu time(s) via a %s",
                va, (unsigned long long)hits[i],
                g_icall_dispatch_form == 2 ? "jump" : "call");
        if (caller)
            fprintf(stderr, " from 0x%08X", caller);
        fprintf(stderr, " (null or wild function pointer, at call #%llu)\n",
                (unsigned long long)g_icall_count);

        /* The stack scan, once per address: the same heuristic the
         * unresolved-target logger uses, and the only thing that names a
         * caller when the return address is not where it should be. */
        if (hits[i] == 1) {
            const uint8_t *stack = (const uint8_t *)g_xbox_mem_offset
                                 + saved_esp;
            int shown = 0, k;
            fprintf(stderr, "  callers:");
            for (k = 0; g_xbox_mem_offset && saved_esp
                        && k < 160 && shown < 6; k++) {
                uint32_t v;
                memcpy(&v, stack + (size_t)k * 4, sizeof v);
                if (v >= g_xbox_code_lo && v < g_xbox_code_hi) {
                    fprintf(stderr, "%s 0x%08X", shown ? " <-" : "", v);
                    shown++;
                }
            }
            if (!shown)
                fprintf(stderr, " (none on the stack)");
            fprintf(stderr, "\n");
        }

        /* RECOMP_ICALL_FATAL=1: fault here instead of skipping, so the crash
         * handler prints the guest call stack that reached this call.
         *
         * The caller printed above is read from the top of the guest stack,
         * which is right only when the lifted call site pushed a return
         * address there and nothing has since moved esp. When it reads 0 --
         * exactly the case where a null target most needs explaining -- the
         * line says a wild pointer was skipped and nothing about by whom. A
         * deliberate fault costs the run and buys the backtrace. */
        {
            static int fatal = -1;
            if (fatal < 0) {
                const char *v = getenv("RECOMP_ICALL_FATAL");
                fatal = v && *v && strcmp(v, "0") != 0;
            }
            if (fatal) {
                fprintf(stderr, "[ICALL] RECOMP_ICALL_FATAL: faulting here for "
                                "a backtrace\n");
                fflush(stderr);
                *(volatile int *)0 = 1;
            }
        }
    }

    /* Past a certain count this stops being a warning and becomes a verdict.
     *
     * A skipped call sets eax to 0 and returns. Zero is a fine answer for a
     * null function pointer in most code -- it reads as NULL, false, or
     * nothing -- but it is also S_OK, so in COM-shaped code a loop that
     * repeats while the result is non-negative can never leave. Panzer
     * Dragoon Orta hung exactly there, three billion skips in forty seconds,
     * with no frame ever presented.
     *
     * The value is deliberately left alone: there is no return value that is
     * right for both conventions, and guessing failure would break the
     * callers for which zero is correct. What can be fixed is the silence.
     * Say plainly that the title is hung, once, and say what to do about it.
     */
    if (hits[i] == SPIN_VERDICT && !said_it) {
        said_it = 1;
        fprintf(stderr,
            "[ICALL] ^^ this is a hang, not slow progress. One target has been\n"
            "        skipped %d times. The skip returns eax = 0, which is also\n"
            "        S_OK, so a loop testing for a non-negative result will\n"
            "        never exit. Try `py -3 -m tools.seed_from_log <log>` to\n"
            "        recover the target as a function, and read\n"
            "        docs/technical/memory-watchpoints.md for who wrote the\n"
            "        pointer. Set RECOMP_ICALL_SPIN_FATAL=1 to stop here\n"
            "        instead of spinning.\n", SPIN_VERDICT);
        fflush(stderr);
        if (getenv("RECOMP_ICALL_SPIN_FATAL")) {
            fprintf(stderr, "[ICALL] RECOMP_ICALL_SPIN_FATAL is set; exiting.\n");
            fflush(stderr);
            exit(3);
        }
    }
    RECOMP_DIAG_UNLOCK();
    fflush(stderr);
}


/* ── The Cat in the Hat: widescreen (Hor+) ─────────────────── */

/*
 * The game has no 16:9 mode. Widescreen widens its camera where the game
 * builds it, so its own culling sees the wider view too
 * (docs/agents/widescreen.md in the port project for how these were found):
 *
 *   sub_000CE120  the camera's culling frusta, in screen pixels: half the
 *                 back buffer's width and height (from sub_00134650, which
 *                 reads the back buffer's size) over a focal length worked
 *                 out from the vertical field of view. Widened by asking
 *                 the screen-size call for a width 1/factor wider while it
 *                 runs. The screen mapping built from the same half-width
 *                 (sub_000CE310's scale matrix) cancels it, so points the
 *                 game projects to the screen land where they did.
 *   sub_0017F823  D3DXMatrixPerspectiveFovLH. Its one caller, sub_000CE310,
 *                 builds the camera's projection with aspect 4/3 as an
 *                 immediate; the aspect is divided by the factor. Every
 *                 shader's world-view-projection is made from that matrix.
 *
 * The shadow map's light camera (an orthographic matrix, sub_000E6EE0) and
 * the 640x480 orthographic camera the HUD and menus draw 3D items through
 * (sub_000FC080) are not touched. The factor is the runtime's
 * (xbox_D3D8ClaimHorPlus): 0.75 with widescreen on, 1 with it off, so with
 * widescreen off every value below is what the game computed. The claim
 * also stops the runtime scaling a shader register itself.
 */
extern float xbox_D3D8ClaimHorPlus(void);
extern void  xbox_D3D8SetWideFramesAuto(int on);
extern void sub_000CE120_gen(void);
extern void sub_00134650_gen(void);
extern void sub_0017F823_gen(void);

#define CITH_MEM32(va) (*(volatile uint32_t *)((uintptr_t)(uint32_t)(va) + g_xbox_mem_offset))

static int cith_wide_culling;   /* inside sub_000CE120 */

static float cith_hor_plus(void)
{
    float f = xbox_D3D8ClaimHorPlus();
    return (f > 0.25f && f <= 1.0f) ? f : 1.0f;
}

/* The game's text and 2D sprites are fixed-function draws through an
 * orthographic projection in screen pixels (sub_0012EFC0: OrthoOffCenterLH
 * 0..width, 0..-height), not pre-transformed vertices, so the renderer
 * takes them for 3D. With the camera widened here rather than by the
 * renderer, they were stretched across 16:9 a third too wide. An
 * orthographic projection (no w from z) is the game's 2D, so it is reported
 * as screen-space, with its extent in the game's pixels, and is placed
 * like any other 2D: the centred 4:3 box, or the full width for a
 * backdrop or a fade. */
typedef int (*cith_screen_space_test_fn)(uint32_t handle, const void *vertices,
                                         unsigned int stride, unsigned int count,
                                         const float *world, const float *view,
                                         const float *projection, float *x_lo, float *x_hi);
extern void xbox_D3D8SetScreenSpaceTest(cith_screen_space_test_fn test);
extern unsigned int d3d8_GetGuestWidth(void);

static int cith_screen_space_test(uint32_t handle, const void *vertices, unsigned int stride,
                                  unsigned int count, const float *world, const float *view,
                                  const float *proj, float *x_lo, float *x_hi)
{
    static int told;
    float wv[16], m[16], lo = 3.4e38f, hi = -3.4e38f, gw;
    const unsigned char *p = (const unsigned char *)vertices;
    unsigned int i;
    int r, c;

    (void)handle;
    if (!proj || !world || !view || stride < 3u * sizeof(float) ||
        proj[3] != 0.0f || proj[7] != 0.0f || proj[11] != 0.0f ||
        proj[15] < 0.9999f || proj[15] > 1.0001f)
        return 0;
    /* Row vectors, D3D order: clip = v * world * view * projection. */
    for (r = 0; r < 4; r++)
        for (c = 0; c < 4; c++)
            wv[r * 4 + c] = world[r * 4 + 0] * view[0 * 4 + c] + world[r * 4 + 1] * view[1 * 4 + c] +
                            world[r * 4 + 2] * view[2 * 4 + c] + world[r * 4 + 3] * view[3 * 4 + c];
    for (r = 0; r < 4; r++)
        for (c = 0; c < 4; c++)
            m[r * 4 + c] = wv[r * 4 + 0] * proj[0 * 4 + c] + wv[r * 4 + 1] * proj[1 * 4 + c] +
                           wv[r * 4 + 2] * proj[2 * 4 + c] + wv[r * 4 + 3] * proj[3 * 4 + c];
    gw = (float)d3d8_GetGuestWidth();
    if (gw <= 0.0f)
        gw = 640.0f;
    for (i = 0; i < count; i++, p += stride) {
        float v[3], x, w;
        memcpy(v, p, sizeof v);
        x = v[0] * m[0] + v[1] * m[4] + v[2] * m[8] + m[12];
        w = v[0] * m[3] + v[1] * m[7] + v[2] * m[11] + m[15];
        if (w > -1e-6f && w < 1e-6f)
            return 0;
        x = (x / w + 1.0f) * 0.5f * gw;
        if (x < lo) lo = x;
        if (x > hi) hi = x;
    }
    if (!count)
        return 0;
    if (!told) {
        told = 1;
        fprintf(stderr, "[CITH] widescreen: orthographic fixed-function draws placed as 2D\n");
    }
    *x_lo = lo;
    *x_hi = hi;
    return 1;
}

/* Called once from main() before the game starts. Claims Hor+ for the
 * title before any draw, and lets the renderer show the frames that draw
 * nothing in perspective (movies, loading screens) at 4:3 between bars
 * rather than stretched. All of it does nothing with widescreen off. */
void cith_widescreen_init(void)
{
    float f = cith_hor_plus();
    if (f != 1.0f) {
        xbox_D3D8SetWideFramesAuto(1);
        xbox_D3D8SetScreenSpaceTest(cith_screen_space_test);
        fprintf(stderr, "[CITH] widescreen: camera and culling widened by %.4f\n",
                (double)(1.0f / f));
    }
}

/* CITH_BOOT_LEVEL=<n>: for scripted test runs, go from the front end straight
 * into level n, as the game's own Bonus Levels menu does
 * (FRONTEND_LevelsSelect, 0x145332: exit state 5 = front end to level, and
 * the requested level). The state machine is sub_0009C430: the current level
 * is [0x25ECC0] (0 front end, 1 hub), the requested one [0x25EC50], the exit
 * state [0x29BD70]. Level numbers index the name table at 0x249280: 3 Plant,
 * 6 Clock, 9 Fridge, 12 Gramfone, 15 ChemSet, 18 Bath, 21 Engine, 24 Boiler,
 * 25 Boiler2, 26 BoilerB, 27 Washer, 30 Attic, 33-35 Boss1-3, 36 Secret (a
 * level's second part is +1, its bonus +2). Asked once, after the front end
 * has drawn 90 frames. CITH_BOOT_LEVEL_AGAIN=<frames>: once in a level for
 * that many frames, go back through the hub and in again (level, then level
 * to level), to test what a second load leaves behind.
 * CITH_BOOT_LEVEL_FROM_HUB=1: wait for the hub instead (reached by the script's
 * own menu presses, a saved game loaded, say) and go from there. Without the variable
 * nothing changes. Not for play: the save is a new game's. */
static void cith_boot_level(void)
{
    static int want = -2, again, phase, hub = -1;
    static unsigned frames;
    uint32_t cur, state;

    if (want == -2) {
        const char *v = getenv("CITH_BOOT_LEVEL"), *a = getenv("CITH_BOOT_LEVEL_AGAIN");
        want = v && *v ? atoi(v) : -1;
        again = a && *a ? atoi(a) : 0;
    }
    if (want < 2)
        return;
    cur = CITH_MEM32(0x25ECC0);
    state = CITH_MEM32(0x29BD70);
    if (state != 0) {
        frames = 0;
        return;
    }
    frames++;
    if (hub < 0) {
        const char *h = getenv("CITH_BOOT_LEVEL_FROM_HUB");
        hub = h && *h && *h != '0';
    }
    if (phase == 0 && cur == (uint32_t)hub && frames >= 90) {
        CITH_MEM32(0x25EC50) = (uint32_t)want;
        CITH_MEM32(0x25EC54) = 0;      /* the level's first section */
        CITH_MEM32(0x29BD70) = hub ? 3 : 5;
        phase = 1;
        frames = 0;
        fprintf(stderr, "[CITH] boot: front end to level %d (CITH_BOOT_LEVEL)\n", want);
    } else if (phase >= 1 && again > 0 && cur >= 2 && frames >= (unsigned)again) {
        const char *n = getenv("CITH_BOOT_LEVEL_NEXT");
        int next = n && *n ? atoi(n) : want;
        CITH_MEM32(0x25EC50) = (uint32_t)next;
        CITH_MEM32(0x25EC54) = 0;
        CITH_MEM32(0x29BD70) = 3;
        again = 0;
        frames = 0;
        fprintf(stderr, "[CITH] boot: level %u to level %d (CITH_BOOT_LEVEL_AGAIN)\n", cur, next);
    }
}

/* void CAMERA_SetupFrusta(void) -- name guessed */
void sub_000CE120(void)
{
    cith_boot_level();
    cith_wide_culling = cith_hor_plus() != 1.0f;
    sub_000CE120_gen();
    cith_wide_culling = 0;
}

/* void VRAM_GetScreenDimensions(uint32 *w, uint32 *h) -- the name from the
 * leftover level_hub.c source. cdecl. */
void sub_00134650(void)
{
    uint32_t pw = CITH_MEM32(g_esp + 4);
    sub_00134650_gen();
    if (cith_wide_culling && pw) {
        uint32_t w = CITH_MEM32(pw);
        CITH_MEM32(pw) = (uint32_t)((float)w / cith_hor_plus() + 0.5f);
    }
}

/* D3DXMATRIX *D3DXMatrixPerspectiveFovLH(D3DXMATRIX *out, float fovy,
 *     float aspect, float zn, float zf) -- stdcall, ret 0x14. */
void sub_0017F823(void)
{
    float f = cith_hor_plus();
    if (f != 1.0f) {
        uint32_t slot = g_esp + 12, bits = CITH_MEM32(slot);
        float aspect;
        memcpy(&aspect, &bits, sizeof aspect);
        aspect /= f;
        memcpy(&bits, &aspect, sizeof bits);
        CITH_MEM32(slot) = bits;
    }
    sub_0017F823_gen();
}

/* ── Sound: an idle notice for a voice the game no longer has ──────────────
 *
 * sub_001A35E5 is DirectSound's handler for the sound chip's "voice N has
 * gone idle" trap (front-end method 0x8000, reached from the chip's
 * interrupt: sub_001A3DC9 -> sub_001A3D2D -> sub_001A3C10 -> sub_001A3B8F).
 * thiscall, ecx = the chip object, one stack argument (the hardware voice
 * number), ret 4. It looks the voice object up in the table at
 * [chip + 0x88 + N*4] and unlinks it from the chip's voice list
 * (sub_001A5A34) without checking the table entry.
 *
 * On 2026-11-25, in hand play on the emulated chip (RECOMP_AUDIO=apu), the
 * trap arrived for voice 0 after the game had freed it at the end of the
 * clock level: the entry was NULL, guest address 0 is readable in this
 * runtime, so the handler went on with a NULL voice and faulted at
 * 0xFFFFFFBE in sub_001A5A34 (play/last-run.log of that session; the save
 * had been written). Why the chip model sent the notice then is not proven:
 * its mixer thread walks the voice lists in guest memory
 * (mcpx_apu_vp_frame) while the game edits them, so a voice read from a
 * link just before the game unlinked it is the likely cause.
 *
 * A voice the game has no object for has nothing to unlink, so the notice
 * is dropped. Every other call runs the game's own body unchanged. */
extern void sub_001A35E5_gen(void);

void sub_001A35E5(void)
{
    uint32_t voice = CITH_MEM32(g_esp + 4);
    if (g_ecx && voice < 0x100 && CITH_MEM32(g_ecx + 0x88 + voice * 4) == 0) {
        static unsigned said;
        said++;
        if (said <= 8 || said % 50 == 0)
            fprintf(stderr, "[CITH] sound: idle notice for voice %u, which the game "
                            "has already freed; ignored (%u so far)\n",
                    (unsigned)voice, said);
        g_esp += 8;             /* ret 4: the return address and the argument */
        return;
    }
    sub_001A35E5_gen();
}

/* ---- The Cat in the Hat: text that names the Xbox ------------------------
 *
 * The save and quit messages in data/Menus/Global.wad speak of "Your Xbox",
 * its "free blocks" and the "Xbox Dashboard", none of which a player here
 * has. The runtime patches them as the file is read (xbox_file_patch_add),
 * each only where the bytes are still the disc's, so another version of the
 * disc is left as it is. The string table holds two copies (English and the
 * unfinished French). Each replacement is shorter and padded with NULs, and
 * keeps the button codes (0x8A, 0x88); a %d the new wording drops is an
 * argument the game's formatting simply leaves unused.
 * CITH_XBOX_TEXT=1 keeps the original wording. */
extern int xbox_file_patch_add(const char *path_suffix, unsigned long long offset,
                               const void *orig, const void *repl, unsigned len);

static const struct { unsigned off, len; const char *orig, *repl; } cith_text[] = {
    { 0x9B5814u, 115u,
      "Your Xbox doesn\x92t have enough free blocks to save games.\x0aPress \x8a to continue without saving\x0aor \x88 to free %d blocks.",
      "There isn\x92t enough free space to save games.\x0aPress \x8a to continue without saving\x0aor \x88 to free some space.\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00" },
    { 0x9B58D8u, 150u,
      "Your Xbox doesn't have enough free blocks to save games.\x0aYou need to free %d more blocks.\x0aPress \x8a to continue without saving or \x88 to free more blocks.",
      "There isn't enough free space to save games.\x0aPress \x8a to continue without saving or \x88 to free some space.\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00" },
    { 0x9B5A71u, 114u,
      "Exiting to the Xbox Dashboard will result in all unsaved game progress being lost.\x0d\x0a\x44o you still wish to continue?",
      "Quitting will lose all unsaved game progress.\x0d\x0a\x44o you still wish to continue?\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00" },
    { 0x9B7986u, 115u,
      "Your Xbox doesn\x92t have enough free blocks to save games.\x0aPress \x8a to continue without saving\x0aor \x88 to free %d blocks.",
      "There isn\x92t enough free space to save games.\x0aPress \x8a to continue without saving\x0aor \x88 to free some space.\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00" },
    { 0x9B7A4Au, 150u,
      "Your Xbox doesn't have enough free blocks to save games.\x0aYou need to free %d more blocks.\x0aPress \x8a to continue without saving or \x88 to free more blocks.",
      "There isn't enough free space to save games.\x0aPress \x8a to continue without saving or \x88 to free some space.\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00" },
    { 0x9B7BE3u, 114u,
      "Exiting to the Xbox Dashboard will result in all unsaved game progress being lost.\x0d\x0a\x44o you still wish to continue?",
      "Quitting will lose all unsaved game progress.\x0d\x0a\x44o you still wish to continue?\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00" },
};

void cith_text_init(void)
{
    const char *keep = getenv("CITH_XBOX_TEXT");
    unsigned i, n = 0;

    if (keep && *keep && strcmp(keep, "0") != 0)
        return;
    for (i = 0; i < sizeof cith_text / sizeof cith_text[0]; i++) {
        if (strlen(cith_text[i].orig) != cith_text[i].len) {
            fprintf(stderr, "[CITH] text patch %u: table length wrong, skipped\n", i);
            continue;
        }
        n += (unsigned)xbox_file_patch_add("data/Menus/Global.wad", cith_text[i].off,
                                           cith_text[i].orig, cith_text[i].repl,
                                           cith_text[i].len);
    }
    fprintf(stderr, "[CITH] text: %u Xbox-specific message(s) reworded (CITH_XBOX_TEXT=1 keeps them)\n", n);
}

/* ---- The Cat in the Hat: "Open all levels" for scripted test runs --------
 *
 * The game's cheats are registered at boot by sub_00077950: each is a 0x1C
 * object (+0 name, +4 on/off, +8 button sequence, +0xC its length, +0x10
 * handler, +0x14 next). The AllLevels object is kept at [0x2C0BA8]. Typing
 * its code (hold LT+RT+Y, then a D-pad sequence, at the main menu or the
 * pause screen) ends in sub_00077C60, which sets +4 to the handler's answer;
 * the AllLevels handler (sub_00077640) always answers 1.
 *
 * Scripted runs can't reach the later levels (Bath, Washer) in a sensible
 * time, so CITH_CHEAT_ALL_LEVELS=1 sets that flag right after registration,
 * as if the code had been typed. Without the variable nothing changes. Not
 * for play: it opens every level from the start. */
extern void sub_00077950_gen(void);

void sub_00077950(void)
{
    sub_00077950_gen();
    const char *on = getenv("CITH_CHEAT_ALL_LEVELS");
    uint32_t obj = CITH_MEM32(0x2C0BA8);
    if (on && *on && *on != '0' && obj) {
        CITH_MEM32(obj + 4) = 1;
        fprintf(stderr, "[CITH] cheat: AllLevels on (CITH_CHEAT_ALL_LEVELS)\n");
    }
}

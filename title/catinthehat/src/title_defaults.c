/*
 * title_defaults.c -- The Cat in the Hat's own defaults and launcher rows.
 *
 * Built into the game (main.c installs the settings before anything reads
 * one) and into its launcher (recomp_add_launcher ... DEFAULTS ... ROWS), so
 * both start from the same values and the launcher's GAME tab shows the
 * settings the toolkit has no row for.
 *
 * The desktop defaults are the look checked in play: 3x (2x on a base M1 or
 * M2: recomp_host_recommended_scale), widescreen, full screen, soft shadows,
 * ambient shading, a mild glow and sharpening, better water, and the company
 * logos skipped. Android starts at the guest's native resolution with a
 * cheaper filter and adaptive quality; a phone should not inherit a Mac's
 * supersampling and 16x anisotropy. Frame interpolation stays off (1): see
 * patch 0038 in the port's notes.
 */
#include <stddef.h>
#include "recomp_config.h"

/* No keys of its own: the toolkit's (Z = A, X = B, A = X, S = Y, W/Q =
 * Black/White, E/R = triggers, Return = Start, Backspace = Back, arrows =
 * D-pad), with a bindings file on top. */
const char *const recomp_title_bindings[] = { NULL };

const char *const recomp_title_settings[] = {
#if defined(__ANDROID__)
    "resolution_scale",    "1",
    "anisotropy",          "4",
    "post_soften",         "off",
    "post_sharpen",        "0.20",
    "resolve_filter",      "box",
    "shadow_soft",         "0",
    "adaptive_quality",    "auto",
    "target_fps",          "60",
#else
    "resolution_scale",    "auto",   /* 3, or 2 on a base M1 or M2 */
    "anisotropy",          "16",
    "post_soften",         "sharp",
    "post_sharpen",        "0.40",
    "resolve_filter",      "sharp",
    "shadow_soft",         "1.5",
#endif
    "widescreen",          "1",
    "fullscreen",          "1",
    "frame_interp",        "1",
    "post_ao",             "1",
    "post_ao_strength",    "0.60",
    "post_bloom",          "1",
    "post_bloom_strength", "0.06",
    "post_bloom_threshold","0.80",
    "post_rim",            "0",
    "water",               "1",
    "skip_movies",         "vug, universal, dreamworks, magenta",
    "pause_in_background", "1",
    "hd_textures",         "1",
    NULL
};

static const char *const k_off_on_v[] = { "0", "1", NULL };
static const char *const k_off_on_l[] = { "Off", "On", NULL };
static const char *const k_soft_v[]   = { "0", "1.5", NULL };
static const char *const k_soft_l[]   = { "As the console", "Soft", NULL };
static const char *const k_sharp_v[]  = { "0", "0.20", "0.40", "0.60", NULL };
static const char *const k_sharp_l[]  = { "Off", "Light", "Medium", "Strong", NULL };
static const char *const k_rim_v[]    = { "0", "0.30", "0.60", NULL };
static const char *const k_rim_l[]    = { "Off", "Light", "Strong", NULL };
static const char *const k_logo_v[]   = { "none", "vug, universal, dreamworks, magenta", NULL };
static const char *const k_logo_l[]   = { "Play them", "Skip them", NULL };

const RecompTitleRow recomp_title_rows[] = {
    { "shadow_soft", "Shadow edges",
      "Soften the edge of the shadows under the Cat and the creatures.",
      k_soft_v, k_soft_l },
    { "post_ao", "Ambient shading",
      "A soft shadow where surfaces meet: corners, under ledges, behind crates.",
      k_off_on_v, k_off_on_l },
    { "post_bloom", "Glow",
      "A mild glow around the brightest parts of the picture.",
      k_off_on_v, k_off_on_l },
    { "post_sharpen", "Sharpening",
      "Sharpen the 3D picture. The menus and the HUD are left as they are.",
      k_sharp_v, k_sharp_l },
    { "post_rim", "Rim light",
      "A thin edge of light on characters against the background. Not the console's look.",
      k_rim_v, k_rim_l },
    { "hd_textures", "HD textures",
      "Use the HD textures made from your disc, once they are ready. Off shows the originals.",
      k_off_on_v, k_off_on_l },
    { "water", "Better water",
      "Refraction and highlights on the water in Trouble Bath and Wishy Washy.",
      k_off_on_v, k_off_on_l },
    { "skip_movies", "Company logos",
      "The four logo movies before the title screen. The game's own movies always play.",
      k_logo_v, k_logo_l },
    { "pause_in_background", "Pause in the background",
      "Hold the game and its sound while another window is in front.",
      k_off_on_v, k_off_on_l },
    { NULL, NULL, NULL, NULL, NULL }
};

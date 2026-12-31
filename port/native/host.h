// SDL window, keyboard and game controllers.
#ifndef GH3_HOST_H
#define GH3_HOST_H
#include <stdint.h>

typedef struct { uint32_t bits, whammy, tilt, bits2, whammy2, tilt2; int quit; } Input;

int host_init(void);
Input host_input(int phase, int frame); // frame counts from 1, for GH3_SCRIPT
void host_present(const uint32_t *fb, int widescreen);
void host_shutdown(void);

#endif

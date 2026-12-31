// Movie overlay: decodes the MJPEG frames of tools/build_movies.py's GH3M
// files and draws the current frame into the game's 960x540 framebuffer.
// Both hosts draw the movie for slot 0 from gh_stat 27..31; the audio side is
// in audio.c (audio_movie) and web/mixer.js.
#ifndef GH3_MOVIE_H
#define GH3_MOVIE_H
#include <stdint.h>

// Draw the active movie (if any) over `fb` (the Game framebuffer). Returns 1
// when a movie is active and the framebuffer was overwritten (black if the
// asset is missing), 0 when no movie is playing.
int movie_render(void *g, uint32_t *fb);

#endif

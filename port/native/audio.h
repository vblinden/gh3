// Mixer, background decoding and song clock. web/mixer.js and web/main.js do
// the same in the browser; change both together.
#ifndef GH3_AUDIO_H
#define GH3_AUDIO_H
#include <stdint.h>

void audio_init(const char *data_dir);   // reads songs.json and sfx.json
int audio_song_index(const char *id);    // -1 if unknown
int audio_load(int song, int coop);      // call every frame; 1 once the stems are decoded
void audio_rewind(int pos_ms);
void audio_run(int run);                 // the song plays and its clock moves
int audio_clock_ms(void);                // negative during the count-in
void audio_gains(int guitar, int song, int rhythm, int pitch); // gh_stat 9..12
void audio_stereo(int stereo);           // gh_stat 18: 1 stereo, 0 mono
void audio_preview_gain(float gain);     // gh_stat 25
void audio_menu(int on, float gain);     // gh_stat 19, 20: menu music on and gain
void audio_preview(int song);            // -1 stops it
void audio_sfx(uint32_t id, float level);
void audio_movie(int index, int active, int paused, int time_ms, int serial);
void audio_shutdown(void);

#endif

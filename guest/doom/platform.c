// Connects Doom (through doomgeneric) to the machine: its pictures, keys, time and data.

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "doomgeneric.h"
#include "doomkeys.h"
#include "doomtype.h"
#include "i_system.h"
#include "i_timer.h"
#include "i_video.h"
#include "libc.h"
#include "w_file.h"
#include "z_zone.h"

// Shows a picture, and gives the keys that are down
unsigned show(const unsigned *pixels, unsigned width, unsigned height, unsigned rate);

// ---- Time

// Doom never learns the real time. Its clock goes on by one tic, 1/35 of a second, for each picture
// that it shows, and for enough sleep. So a game depends only on the keys that it gets, and the
// same keys give the same game.

static unsigned tics;
static unsigned slept;  // since the last whole tic, in 1/35 ms, of which a tic has 1000

int I_GetTime(void) { return (int)tics; }

// Doom also computes the tics from this, rounding down, so it is rounded up.
int I_GetTimeMS(void) { return (int)((tics * 200 + 6) / 7); }

void I_Sleep(int ms) {
  slept += (unsigned)ms * TICRATE;
  tics += slept / 1000;
  slept %= 1000;
}

void I_InitTimer(void) {}
void I_WaitVBL(int count) { (void)count; }

// ---- Keys

// What each bit of the keys means. arcade/src/page.html has the same list.
static const unsigned char meanings[] = {
    KEY_LEFTARROW, KEY_RIGHTARROW, KEY_FIRE, KEY_UPARROW, KEY_DOWNARROW, KEY_STRAFE_L,
    KEY_STRAFE_R, KEY_USE, KEY_RSHIFT, KEY_ENTER, KEY_ESCAPE, KEY_TAB, 'y',
    'n', '1', '2', '3', '4', '5', '6', '7',
};

static unsigned down;  // The keys that are down
static unsigned told;  // The keys that Doom thinks are down

// Tells Doom of one key that changed, if there is one.
int DG_GetKey(int *pressed, unsigned char *key) {
  for (unsigned i = 0; i < sizeof meanings; i++) {
    unsigned bit = 1u << i;
    if (((down ^ told) & bit) != 0) {
      told ^= bit;
      *pressed = (down & bit) != 0;
      *key = meanings[i];
      return 1;
    }
  }
  return 0;
}

// ---- Pictures

static unsigned pixels[DOOMGENERIC_RESX * DOOMGENERIC_RESY];

void DG_DrawFrame(void) {
  // Doom's pixels are numbers of colors.
  unsigned palette[256];
  for (int i = 0; i < 256; i++)
    palette[i] = 0xff000000u | colors[i].b << 16 | colors[i].g << 8 | colors[i].r;
  for (int i = 0; i < DOOMGENERIC_RESX * DOOMGENERIC_RESY; i++)
    pixels[i] = palette[DG_ScreenBuffer[i]];
  down = show(pixels, DOOMGENERIC_RESX, DOOMGENERIC_RESY, TICRATE);
  tics++;
}

// ---- Data

// The data is in memory from the start, so Doom uses it where it is.
static const unsigned char *data;
static unsigned data_length;

extern wad_file_class_t stdc_wad_file;

static wad_file_t *open_data(char *path) {
  (void)path;
  wad_file_t *file = Z_Malloc(sizeof *file, PU_STATIC, 0);
  file->file_class = &stdc_wad_file;
  file->mapped = (byte *)data;
  file->length = data_length;
  return file;
}

static void close_data(wad_file_t *file) { Z_Free(file); }

static size_t read_data(wad_file_t *file, unsigned offset, void *to, size_t count) {
  if (offset > file->length) return 0;
  if (count > file->length - offset) count = file->length - offset;
  memcpy(to, file->mapped + offset, count);
  return count;
}

// It has the name of the file that it replaces, w_file_stdc.c.
wad_file_class_t stdc_wad_file = {open_data, close_data, read_data};

struct header {
  char kind[4];
  unsigned lumps;
  unsigned directory;
};

struct lump {
  unsigned start;
  unsigned size;
  char name[8];
};

// Whether the data is a whole game, whose directory lies inside it. Doom checks little of this.
static int is_whole(void) {
  struct header header;
  if (data_length < sizeof header) return 0;
  memcpy(&header, data, sizeof header);
  return memcmp(header.kind, "IWAD", 4) == 0 && header.directory <= data_length &&
         header.lumps <= (data_length - header.directory) / sizeof(struct lump);
}

// Doom tells its games apart by the file's name. Doom II's first level is MAP01.
static char *name_of_data(void) {
  struct header header;
  memcpy(&header, data, sizeof header);
  for (unsigned i = 0; i < header.lumps; i++) {
    struct lump lump;
    memcpy(&lump, data + header.directory + i * sizeof lump, sizeof lump);
    if (strncmp(lump.name, "MAP01", 8) == 0) return "freedoom2.wad";
  }
  return "freedoom1.wad";
}

// ---- Start and end

static void quit(void) { exit(0); }

// Doom runs what was registered first last, and would go on after it.
void DG_Init(void) { I_AtExit(quit, false); }

void DG_SetWindowTitle(const char *title) { (void)title; }

int main(const unsigned char *bytes, unsigned length) {
  data = bytes;
  data_length = length;
  set_memory_end(bytes);
  if (!is_whole()) {
    printf("Doom needs a whole IWAD file as its data, such as freedoom1.wad.\n");
    return 1;
  }
  char *name = name_of_data();
  set_data_path(name);

  // Doom keeps this list, and may change it.
  static char *arguments[] = {"doom", "-iwad", NULL, "-mb", "16", "-nogui", NULL};
  arguments[2] = name;
  doomgeneric_Create(6, arguments);
  while (1) doomgeneric_Tick();
}

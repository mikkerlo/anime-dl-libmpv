// Plays every file of formats.txt with libmpv-2.dll and checks that picture,
// sound and subtitles are really decoded. Built in the container, run on Windows:
//   formats.exe <libmpv-2.dll> <formats.txt> <folder with the files>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>
#include <mpv/client.h>

#define FN(n) static __typeof__(&n) p_##n;
#define ALL(X) X(mpv_create) X(mpv_initialize) X(mpv_terminate_destroy) X(mpv_set_option_string) \
  X(mpv_command) X(mpv_get_property_string) X(mpv_get_property) X(mpv_free) X(mpv_wait_event) \
  X(mpv_request_log_messages) X(mpv_error_string) X(mpv_command_ret) X(mpv_free_node_contents)
ALL(FN)

static char *prop(mpv_handle *m, const char *name) {
  static char out[8][256];
  static int n;
  char *v = p_mpv_get_property_string(m, name), *o = out[n++ % 8];
  snprintf(o, 256, "%s", v ? v : "");
  p_mpv_free(v);
  return o;
}

static char *field(char **s) {
  char *start = *s, *end = strchr(start, '|');
  if (end) *end = 0, *s = end + 1;
  while (*start == ' ') start++;
  for (char *e = start + strlen(start); e > start && strchr(" \r\n", e[-1]);) *--e = 0;
  return start;
}

// The picture with its subtitles is white all over the middle of the box. The
// generated video has no white area of that size.
static int white_box(mpv_handle *m) {
  const char *cmd[] = {"screenshot-raw", "subtitles", NULL};
  mpv_node r;
  if (p_mpv_command_ret(m, cmd, &r) < 0) return 0;
  int64_t w = 0, h = 0, stride = 0;
  const unsigned char *data = NULL;
  for (int i = 0; i < r.u.list->num; i++) {
    const char *key = r.u.list->keys[i];
    mpv_node *v = &r.u.list->values[i];
    if (!strcmp(key, "w")) w = v->u.int64;
    if (!strcmp(key, "h")) h = v->u.int64;
    if (!strcmp(key, "stride")) stride = v->u.int64;
    if (!strcmp(key, "data")) data = v->u.ba->data;
  }
  int ok = data && w == 320 && h == 180;
  for (int y = 125; ok && y < 155; y++)
    for (int x = 105; x < 215; x++)
      for (int c = 0; c < 3; c++) ok &= data[y * stride + x * 4 + c] > 225;
  p_mpv_free_node_contents(&r);
  return ok;
}

static int play(const char *dir, char *line, const char *hwdec) {
  char *file = field(&line), *video = field(&line), *audio = field(&line), *sub = field(&line), *beside = field(&line), *box = field(&line);
  char path[1024], subpath[1024], why[256] = "";
  snprintf(path, sizeof path, "%s\\%s", dir, file);
  snprintf(subpath, sizeof subpath, "%s\\%s", dir, beside);
  mpv_handle *m = p_mpv_create();
  const char *opts[][2] = {{"config", "no"}, {"vo", "null"}, {"ao", "null"}, {"sid", "1"}, {"hwdec", hwdec},
                           {"terminal", "no"}, {"untimed", "no"}, {"keep-open", "yes"}, {"autoload-files", "no"}};
  for (int i = 0; i < (int)(sizeof opts / sizeof *opts); i++) p_mpv_set_option_string(m, opts[i][0], opts[i][1]);
  if (strcmp(beside, "-")) p_mpv_set_option_string(m, "sub-files", subpath);
  p_mpv_request_log_messages(m, "error");
  p_mpv_initialize(m);
  const char *cmd[] = {"loadfile", path, NULL};
  p_mpv_command(m, cmd);
  char text[256] = "", hw[64] = "";
  DWORD start = GetTickCount();
  double pos = 0;
  while (GetTickCount() - start < 15000 && pos < 2) {
    mpv_event *e = p_mpv_wait_event(m, 0.05);
    if (e->event_id == MPV_EVENT_LOG_MESSAGE) snprintf(why, sizeof why, "%s", ((mpv_event_log_message *)e->data)->text);
    if (e->event_id == MPV_EVENT_END_FILE) break;
    p_mpv_get_property(m, "time-pos", MPV_FORMAT_DOUBLE, &pos);
    char *t = prop(m, "sub-text");
    if (*t) strcpy(text, t);
  }
  int drawn = !strcmp(box, "box") && white_box(m);
  if (drawn) strcpy(text, "(box)");
  strcpy(hw, prop(m, "hwdec-current"));
  char *v = prop(m, "current-tracks/video/codec"), *a = prop(m, "current-tracks/audio/codec"), *s = prop(m, "current-tracks/sub/codec");
  char *w = prop(m, "video-params/w"), *rate = prop(m, "audio-params/samplerate"), *dropped = prop(m, "decoder-frame-drop-count");
  int ok = pos >= 2 && !strcmp(v, video) && !strcmp(w, "320") && !strcmp(a, audio) && !strcmp(rate, "48000") &&
           (!strcmp(sub, "-") || (!strcmp(s, sub) && (!strcmp(box, "box") ? drawn : !strcmp(text, "Привет, мир"))));
  printf("%s %-24s %-5s %-9s %-8s %-10s %s%s%s\n", ok ? "ok  " : "FAIL", file, v, a, *s ? s : "-", hw, text, *why ? "  | " : "", why);
  (void)dropped;
  p_mpv_terminate_destroy(m);
  return ok;
}

int main(int argc, char **argv) {
  SetConsoleOutputCP(CP_UTF8);
  if (argc < 4) return 2;
  HMODULE lib = LoadLibraryA(argv[1]);
  if (!lib) return printf("can't load %s\n", argv[1]), 2;
#define GET(n) if (!(p_##n = (void *)GetProcAddress(lib, #n))) return printf("no %s\n", #n), 2;
  ALL(GET)
  FILE *f = fopen(argv[2], "r");
  char line[512];
  int failed = 0, count = 0;
  while (f && fgets(line, sizeof line, f)) {
    if (*line == '#' || strlen(line) < 5) continue;
    count++;
    failed += !play(argv[3], line, argc > 4 ? argv[4] : "no");
  }
  printf("%d of %d played\n", count - failed, count);
  return failed || !count;
}

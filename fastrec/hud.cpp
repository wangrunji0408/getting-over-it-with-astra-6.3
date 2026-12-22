#include <algorithm>
#include <cairo.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <librsvg/rsvg.h>
#include <vector>
using namespace std;
FILE *f;
void get(void *p, size_t n) {
  if (fread(p, 1, n, f) != n)
    abort();
}
int num() {
  int n;
  get(&n, 4);
  return n;
}
struct Row {
  float x, y, h, k;
};
void color(cairo_t *c, int v, double a = 1) {
  cairo_set_source_rgba(c, (v >> 16) / 255., (v >> 8 & 255) / 255.,
                        (v & 255) / 255., a);
}
void line(cairo_t *c, double x, double y, double u, double v) {
  cairo_move_to(c, x, y);
  cairo_line_to(c, u, v);
}
void stroke(cairo_t *c, int v, double w, double a = 1) {
  color(c, v, a);
  cairo_set_line_width(c, w);
  cairo_stroke(c);
}
void box(cairo_t *c) {
  cairo_new_path(c);
  for (int j = 0; j < 4; j++)
    cairo_arc(c, j == 0 || j == 3 ? 301 : 19, j < 2 ? 301 : 19, 18, j * M_PI_2,
              (j + 1) * M_PI_2);
  cairo_close_path(c);
}
void label(cairo_t *c, double x, const char *t, int v, bool right = false) {
  cairo_text_extents_t e;
  cairo_text_extents(c, t, &e);
  cairo_move_to(c, x - (right ? e.x_advance : 0), 28);
  color(c, v);
  cairo_show_text(c, t);
}
int main(int argc, char **argv) {
  bool solo = argc == 3;
  int scale = solo ? 3 : 1, W = solo ? 960 : 640, H = 320 * scale;
  f = fopen("fastrec/hud.dat", "rb");
  if (!f) {
    perror("fastrec/hud.dat");
    return 1;
  }
  if (argc != 1 && (!solo || atoi(argv[1]) < 0 || atoi(argv[2]) <= 0)) {
    fprintf(stderr, "usage: fastrec/hud [start_seconds duration_seconds]\n");
    return 1;
  }
  vector<Row> z(num());
  get(z.data(), z.size() * sizeof(Row));
  const double S = 6.8;
  auto terrain = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, 2000, 4000);
  auto b = cairo_create(terrain);
  while (int n = num()) {
    vector<float> p(n * 2);
    get(p.data(), n * 8);
    for (int j = 0; j < n; j++)
      cairo_line_to(b, 700 + p[2 * j] * S, 3500 - p[2 * j + 1] * S);
    cairo_close_path(b);
    color(b, 0x395266);
    cairo_fill_preserve(b);
    stroke(b, 0x608197, 1.1);
  }
  cairo_destroy(b);
  auto surface = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, W, H);
  auto c = cairo_create(surface);
  cairo_select_font_face(c, "Arial", CAIRO_FONT_SLANT_NORMAL,
                         CAIRO_FONT_WEIGHT_BOLD);
  cairo_set_font_size(c, 17);
  cairo_set_line_cap(c, CAIRO_LINE_CAP_ROUND);
  cairo_set_line_join(c, CAIRO_LINE_JOIN_ROUND);
  vector<unsigned char> out(W * H * 4);
  cairo_scale(c, scale, scale);
  int offset = solo ? 0 : 320;
  // Union the coverage of overlapping segments instead of blending their caps.
  const int side = 320 * scale;
  auto layer = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, side, side);
  vector<float> intensity(side * side);
  vector<int> touched;
  vector<float> fadeAt(z.size());
  for (size_t age = 0; age < z.size(); age++)
    fadeAt[age] = .16f + .47f * exp(-double(age) / 3840.) +
                  .37f * exp(-double(age) / 690.);
  int start = solo ? atoi(argv[1]) * 60 : 0,
      stop = solo ? start + atoi(argv[2]) * 60 : int(z.size() / 2) + 30;
  for (int frame = start; frame < stop; frame++) {
    // 120 Hz physics, 60 Hz video and 10 Hz decisions.
    int i = min(frame * 2, int(z.size() - 1));
    auto [x, y, h, k] = z[i];
    if (!solo && frame % 6 == 0 && i < int(z.size() - 1)) {
      vector<unsigned char> data(num());
      get(data.data(), data.size());
      auto r = rsvg_handle_new_from_data(data.data(), data.size(), nullptr);
      if (!r)
        abort();
      cairo_save(c);
      cairo_set_operator(c, CAIRO_OPERATOR_CLEAR);
      cairo_rectangle(c, 0, 0, 320, 320);
      cairo_fill(c);
      cairo_restore(c);
      RsvgRectangle rect = {0, 0, 320, 320};
      if (!rsvg_handle_render_document(r, c, &rect, nullptr))
        abort();
      g_object_unref(r);
    }
    cairo_save(c);
    cairo_translate(c, offset, 0);
    cairo_set_operator(c, CAIRO_OPERATOR_CLEAR);
    cairo_rectangle(c, 0, 0, 320, 320);
    cairo_fill(c);
    cairo_set_operator(c, CAIRO_OPERATOR_OVER);
    box(c);
    cairo_clip(c);
    color(c, 0x061622, .89);
    cairo_paint(c);
    for (int j = int(y / 10) - 3; j <= int(y / 10) + 3; j++) {
      double v = 181 + (y - j * 10) * S;
      line(c, 0, v, 320, v);
    }
    stroke(c, 0x9fc9df, 1, .12);
    cairo_set_source_surface(c, terrain, 160 - 700 - x * S, 181 - 3500 + y * S);
    cairo_paint(c);
    cairo_surface_flush(layer);
    auto pixels = (unsigned *)cairo_image_surface_get_data(layer);
    for (int q : touched) {
      pixels[q] = 0;
      intensity[q] = 0;
    }
    touched.clear();
    for (int j = 1; j <= i; j++) {
      double ax = (160 + (z[j - 1].x - x) * S) * scale,
             ay = (181 + (y - z[j - 1].y) * S) * scale;
      if (ax < -7 * scale || ax > side + 7 * scale || ay < 35 * scale ||
          ay > side + 7 * scale)
        continue;
      double dx = (z[j].x - z[j - 1].x) * S * scale,
             dy = (z[j - 1].y - z[j].y) * S * scale;
      double len2 = dx * dx + dy * dy;
      if (len2 < 1e-12 || len2 > 100 * S * S * scale * scale)
        continue;
      double f0 = fadeAt[i - j + 1], df = fadeAt[i - j] - f0;
      double radius = scale * (.64 + 1.18 * (f0 - .16) / .84);
      int x0 = max(0, int(ax + min(dx, 0.) - radius - 1)),
          x1 = min(side - 1, int(ax + max(dx, 0.) + radius + 1));
      int y0 = max(0, int(ay + min(dy, 0.) - radius - 1)),
          y1 = min(side - 1, int(ay + max(dy, 0.) + radius + 1));
      for (int row = y0; row <= y1; row++)
        for (int col = x0; col <= x1; col++) {
          double u = col + .5 - ax, w = row + .5 - ay;
          double t = clamp((u * dx + w * dy) / len2, 0., 1.);
          u -= t * dx;
          w -= t * dy;
          float value =
              clamp(radius + .5 - sqrt(u * u + w * w), 0., 1.) * (f0 + t * df);
          int q = row * side + col;
          if (value <= intensity[q])
            continue;
          if (!intensity[q])
            touched.push_back(q);
          intensity[q] = value;
        }
    }
    for (int q : touched) {
      double a = intensity[q];
      pixels[q] = (unsigned(255 * a) << 24) |
                  (unsigned((32 + 77 * a) * a) << 16) |
                  (unsigned((194 + 61 * a) * a) << 8) | unsigned(220 * a);
    }
    cairo_surface_mark_dirty(layer);
    cairo_save(c);
    cairo_scale(c, 1. / scale, 1. / scale);
    cairo_set_source_surface(c, layer, 0, 0);
    cairo_paint(c);
    cairo_restore(c);
    double u = 160 + (h - x) * S, v = 181 + (y - k) * S,
           t = atan2(k - y, h - x);
    cairo_arc(c, 160, 181, 15, 0, 2 * M_PI);
    color(c, 0xffb135, .26);
    cairo_fill(c);
    line(c, 160, 181, u, v);
    stroke(c, 0xffb83c, 3.5);
    line(c, u - 5 * sin(t), v - 5 * cos(t), u + 5 * sin(t), v + 5 * cos(t));
    stroke(c, 0xfff5cf, 4);
    cairo_arc(c, 160, 181, 7, 0, 2 * M_PI);
    color(c, 0xffad28);
    cairo_fill_preserve(c);
    stroke(c, 0xffffff, 2.5);
    cairo_rectangle(c, 0, 0, 320, 43);
    color(c, 0x091723);
    cairo_fill(c);
    line(c, 17, 28, 26, 15);
    cairo_line_to(c, 31, 22);
    cairo_line_to(c, 35, 17);
    cairo_line_to(c, 43, 28);
    cairo_close_path(c);
    stroke(c, 0x59f5db, 2.2);
    label(c, 54, "MINIMAP", 0xf1f6fc);
    char txt[32];
    snprintf(txt, 32, "↑ %.1f", y);
    label(c, 302, txt, 0x63f9df, true);
    cairo_restore(c);
    cairo_save(c);
    cairo_translate(c, offset, 0);
    box(c);
    stroke(c, 0xc3e3ed, 1.5, .45);
    cairo_restore(c);
    cairo_surface_flush(surface);
    auto p = cairo_image_surface_get_data(surface);
    int fade = clamp((int(z.size() / 2) + 30 - frame) * 255 / 30, 0, 255);
    for (size_t j = 0; j < out.size(); j += 4) {
      int a = p[j + 3];
      out[j + 3] = a * fade / 255;
      for (int m = 0; m < 3; m++)
        out[j + m] =
            a && a < 255 ? min(255, (p[j + m] * 255 + a / 2) / a) : p[j + m];
    }
    if (fwrite(out.data(), 1, out.size(), stdout) != out.size())
      return 1;
  }
}

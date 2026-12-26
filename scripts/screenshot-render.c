// Build as Objective-C on macOS for NSPasteboard; the PNG renderer is plain C.
#include <errno.h>
#include <math.h>
#include <signal.h>
#include <unistd.h>
#include <png.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef __APPLE__
#import <AppKit/AppKit.h>
#endif

// Match png-shadow.sh: the extracted alpha mask is itself opaque, so its shadow
// is a blurred rectangle. A Gaussian rectangle is the product of two 1D curves.
// The previous centered +175 extent placed the content at (87,87).
enum { PAD = 87, EXTRA = 175 };
static double curve(int i, int length) {
    double x = i - PAD + 0.5;
    return .5 * (erf(x / (35 * M_SQRT2)) - erf((x - length) / (35 * M_SQRT2)));
}

static unsigned sample(const unsigned char *p, int bytes) {
    return bytes == 1 ? p[0] : ((unsigned)p[0] << 8) | p[1];
}

static void store(unsigned char *p, int bytes, unsigned value) {
    if (bytes == 2) *p++ = value >> 8;
    *p = value;
}

static void decorate(unsigned char *row, const double *xs, int w, int h, int y, int bytes) {
    const int stride = 4 * bytes, max = bytes == 1 ? 255 : 65535;
    const double radius = fmin(w, h) * .03;
    double dy = fmax(0, radius - fmin(y - PAD + .5, PAD + h - y - .5));
    const double shadow = .35 * curve(y, h);
    for (int x = 0; x < w + EXTRA; x++) {
        unsigned char *p = row + x * stride;
        unsigned char *alpha = p + 3 * bytes;
        if (x < PAD || x >= PAD + w || y < PAD || y >= PAD + h) {
            store(alpha, bytes, (unsigned)(shadow * xs[x] * max + .5));
            continue;
        }
        double dx = fmax(0, radius - fmin(x - PAD + .5, PAD + w - x - .5));
        double coverage = (dx && dy) ? fmin(1, fmax(0, radius + .5 - sqrt(dx*dx + dy*dy))) : 1;
        double a = sample(alpha, bytes) * coverage;
        if (a == max) continue;  // leave opaque pixels byte-for-byte identical
        double out = a + (max - a) * shadow * xs[x];
        for (int c = 0; c < 3; c++, p += bytes)
            store(p, bytes, out ? (unsigned)(sample(p, bytes) * a / out + .5) : 0);
        store(alpha, bytes, (unsigned)(out + .5));
    }
}

static int render(FILE *src, FILE *dst) {
    png_structp in = png_create_read_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    png_structp out = png_create_write_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    if (!in || !out) return 1;
    png_infop meta = png_create_info_struct(in);
    if (!meta) return 1;
    if (setjmp(png_jmpbuf(in))) return 1;
    if (setjmp(png_jmpbuf(out))) return 1;
    png_init_io(in, src);
    png_set_user_limits(in, 65535, 65535);
    png_read_info(in, meta);
    int w = png_get_image_width(in, meta), h = png_get_image_height(in, meta);
    int depth = png_get_bit_depth(in, meta), type = png_get_color_type(in, meta);
    if ((type != PNG_COLOR_TYPE_RGB && type != PNG_COLOR_TYPE_RGBA) ||
        png_get_interlace_type(in, meta) != PNG_INTERLACE_NONE) return 2;
    if (png_get_valid(in, meta, PNG_INFO_tRNS)) png_set_tRNS_to_alpha(in);
    else if (type == PNG_COLOR_TYPE_RGB) png_set_add_alpha(in, 65535, PNG_FILLER_AFTER);
    png_read_update_info(in, meta);
    int bytes = depth / 8, stride = bytes * 4;
    if (png_get_rowbytes(in, meta) != (size_t)w * stride) return 1;
    unsigned char *row = calloc(w + EXTRA, stride);
    double *xs = malloc((w + EXTRA) * sizeof(double));
    if (!row || !xs) return 1;
    for (int x = 0; x < w + EXTRA; x++) xs[x] = curve(x, w);
    // Reuse PNG metadata including iCCP, sRGB, gAMA and pHYs. No resampling,
    // color conversion, palette quantization or round trip through NSImage.
    png_init_io(out, dst);
    png_set_IHDR(out, meta, w + EXTRA, h + EXTRA, depth, PNG_COLOR_TYPE_RGBA,
                 PNG_INTERLACE_NONE, PNG_COMPRESSION_TYPE_DEFAULT, PNG_FILTER_TYPE_DEFAULT);
    png_set_compression_level(out, 1);
    png_set_filter(out, PNG_FILTER_TYPE_BASE, PNG_FILTER_SUB);
    png_write_info(out, meta);
    for (int y = 0; y < h + EXTRA; y++) {
        if (y >= PAD && y < PAD + h) png_read_row(in, row + PAD * stride, NULL);
        else if (y == PAD + h) memset(row, 0, (w + EXTRA) * stride);
        decorate(row, xs, w, h, y, bytes);
        png_write_row(out, row);
    }
    png_read_end(in, NULL);
    png_write_end(out, NULL);
    png_destroy_write_struct(&out, NULL);
    png_destroy_read_struct(&in, &meta, NULL);
    free(row);
    free(xs);
    return 0;
}

// `open -W` may outlive Flameshot's PNG output. Only start processing once the
// complete IEND chunk (including CRC) is on disk; never guess based on file size.
static int wait_for_png(const char *path, const char *pid_string) {
    char *end;
    long pid = strtol(pid_string, &end, 10);
    if (*end || pid <= 1 || pid > INT32_MAX) return 1;
    const unsigned char iend[] = {0, 0, 0, 0, 'I', 'E', 'N', 'D', 174, 66, 96, 130};
    unsigned char tail[sizeof(iend)];
    while (getppid() != 1 && kill((pid_t)pid, 0) == 0) {
        FILE *file = fopen(path, "rb");
        if (file) {
            int ready = !fseek(file, -(long)sizeof(iend), SEEK_END) &&
                        fread(tail, 1, sizeof(tail), file) == sizeof(tail) &&
                        !memcmp(tail, iend, sizeof(tail));
            fclose(file);
            if (ready) return 0;
        } else if (errno != ENOENT) return 1;
        usleep(20000);
    }
    return 1; // Caller reaps the launcher and handles cancellation or errors.
}

int main(int argc, char **argv) {
    if (argc == 4 && !strcmp(argv[1], "--wait")) return wait_for_png(argv[2], argv[3]);
#ifdef __APPLE__
    if (argc == 3 && !strcmp(argv[1], "--copy")) {
        @autoreleasepool {
            NSData *png = [NSData dataWithContentsOfFile:[NSString stringWithUTF8String:argv[2]]];
            if (!png.length) return 1;
            NSPasteboard *board = [NSPasteboard generalPasteboard];
            [board clearContents];
            return [board setData:png forType:NSPasteboardTypePNG] ? 0 : 1;
        }
    }
#endif
    if (argc != 3) return 1;
    FILE *src = fopen(argv[1], "rb");
    if (!src) return 1;
    FILE *dst = fopen(argv[2], "wb");
    if (!dst) return 1;
    int rc = render(src, dst);
    if (fclose(dst)) rc = 1;
    fclose(src);
    return rc;
}

// The part of the C library that Doom uses. There are no files except the game's data, which is
// already in memory, so Doom can't save games or settings. There is no clock either: time is in
// platform.c.

#include "libc.h"

#include <ctype.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>

int write(int file, const void *bytes, unsigned length);

int errno;

// ---- Memory

// Memory is given out from the end of the stack up to the game's data, and never taken back. Doom
// asks for little, since it has its own allocator inside one large block. RAM starts zeroed.

extern char stack_top[];
static uintptr_t next_free = (uintptr_t)stack_top;
static uintptr_t memory_end;

void set_memory_end(const void *end) { memory_end = (uintptr_t)end; }

void *malloc(size_t size) {
  // The size is kept in front of each block, for realloc.
  if (next_free > memory_end || size > memory_end - next_free) return NULL;
  size_t whole = (size + 31) / 16 * 16;
  if (whole > memory_end - next_free) return NULL;
  size_t *block = (size_t *)next_free;
  next_free += whole;
  *block = size;
  return (char *)block + 16;
}

void *calloc(size_t count, size_t size) {
  if (size != 0 && count > SIZE_MAX / size) return NULL;
  return malloc(count * size);
}

void *realloc(void *old, size_t size) {
  void *fresh = malloc(size);
  if (old != NULL && fresh != NULL) {
    size_t old_size = *(size_t *)((char *)old - 16);
    memcpy(fresh, old, old_size < size ? old_size : size);
  }
  return fresh;
}

void free(void *memory) { (void)memory; }

void *memcpy(void *restrict to, const void *restrict from, size_t count) {
  char *out = to;
  const char *in = from;
  // The machine loads and stores words at any address.
  for (; count >= 4; count -= 4, out += 4, in += 4) {
    uint32_t word;
    __asm__("lw %0, 0(%1)" : "=r"(word) : "r"(in) : "memory");
    __asm__("sw %0, 0(%1)" : : "r"(word), "r"(out) : "memory");
  }
  while (count-- > 0) *out++ = *in++;
  return to;
}

void *memmove(void *to, const void *from, size_t count) {
  char *out = to;
  const char *in = from;
  if ((uintptr_t)out <= (uintptr_t)in) {
    while (count-- > 0) *out++ = *in++;
  } else {
    while (count-- > 0) out[count] = in[count];
  }
  return to;
}

void *memset(void *to, int byte, size_t count) {
  char *out = to;
  uint32_t word = (unsigned char)byte * 0x01010101u;
  for (; count >= 4; count -= 4, out += 4)
    __asm__("sw %0, 0(%1)" : : "r"(word), "r"(out) : "memory");
  while (count-- > 0) *out++ = (char)byte;
  return to;
}

int memcmp(const void *a, const void *b, size_t count) {
  const unsigned char *left = a, *right = b;
  for (; count > 0; count--, left++, right++)
    if (*left != *right) return *left - *right;
  return 0;
}

// ---- Text

int isspace(int byte) { return byte == ' ' || ('\t' <= byte && byte <= '\r'); }
int isdigit(int byte) { return '0' <= byte && byte <= '9'; }
int isprint(int byte) { return ' ' <= byte && byte <= '~'; }
int toupper(int byte) { return 'a' <= byte && byte <= 'z' ? byte - 32 : byte; }
int tolower(int byte) { return 'A' <= byte && byte <= 'Z' ? byte + 32 : byte; }

size_t strlen(const char *text) {
  const char *end = text;
  while (*end != 0) end++;
  return (size_t)(end - text);
}

static int compare(const char *a, const char *b, size_t count, int any_case) {
  for (; count > 0; count--, a++, b++) {
    int left = (unsigned char)*a, right = (unsigned char)*b;
    if (any_case) left = tolower(left), right = tolower(right);
    if (left != right) return left - right;
    if (left == 0) return 0;
  }
  return 0;
}

int strcmp(const char *a, const char *b) { return compare(a, b, SIZE_MAX, 0); }
int strncmp(const char *a, const char *b, size_t count) { return compare(a, b, count, 0); }
int strcasecmp(const char *a, const char *b) { return compare(a, b, SIZE_MAX, 1); }
int strncasecmp(const char *a, const char *b, size_t count) { return compare(a, b, count, 1); }

char *strcpy(char *restrict to, const char *restrict from) {
  memcpy(to, from, strlen(from) + 1);
  return to;
}

char *strncpy(char *restrict to, const char *restrict from, size_t count) {
  size_t i = 0;
  for (; i < count && from[i] != 0; i++) to[i] = from[i];
  for (; i < count; i++) to[i] = 0;
  return to;
}

char *strcat(char *restrict to, const char *restrict from) {
  strcpy(to + strlen(to), from);
  return to;
}

char *strchr(const char *text, int byte) {
  for (;; text++) {
    if (*text == (char)byte) return (char *)text;
    if (*text == 0) return NULL;
  }
}

char *strrchr(const char *text, int byte) {
  const char *found = NULL;
  for (;; text++) {
    if (*text == (char)byte) found = text;
    if (*text == 0) return (char *)found;
  }
}

char *strstr(const char *text, const char *part) {
  size_t length = strlen(part);
  for (;; text++) {
    if (strncmp(text, part, length) == 0) return (char *)text;
    if (*text == 0) return NULL;
  }
}

char *strdup(const char *text) {
  size_t size = strlen(text) + 1;
  char *copy = malloc(size);
  return copy == NULL ? NULL : memcpy(copy, text, size);
}

// ---- Numbers

int abs(int value) { return value < 0 ? -value : value; }

// Reads a number in a base, or in the base that its prefix says if `base` is 0. Gives the end of
// it, or NULL if there is none.
static const char *read_number(const char *text, int base, int *result) {
  while (isspace(*text)) text++;
  int negative = *text == '-';
  if (*text == '-' || *text == '+') text++;
  int has_prefix = text[0] == '0' && tolower(text[1]) == 'x';
  if (base == 0) base = has_prefix ? 16 : text[0] == '0' ? 8 : 10;
  if (base == 16 && has_prefix) text += 2;

  const char *start = text;
  unsigned value = 0;
  for (;; text++) {
    int byte = tolower((unsigned char)*text);
    int digit = isdigit(byte) ? byte - '0' : 'a' <= byte && byte <= 'f' ? byte - 'a' + 10 : 99;
    if (digit >= base) break;
    value = value * (unsigned)base + (unsigned)digit;
  }
  if (text == start) return NULL;
  *result = (int)(negative ? -value : value);
  return text;
}

int atoi(const char *text) {
  int value = 0;
  read_number(text, 10, &value);
  return value;
}

// Doom only reads fractions from its settings file, which never exists here.
double atof(const char *text) { return atoi(text); }

int sscanf(const char *text, const char *format, ...) {
  va_list values;
  va_start(values, format);
  int count = 0;
  for (; *format != 0; format++) {
    if (isspace(*format)) {
      while (isspace(*text)) text++;
    } else if (*format == '%') {
      format++;
      // Doom uses no others.
      int base = *format == 'd' ? 10 : *format == 'i' ? 0 : *format == 'x' ? 16 : 8;
      text = read_number(text, base, va_arg(values, int *));
      if (text == NULL) break;
      count++;
    } else if (*text++ != *format) {
      break;
    }
  }
  va_end(values);
  return count;
}

// ---- Printing

// Where text goes: to memory, as far as it fits, or to a file through a small buffer.
struct output {
  char *text;
  size_t size;
  size_t length;  // of all the text, even what did not fit
  int file;       // 0 for none
};

static void put(struct output *out, char byte) {
  if (out->file != 0) {
    size_t at = out->length % out->size;
    out->text[at] = byte;
    if (at + 1 == out->size) write(out->file, out->text, (unsigned)out->size);
  } else if (out->length + 1 < out->size) {
    out->text[out->length] = byte;
  }
  out->length++;
}

static void put_padded(struct output *out, const char *text, int length, int width, int left) {
  for (int i = length; !left && i < width; i++) put(out, ' ');
  for (int i = 0; i < length; i++) put(out, text[i]);
  for (int i = length; left && i < width; i++) put(out, ' ');
}

static void put_number(struct output *out, unsigned value, unsigned base, int negative,
                       int digits, int width, int left) {
  char text[80];
  int at = sizeof text;
  if (digits > 64) digits = 64;
  for (; value != 0 || digits > 0; digits--) {
    text[--at] = "0123456789abcdef"[value % base];
    value /= base;
  }
  if (negative) text[--at] = '-';
  put_padded(out, text + at, (int)sizeof text - at, width, left);
}

static void print(struct output *out, const char *format, va_list values) {
  for (; *format != 0; format++) {
    if (*format != '%') {
      put(out, *format);
      continue;
    }
    format++;
    int left = 0, zeros = 0, width = 0, precision = -1;
    for (;; format++) {
      if (*format == '-') left = 1;
      else if (*format == '0') zeros = 1;
      else break;
    }
    for (; isdigit(*format); format++) width = width * 10 + *format - '0';
    if (*format == '.') {
      precision = 0;
      for (format++; isdigit(*format); format++) precision = precision * 10 + *format - '0';
    }
    // A long is as long as an int here.
    while (*format == 'l') format++;

    int negative = 0;
    unsigned base = 16;
    switch (*format) {
      case 's': {
        const char *text = va_arg(values, const char *);
        if (text == NULL) text = "(null)";
        int length = 0;
        while (length != precision && text[length] != 0) length++;
        put_padded(out, text, length, width, left);
        break;
      }
      case 'c': {
        char byte = (char)va_arg(values, int);
        put_padded(out, &byte, 1, width, left);
        break;
      }
      case 'f':
        // Only the settings file has fractions, and it is never written.
        put_number(out, (unsigned)va_arg(values, double), 10, 0, 1, width, left);
        break;
      case 'd': case 'i': case 'u': case 'x': case 'X': case 'p': {
        unsigned value = va_arg(values, unsigned);
        if (*format == 'd' || *format == 'i') {
          negative = (int)value < 0;
          if (negative) value = -value;
        }
        if (*format == 'd' || *format == 'i' || *format == 'u') base = 10;
        int digits = precision >= 0 ? precision : zeros && !left ? width - negative : 1;
        put_number(out, value, base, negative, digits < 1 && precision < 0 ? 1 : digits, width, left);
        break;
      }
      case 0:
        return;
      default:
        put(out, *format);
    }
  }
}

int vsnprintf(char *text, size_t size, const char *format, va_list values) {
  struct output out = {text, size, 0, 0};
  print(&out, format, values);
  if (size > 0) text[out.length < size ? out.length : size - 1] = 0;
  return (int)out.length;
}

int snprintf(char *text, size_t size, const char *format, ...) {
  va_list values;
  va_start(values, format);
  int length = vsnprintf(text, size, format, values);
  va_end(values);
  return length;
}

// ---- Files

struct file {
  int number;
};

static FILE files[] = {{1}, {2}, {3}};
FILE *const stdout = &files[0], *const stderr = &files[1];

static const char *data_path;

void set_data_path(const char *path) { data_path = path; }

// Doom opens the game's data here only to see whether it exists. It reads it through
// `stdc_wad_file` in platform.c.
FILE *fopen(const char *path, const char *mode) {
  if (mode[0] == 'r' && strcmp(path, data_path) == 0) return &files[2];
  errno = ENOENT;
  return NULL;
}

int fclose(FILE *file) { return (void)file, 0; }
int fflush(FILE *file) { return (void)file, 0; }
int feof(FILE *file) { return (void)file, 1; }
int fileno(FILE *file) { return file->number; }
int fseek(FILE *file, long offset, int origin) { return (void)file, (void)offset, (void)origin, -1; }
long ftell(FILE *file) { return (void)file, -1; }
int fscanf(FILE *file, const char *format, ...) { return (void)file, (void)format, EOF; }

size_t fread(void *to, size_t size, size_t count, FILE *file) {
  return (void)to, (void)size, (void)count, (void)file, 0;
}

size_t fwrite(const void *from, size_t size, size_t count, FILE *file) {
  if (file->number > 2) return 0;
  write(file->number, from, size * count);
  return count;
}

int vfprintf(FILE *file, const char *format, va_list values) {
  if (file->number > 2) return -1;
  char buffer[128];
  struct output out = {buffer, sizeof buffer, 0, file->number};
  print(&out, format, values);
  write(file->number, buffer, out.length % sizeof buffer);
  return (int)out.length;
}

int fprintf(FILE *file, const char *format, ...) {
  va_list values;
  va_start(values, format);
  int length = vfprintf(file, format, values);
  va_end(values);
  return length;
}

int printf(const char *format, ...) {
  va_list values;
  va_start(values, format);
  int length = vfprintf(stdout, format, values);
  va_end(values);
  return length;
}

int fputc(int byte, FILE *file) {
  char one = (char)byte;
  return fwrite(&one, 1, 1, file) == 1 ? (unsigned char)one : EOF;
}
int putc(int byte, FILE *file) { return fputc(byte, file); }
int putchar(int byte) { return fputc(byte, stdout); }
int fputs(const char *text, FILE *file) { return fwrite(text, 1, strlen(text), file) > 0 ? 0 : EOF; }
int puts(const char *text) { return printf("%s\n", text); }

int remove(const char *path) { return (void)path, -1; }
int rename(const char *from, const char *to) { return (void)from, (void)to, -1; }
int mkdir(const char *path, int mode) { return (void)path, (void)mode, -1; }

// ---- The system

_Noreturn void exit(int code) {
  register int a0 __asm__("a0") = code;
  register int a7 __asm__("a7") = 93;
  __asm__ volatile("ecall" : : "r"(a0), "r"(a7));
  __builtin_unreachable();
}

_Noreturn void abort(void) { exit(134); }
char *getenv(const char *name) { return (void)name, NULL; }
int system(const char *command) { return (void)command, -1; }
int isatty(int file) { return (void)file, 1; }

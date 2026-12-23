#pragma once
#include <stddef.h>

void *malloc(size_t size);
void *calloc(size_t count, size_t size);
void *realloc(void *old, size_t size);
void free(void *memory);
_Noreturn void exit(int code);
_Noreturn void abort(void);
int abs(int value);
int atoi(const char *text);
double atof(const char *text);
char *getenv(const char *name);
int system(const char *command);

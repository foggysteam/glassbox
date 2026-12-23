// What platform.c tells the C library before Doom starts

#pragma once

// The address that malloc's memory ends at
void set_memory_end(const void *end);

// The name that Doom knows its data by
void set_data_path(const char *path);

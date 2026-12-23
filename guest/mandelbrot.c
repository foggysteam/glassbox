// Draws the Mandelbrot set in text, using only 32-bit integers: numbers are in units of 1/4096.

int write(int file, const void *bytes, unsigned length);

#define ONE 4096
#define WIDTH 76
#define HEIGHT 28
#define LIMIT 2000

int main(void) {
  static const char shades[] = " .:-=+*%#";
  for (int row = 0; row < HEIGHT; row++) {
    char line[WIDTH + 1];
    for (int column = 0; column < WIDTH; column++) {
      int cx = column * 3 * ONE / WIDTH - 2 * ONE - ONE / 8;
      int cy = row * 5 * ONE / (2 * HEIGHT) - 5 * ONE / 4;
      int x = 0, y = 0, steps = 0;
      while (steps < LIMIT && x * x + y * y < 4 * ONE * ONE) {
        int next = (x * x - y * y) / ONE + cx;
        y = 2 * x * y / ONE + cy;
        x = next;
        steps++;
      }
      line[column] = steps == LIMIT ? '@' : shades[steps < 32 ? steps / 4 : 8];
    }
    line[WIDTH] = '\n';
    write(1, line, sizeof line);
  }
  return 0;
}

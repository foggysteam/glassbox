// Breakout. Each frame, it draws a picture and hands it to `show`, which gives back the keys that
// are down. Positions are in units of 1/256 of a pixel.

unsigned show(const unsigned *pixels, unsigned width, unsigned height, unsigned rate);

#define WIDTH 160
#define HEIGHT 120
#define UNIT 256

#define LEFT 1
#define RIGHT 2
#define LAUNCH 4

#define ROWS 5
#define COLUMNS 10
#define BRICK_WIDTH 16
#define BRICK_HEIGHT 6
#define BRICKS_TOP 16

#define PADDLE_WIDTH 26
#define PADDLE_TOP 110
#define BALL 3

// The lowest byte is red, then green, blue and opacity.
#define COLOR(red, green, blue) (0xff000000u | (blue) << 16 | (green) << 8 | (red))

static unsigned pixels[WIDTH * HEIGHT];
static char bricks[ROWS][COLUMNS];

static const unsigned brick_colors[ROWS] = {
    COLOR(239, 83, 80), COLOR(255, 152, 60), COLOR(250, 208, 70),
    COLOR(102, 200, 110), COLOR(80, 150, 240),
};

// Each digit is five rows of three pixels, from the highest bit down.
static const unsigned short digits[10] = {
    0x7b6f, 0x2c97, 0x73e7, 0x73cf, 0x5bc9, 0x79cf, 0x79ef, 0x7249, 0x7bef, 0x7bcf,
};

static void rectangle(int left, int top, int width, int height, unsigned color) {
  for (int y = top; y < top + height; y++)
    for (int x = left; x < left + width; x++)
      if (0 <= x && x < WIDTH && 0 <= y && y < HEIGHT) pixels[y * WIDTH + x] = color;
}

static void number(int right, int top, int value) {
  do {
    unsigned shape = digits[value % 10];
    right -= 4;
    for (int i = 0; i < 15; i++)
      if (shape >> (14 - i) & 1) rectangle(right + i % 3, top + i / 3, 1, 1, COLOR(220, 225, 235));
    value /= 10;
  } while (value > 0);
}

static void fill_bricks(void) {
  for (int row = 0; row < ROWS; row++)
    for (int column = 0; column < COLUMNS; column++) bricks[row][column] = 1;
}

// Breaks the brick at this pixel, and says whether there was one.
static int hit(int x, int y) {
  if (x < 0 || x >= WIDTH || y < BRICKS_TOP) return 0;
  int row = (y - BRICKS_TOP) / BRICK_HEIGHT;
  if (row >= ROWS || !bricks[row][x / BRICK_WIDTH]) return 0;
  bricks[row][x / BRICK_WIDTH] = 0;
  return 1;
}

// Breaks what the ball's corners touch, and gives how many bricks that was.
static int hit_all(int x, int y) {
  int far = BALL - 1;
  return hit(x, y) + hit(x + far, y) + hit(x, y + far) + hit(x + far, y + far);
}

int main(void) {
  int paddle = (WIDTH - PADDLE_WIDTH) / 2 * UNIT;
  int x = 0, y = 0, dx = 0, dy = 0;
  int score = 0, lives = 3, level = 1, left = ROWS * COLUMNS;
  int launched = 0;
  unsigned keys = 0, before = 0;
  fill_bricks();

  while (1) {
    if (keys & LEFT) paddle -= 3 * UNIT;
    if (keys & RIGHT) paddle += 3 * UNIT;
    if (paddle < 0) paddle = 0;
    if (paddle > (WIDTH - PADDLE_WIDTH) * UNIT) paddle = (WIDTH - PADDLE_WIDTH) * UNIT;

    int pressed = (keys & ~before & LAUNCH) != 0;
    before = keys;
    if (pressed && lives == 0) {
      score = 0;
      lives = 3;
      level = 1;
      left = ROWS * COLUMNS;
      fill_bricks();
    } else if (pressed && !launched) {
      launched = 1;
      dx = 90;
      dy = -200;
    }

    if (!launched) {
      x = paddle + (PADDLE_WIDTH - BALL) / 2 * UNIT;
      y = (PADDLE_TOP - BALL) * UNIT;
    }
    // Each step is less than a pixel, so the ball can't jump over anything.
    for (int step = 0; launched && step < 1 + level; step++) {
      x += dx;
      int broken = x < 0 ? 0 : hit_all(x / UNIT, y / UNIT);
      if (x < 0 || x > (WIDTH - BALL) * UNIT || broken) {
        x -= dx;
        dx = -dx;
      }
      y += dy;
      int more = y < 0 ? 0 : hit_all(x / UNIT, y / UNIT);
      if (y < 0 || more) {
        y -= dy;
        dy = -dy;
      }
      score += 10 * (broken + more);
      left -= broken + more;

      int bottom = y / UNIT + BALL;
      int offset = (x - paddle) / UNIT + BALL / 2;
      if (dy > 0 && bottom >= PADDLE_TOP && bottom < PADDLE_TOP + 4 && offset >= -1 &&
          offset <= PADDLE_WIDTH) {
        // The further from the middle it lands, the more it goes sideways.
        dy = -dy;
        dx = (offset - PADDLE_WIDTH / 2) * 16;
      }
      if (y / UNIT >= HEIGHT) {
        launched = 0;
        lives--;
      }
      if (left == 0) {
        launched = 0;
        if (level < 4) level++;
        left = ROWS * COLUMNS;
        fill_bricks();
      }
    }

    rectangle(0, 0, WIDTH, HEIGHT, COLOR(16, 19, 28));
    for (int row = 0; row < ROWS; row++)
      for (int column = 0; column < COLUMNS; column++)
        if (bricks[row][column])
          rectangle(column * BRICK_WIDTH, BRICKS_TOP + row * BRICK_HEIGHT, BRICK_WIDTH - 1,
                    BRICK_HEIGHT - 1, brick_colors[row]);
    rectangle(paddle / UNIT, PADDLE_TOP, PADDLE_WIDTH, 4, COLOR(200, 208, 225));
    if (lives > 0) rectangle(x / UNIT, y / UNIT, BALL, BALL, COLOR(255, 255, 255));
    for (int i = 0; i < lives; i++) rectangle(4 + i * 6, 5, 4, 3, COLOR(239, 83, 80));
    number(WIDTH - 3, 4, score);

    keys = show(pixels, WIDTH, HEIGHT, 60);
  }
}

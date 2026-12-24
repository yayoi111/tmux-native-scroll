/* Record any input passed to the simulated fullscreen app. */
#include <stdio.h>
#include <unistd.h>
#include <termios.h>

int main(void) {
    struct termios tty;
    tcgetattr(0, &tty);
    cfmakeraw(&tty);
    tcsetattr(0, TCSANOW, &tty);
    printf("\033[?1049h\033[?1002h\033[?1006h\033[HVisible text\033[21;1H› Draft stays here");
    fflush(stdout);
    char buf[256];
    ssize_t n;
    while ((n = read(0, buf, sizeof(buf))) > 0) {
        FILE *f = fopen("received", "ab");
        if (!f) return 1;
        fwrite(buf, 1, n, f);
        fclose(f);
    }
    return 0;
}

/* Two small programs that the tests of GNU sed use. With the name of a locale, prints how many
   bytes a character can have there. Without one, prints what mbrtowc says about each byte of the
   input. */
#include <locale.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

int main(int argc, char **argv)
{
    int c, some = 0;
    if (!setlocale(LC_ALL, argc > 1 ? argv[1] : "")) return 1;
    if (argc > 1) return printf("%d\n", (int) MB_CUR_MAX) < 0;
    while ((c = getchar()) != EOF) {
        wchar_t wide;
        char byte = (char) c;
        printf(some ? ",%d" : "%d", (int) mbrtowc(&wide, &byte, 1, NULL));
        some = 1;
    }
    putchar('\n');
    return !some;
}

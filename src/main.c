#include <stdio.h>
FILE *plan;
extern FILE *yyin;
extern int yyparse(void);
int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "Usage: dataclean-parser <script.dc> <plan.json>\n"); return 2; }
    yyin = fopen(argv[1], "rb");
    if (!yyin) { perror(argv[1]); return 2; }
    plan = fopen(argv[2], "wb");
    if (!plan) { perror(argv[2]); fclose(yyin); return 2; }
    fputs("[\n", plan);
    int result = yyparse();
    fputs("\n]\n", plan);
    fclose(yyin);
    if (fclose(plan) || result) return 1;
    return 0;
}

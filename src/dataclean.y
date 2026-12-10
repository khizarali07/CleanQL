%{
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
extern int yylex(void);
extern int yylineno;
extern FILE *yyin;
extern FILE *plan;
void yyerror(const char *message);
static int plan_first = 1;
static void json(const char *value) {
    fputc('"', plan);
    for (; *value; value++) {
        if (*value == '"' || *value == '\\') fputc('\\', plan);
        if (*value == '\n') { fputs("\\n", plan); continue; }
        if (*value == '\r') { fputs("\\r", plan); continue; }
        if (*value == '\t') { fputs("\\t", plan); continue; }
        fputc(*value, plan);
    }
    fputc('"', plan);
}
static void command(const char *kind, const char *a, const char *op, const char *b) {
    if (!plan_first) fputs(",\n", plan);
    plan_first = 0;
    fputs("  {\"kind\":", plan); json(kind);
    if (a) { fputs(",\"a\":", plan); json(a); }
    if (op) { fputs(",\"op\":", plan); json(op); }
    if (b) { fputs(",\"b\":", plan); json(b); }
    fputc('}', plan);
}
static void filter_command(char *column, char *op, double number) {
    if (!isfinite(number)) {
        fputs("Filter threshold must be a finite number.\n", stderr);
        exit(1);
    }
    if (!plan_first) fputs(",\n", plan);
    plan_first = 0;
    fputs("  {\"kind\":\"filter\",\"a\":", plan); json(column);
    fputs(",\"op\":", plan); json(op);
    fprintf(plan, ",\"b\":%.17g}", number);
}
static void export_command(const char *path, const char *rejects) {
    if (!plan_first) fputs(",\n", plan);
    plan_first = 0;
    fputs("  {\"kind\":\"export\",\"a\":", plan); json(path);
    if (rejects) { fputs(",\"rejects\":", plan); json(rejects); }
    fputc('}', plan);
}
%}
%define parse.error verbose
%union { char *text; double number; }
%token LOAD REMOVE NULLS IN FILTER WHERE RENAME VALIDATE AS TO EXPORT REJECTS
%token TYPE_INTEGER TYPE_DECIMAL
%token <text> STRING IDENT OP
%token <number> NUMBER
%type <text> value
%start program
%%
program: statements ;
statements: statement | statements statement ;
statement:
    LOAD STRING ';' { command("load", $2, NULL, NULL); free($2); }
  | REMOVE NULLS IN value ';' { command("remove_nulls", $4, NULL, NULL); free($4); }
  | FILTER WHERE value OP NUMBER ';' { filter_command($3, $4, $5); free($3); free($4); }
  | RENAME value TO value ';' { command("rename", $2, NULL, $4); free($2); free($4); }
  | VALIDATE value AS TYPE_INTEGER ';' { command("validate", $2, NULL, "INTEGER"); free($2); }
  | VALIDATE value AS TYPE_DECIMAL ';' { command("validate", $2, NULL, "DECIMAL"); free($2); }
  | EXPORT TO STRING REJECTS TO STRING ';' { export_command($3, $6); free($3); free($6); }
  | EXPORT TO STRING ';' { export_command($3, NULL); free($3); }
  ;
value: STRING { $$ = $1; } | IDENT { $$ = $1; } ;
%%
void yyerror(const char *message) { fprintf(stderr, "Syntax error at line %d: %s\n", yylineno, message); }

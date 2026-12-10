%{
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "dataclean.tab.h"
void yyerror(const char *message);
%}
%option noyywrap yylineno nounput noinput
WS [ \t\r\n]+
ID [A-Za-z_][A-Za-z0-9_]*
NUM -?([0-9]+(\.[0-9]+)?|\.[0-9]+)
%%
"LOAD" return LOAD;
"REMOVE" return REMOVE;
"NULLS" return NULLS;
"IN" return IN;
"FILTER" return FILTER;
"WHERE" return WHERE;
"RENAME" return RENAME;
"VALIDATE" return VALIDATE;
"AS" return AS;
"INTEGER" return TYPE_INTEGER;
"DECIMAL" return TYPE_DECIMAL;
"TO" return TO;
"EXPORT" return EXPORT;
"REJECTS" return REJECTS;
">="|"<="|"=="|"!="|">"|"<" { yylval.text = _strdup(yytext); return OP; }
\"([^\"\\\n]|\\[\"\\nrt])*\" {
    size_t n = (size_t)yyleng - 2; char *s = (char *)malloc(n + 1);
    if (!s) exit(2);
    size_t j = 0;
    for (size_t i = 1; i < (size_t)yyleng - 1; i++) {
        if (yytext[i] != '\\') { s[j++] = yytext[i]; continue; }
        switch (yytext[++i]) {
            case 'n': s[j++] = '\n'; break;
            case 'r': s[j++] = '\r'; break;
            case 't': s[j++] = '\t'; break;
            case '"': s[j++] = '"'; break;
            case '\\': s[j++] = '\\'; break;
        }
    }
    s[j] = 0; yylval.text = s; return STRING;
}
\\. { fprintf(stderr, "Lexical error at line %d: unsupported string escape\n", yylineno); exit(1); }
{NUM} { yylval.number = atof(yytext); return NUMBER; }
{ID} { yylval.text = _strdup(yytext); return IDENT; }
"#"[^\r\n]* ;
{WS} ;
";" return ';';
\"([^\"\\\n]|\\.)* { fprintf(stderr, "Lexical error at line %d: unterminated string\n", yylineno); exit(1); }
. { fprintf(stderr, "Lexical error at line %d: unexpected character '%s'\n", yylineno, yytext); exit(1); }
%%

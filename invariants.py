#!/usr/bin/env python3
"""Lists what a tree must satisfy to have a text. Rattle's type for trees allows each tree here, and none comes back."""
import argparse, sys
import roundtrip
from trees import ACCESS, EV, LIFE, PX, U8, X, ast_some, c, declared, kind, many, mods, named, num, path, predicates_, q, some, src

def match(pat): return c('let_statement', pat, 'Ast.none', ast_some(X), 'Ast.none')
def ev(e): return c('evaluate', e, 'true')
def function(abi='None', parameters='Ast.nil', clauses='Ast.nil', **k):
    return declared(c('function_item', abi, q('f'), 'Ast.nil', parameters, 'Ast.none', 'Ast.nil', clauses, some(src('{ }'))), mods=mods(**k))
def implements(polarity): return declared(c('impl_item', 'Ast.nil', some(kind(polarity)), ast_some(path('Tr')), U8, 'None', 'Ast.nil', 'Ast.nil'))
WHERE = many(predicates_()[0])
PAIR = c('tuple_pattern', many(PX, PX))

INVARIANTS = [
    ('A name is an identifier, and no keyword', 'statement', ev(named('where'))),
    ('A path has a segment', 'statement', ev(c('named', c('plain_path', 'Ast.nil')))),
    ('An or pattern has a choice', 'statement', match(c('or_pattern', 'Ast.nil'))),
    ('A binding has a `ref`, a `mut` or a `pin`', 'statement', match(c('binding', 'false', ACCESS[0], q('x')))),
    ("A literal's token is a literal", 'statement', ev(num('+'))),
    ("A unary expression's operator is `-`, `!` or `*`", 'statement', ev(c('unary', kind('+'), X))),
    ("A binary expression's operator is binary", 'statement', ev(c('binary', X, kind('!'), X))),
    ("An impl's polarity is `!`", 'item', implements('+')),
    ("A label starts with a `'`", 'statement', ev(c('loop', some(q('a')), many(EV)))),
    ('A constant argument is a literal, its negation or a block', 'statement',
     ev(c('named', path('f', c('const_argument', c('binary', num(), kind('+'), num())))))),
    ("A range pattern's ends are literals or paths", 'statement', match(c('range_pattern', ast_some(PAIR), 'false', 'Ast.none'))),
    ('What is `async` in an `async` closure is a closure', 'statement', ev(c('async_closure', X))),
    ('An `else` has a block or an `if`', 'statement', ev(c('if_else', X, many(EV), ast_some(X)))),
    ("A `break`'s value doesn't start with a label", 'statement', ev(c('break', 'None', ast_some(c('labeled', LIFE[1], many(EV)))))),
    ("A macro's arguments are in brackets", 'statement', ev(c('macro', path('m'), src('1')))),
    ("A clause's keyword is one of nine", 'item', function(clauses=many(c('contract_clause', q('unless'), 'false', 'None', q('{ 1 }'))))),
    ("A receiver's name is `self`", 'item', function(parameters=many(c('receiver', LIFE[1], ACCESS[0], q('this'))))),
    ('An attribute has a value or arguments', 'item',
     declared(c('inner_attribute', c('attribute_named', 'true', q('cfg'), ast_some(X), many(X))))),
    ('An ABI is a string', 'item', function(abi=some(q('C')))),
    ("A `safe` or `asm` function isn't `const`", 'item', function(is_const='true', word=some(q('safe')))),
    ("An alias with no `=` has no later predicates", 'item', declared(c('type_alias', q('A'), 'Ast.nil', 'Ast.nil', WHERE, 'Ast.none', WHERE))),
]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rattle', default=str(roundtrip.HERE.parent / 'rattle'), help='the clone whose grammar is read')
    a = p.parse_args()
    source = {sort: [t for _, s, t in INVARIANTS if s == sort] for sort in roundtrip.SORTS}
    verdicts = {(sort, t): v for sort, t, v in roundtrip.scan(a.rattle, 'build/invariants', source=source)}
    for what, sort, tree in INVARIANTS:
        print('%-60s %s' % (what, ['is refused', 'COMES BACK', 'comes back as another tree'][verdicts[sort, tree]]))
    sys.exit(1 in verdicts.values())

if __name__ == '__main__': main()

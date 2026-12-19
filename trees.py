"""Enumerates syntax trees by their type: every constructor, with every small tree in each of its parts,
and every pair of small trees in each two of its parts. Writes them as AnTT terms."""
import itertools

# Words that mean something in some places, and are ordinary names everywhere else.
CONTEXTUAL = ["spec", "always", "canceled", "panics_only_if", "total_if", "pin", "raw", "logic", "level", "safe",
              "asm", "finally", "macro_rules", "prove", "union", "auto"]

def q(s): return '(codes "%s")' % s.replace('\\', '\\\\').replace('"', '\\"')
def some(x): return '(Some %s)' % x
def src(s): return '(from_source (codes "%s"))' % s.replace('\\', '\\\\').replace('"', '\\"')
def ast_some(x): return '(Ast.some %s)' % x
def many(*xs):
    out = 'Ast.nil'
    for x in reversed(xs): out = '(Ast.cons %s %s)' % (x, out)
    return out
def c(name, *parts): return '(Ast.%s %s)' % (name, ' '.join(parts)) if parts else 'Ast.' + name
def access(pinned, mutable): return '(record { is_pinned = %s; is_mutable = %s })' % (pinned, mutable)
def kind(k): return '(spelled "%s")' % k

B = ['false', 'true']
LIFE = ['None', some(q("'a"))]
ACCESS = [access('false', 'false'), access('false', 'true'), access('true', 'false'), access('true', 'true')]
TERM = '{ 1 }'

def opt(xs): return ['Ast.none'] + [ast_some(x) for x in xs]
def lists(xs):
    xs = list(xs)
    return ['Ast.nil'] + [many(x) for x in xs] + [many(xs[0], x) for x in xs] + [many(x, xs[0]) for x in xs[1:]]
def nonempty(xs): return lists(xs)[1:]

def build(name, *slots, pairs=True):
    """The default of each slot is its first choice. A slot is a list of terms."""
    base = [s[0] for s in slots]
    seen = dict.fromkeys([c(name, *base)])
    for i, s in enumerate(slots):
        for x in s: seen[c(name, *(base[:i] + [x] + base[i+1:]))] = None
    if pairs:
        for i, j in itertools.combinations(range(len(slots)), 2):
            for x, y in itertools.product(slots[i], slots[j]):
                p = list(base); p[i] = x; p[j] = y
                seen[c(name, *p)] = None
    return list(seen)

def path(name, *args): return c('plain_path', many(c('plain_segment', q(name), many(*args))))
def deep(*names): return c('plain_path', many(*[c('plain_segment', q(n), 'Ast.nil') for n in names]))
def ty(name): return c('named_type', path(name))
U8 = ty('u8')
FN = c('plain_path', many(c('fn_segment', q('Fn'), many(U8), ast_some(U8))))
QUAL = c('qualified_path', U8, ast_some(path('Tr')), many(c('plain_segment', q('X'), 'Ast.nil')))

def bound(name): return c('trait_bound', 'false', '[]', path(name))
CP = bound('Copy')
BOUNDS = [CP, c('lifetime_bound', q("'a")), c('use_bound', '[ %s ]' % q("'a")[1:-1]),
          c('trait_bound', 'true', '[]', path('Sized')), c('trait_bound', 'false', '[ %s ]' % q("'a")[1:-1], path('Tr', c('lifetime_argument', q("'a")))),
          c('trait_bound', 'false', '[]', FN), c('trait_bound', 'false', '[]', deep('a', 'Tr')),
          c('trait_bound', 'false', '[]', deep('crate', 'Tr'))] + [bound(w) for w in CONTEXTUAL]

TYPES = [U8, 'Ast.never_type', 'Ast.inferred_type',
         c('reference_type', 'None', ACCESS[0], U8), c('reference_type', LIFE[1], ACCESS[1], U8), c('reference_type', 'None', ACCESS[3], U8),
         c('pointer_type', 'false', U8), c('pointer_type', 'true', U8), c('slice_type', U8),
         c('array_type', U8, c('const_argument', c('literal', q('2')))), c('tuple_type', 'Ast.nil'), c('tuple_type', many(U8)), c('tuple_type', many(U8, U8)),
         c('fn_type', '[]', 'false', 'None', 'Ast.nil', many(U8), ast_some(U8)), c('fn_type', '[]', 'true', some(q('"C"')), 'Ast.nil', 'Ast.nil', 'Ast.none'),
         c('fn_type', '[ %s ]' % q("'a")[1:-1], 'false', 'None', 'Ast.nil', 'Ast.nil', 'Ast.none'),
         c('dyn_type', many(CP)), c('impl_type', many(CP)), c('impl_type', many(CP, CP)),
         c('macro_type', path('m'), src('( 1 )')), c('named_type', path('V', c('type_argument', U8))), c('named_type', FN), c('named_type', QUAL),
         c('named_type', deep('a', 'B'))] + [ty(w) for w in CONTEXTUAL]

def num(n='1'): return c('literal', q(n))
def named(w): return c('named', path(w))
X = named('x')
EV = c('evaluate', num(), 'false')
ARGS = [c('type_argument', U8), c('lifetime_argument', q("'a")), c('literal_argument', q('1')), c('literal_argument', q("'c'")),
        c('const_argument', c('unary', kind('-'), num())), c('const_argument', c('block', many(EV))),
        c('associated_type', q('Item'), U8), c('associated_bound', U8, many(CP))] + \
       [c('type_argument', t) for t in TYPES[1:24]] + [c('type_argument', ty(w)) for w in CONTEXTUAL] + [c('associated_type', q(w), U8) for w in CONTEXTUAL]

LITERALS = ['1', '1.5', '"s"', "'c'", "b'c'", 'b"s"', 'true', '0x1f']
def ppath(w): return c('path_pattern', path(w))
PX = ppath('x')
PATS = [PX, 'Ast.wildcard', c('binding', 'true', ACCESS[0], q('x')), c('binding', 'false', ACCESS[1], q('x')), c('binding', 'false', ACCESS[2], q('x')), c('binding', 'true', ACCESS[1], q('x')),
        c('at_pattern', PX, 'Ast.wildcard')] + [c('literal_pattern', 'false', q(l)) for l in LITERALS] + [c('literal_pattern', 'true', q('1')),
        c('range_pattern', ast_some(c('literal_pattern', 'false', q('1'))), 'true', ast_some(c('literal_pattern', 'false', q('2')))),
        c('range_pattern', ast_some(c('literal_pattern', 'false', q("'a'"))), 'true', ast_some(c('literal_pattern', 'false', q("'b'")))),
        c('range_pattern', ast_some(c('literal_pattern', 'false', q('1'))), 'false', 'Ast.none'), c('range_pattern', 'Ast.none', 'true', ast_some(c('literal_pattern', 'false', q('2')))),
        c('reference_pattern', 'false', PX), c('reference_pattern', 'true', PX), c('tuple_pattern', 'Ast.nil'), c('tuple_pattern', many(PX)), c('tuple_pattern', many(PX, 'Ast.rest_pattern')),
        c('slice_pattern', many(PX, 'Ast.rest_pattern')), c('or_pattern', many(PX, 'Ast.wildcard')), c('variant_pattern', path('Some'), many(PX)), c('path_pattern', deep('a', 'B')), c('path_pattern', QUAL),
        c('struct_pattern', path('S'), many(c('field_pattern', q('a'), PX)), 'false'), c('struct_pattern', path('S'), 'Ast.nil', 'true'),
        c('macro_pattern', path('m'), src('( 1 )'))] + [ppath(w) for w in CONTEXTUAL]
FIELD_PATS = [c('field_pattern', q(n), p) for n in ['a', '0'] for p in PATS] + [c('field_pattern', q(w), PX) for w in CONTEXTUAL]

BLOCK = c('block', many(EV))
def clause(k, text='{ 1 }', star='false', name='None'): return c('contract_clause', q(k), star, name, q(text))
CLAUSES = [clause('ensures'), clause('requires'), clause('requires', star='true'), clause('ensures', name=some(q('h'))), clause('ghost', name=some(q('g'))),
           clause('for', name=some(q('"x86-64-v3"')))] + [clause(w) for w in ['always', 'canceled', 'panics_only_if', 'spec', 'total_if']]
PARAMS = [c('pattern_parameter', PX, ast_some(U8)), c('receiver', 'None', ACCESS[0], q('self')), c('receiver', LIFE[1], ACCESS[1], q('self')), c('receiver', 'None', ACCESS[3], q('self')), c('receiver', 'None', ACCESS[2], q('self')),
          c('pattern_parameter', ppath('self'), 'Ast.none')] + [c('pattern_parameter', p, ast_some(U8)) for p in PATS[1:]]
CLOSURE = c('closure', 'false', many(c('pattern_parameter', PX, 'Ast.none')), 'Ast.none', 'Ast.nil', X)
EXPRS = [X, c('unary', kind('-'), X), c('unary', kind('!'), X), c('unary', kind('*'), X), c('borrow', ACCESS[0], X), c('borrow', ACCESS[1], X), c('borrow', ACCESS[3], X), c('raw_borrow', 'false', X), c('raw_borrow', 'true', X),
         c('binary', X, kind('+'), X), c('binary', X, kind('<'), X), c('binary', X, kind('='), X), c('binary', X, kind('||'), X), c('binary', X, kind('|'), X),
         c('range', ast_some(X), 'false', ast_some(X)), c('range', 'Ast.none', 'false', 'Ast.none'), c('range', ast_some(X), 'false', 'Ast.none'), c('range', 'Ast.none', 'true', ast_some(X)),
         c('cast', X, U8), c('call', X, many(X)), c('method_call', X, c('plain_segment', q('m'), 'Ast.nil'), 'Ast.nil'), c('method_call', X, c('plain_segment', q('m'), many(c('type_argument', U8))), many(X)),
         c('field', X, q('a')), c('field', X, q('0')), c('index', X, X), c('try', X), c('await', X), c('struct', path('S'), many(c('field_value', q('a'), X)), 'Ast.none'), c('struct', path('S'), 'Ast.nil', ast_some(X)),
         c('tuple', 'Ast.nil'), c('tuple', many(X)), c('array', many(X, X)), c('array', 'Ast.nil'), c('repeat', X, num()), CLOSURE,
         c('closure', 'true', 'Ast.nil', ast_some(U8), 'Ast.nil', BLOCK), c('closure', 'false', 'Ast.nil', 'Ast.none', many(CLAUSES[0]), BLOCK),
         c('macro', path('m'), src('( 1 )')), c('macro', path('m'), src('{ 1 }')), c('macro', deep('a', 'm'), src('[ 1 ]')), c('ghost_macro', path('prove'), q(TERM)),
         c('return', 'Ast.none'), c('return', ast_some(X)), c('break', 'None', 'Ast.none'), c('break', LIFE[1], ast_some(X)), c('continue', 'None'), c('continue', LIFE[1]),
         BLOCK, c('block', 'Ast.nil'), c('labeled', LIFE[1], many(EV)), c('unsafe', many(EV)), c('const_block', many(EV)), c('async', 'false', 'Ast.nil', many(EV)), c('async', 'true', many(CLAUSES[0]), many(EV)), c('async_closure', CLOSURE),
         c('do_finally', many(EV), many(EV)), c('if_else', X, many(EV), 'Ast.none'), c('if_else', X, many(EV), ast_some(BLOCK)), c('if_else', c('let_test', PX, X), many(EV), ast_some(c('if_else', X, many(EV), 'Ast.none'))),
         c('match', X, many(c('match_arm', PX, 'Ast.none', X))), c('match', X, 'Ast.nil'), c('loop', 'None', many(EV)), c('loop', LIFE[1], many(EV)), c('while', 'None', X, many(EV)), c('for', 'None', PX, X, many(EV)),
         c('named', path('f', c('type_argument', U8))), c('named', QUAL), c('named', deep('a', 'b')), c('named', deep('self')), c('named', deep('Self', 'A'))] + [num(l) for l in LITERALS] + [named(w) for w in CONTEXTUAL]
# A `let` is an expression only in a condition.
CONDITIONS = EXPRS + [c('let_test', PX, X)]
OPS = ['+', '-', '*', '/', '%', '<<', '>>', '&', '|', '^', '==', '!=', '<', '<=', '>', '>=', '&&', '||', '=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>=']
FIELD_VALUES = [c('field_value', q(n), e) for n in ['a', '0'] for e in EXPRS] + [c('field_value', q(w), X) for w in CONTEXTUAL]
STATEMENTS = [c('evaluate', X, 'true')] + [c('evaluate', e, 'true') for e in EXPRS[1:]]
LET = c('let_statement', PX, 'Ast.none', ast_some(X), 'Ast.none')
BODY = [many(EV), 'Ast.nil', many(LET), many(LET, EV), many(c('evaluate', X, 'true'))]
ARMS = [c('match_arm', PX, 'Ast.none', X)] + [c('match_arm', p, g, e) for p in PATS for g, e in [('Ast.none', X), (ast_some(X), X)]] + [c('match_arm', PX, g, e) for e in EXPRS for g in ['Ast.none', ast_some(X)]] + [c('match_arm', PX, ast_some(e), X) for e in EXPRS]

def expressions():
    names = [q('a')] + [q(w) for w in CONTEXTUAL]
    seg = [c('plain_segment', n, a) for n in names for a in ['Ast.nil', many(ARGS[0])]] + [c('plain_segment', names[0], a) for a in lists(ARGS)]
    yield from build('unary', [kind(k) for k in '-!*'], EXPRS)
    yield from build('borrow', ACCESS, EXPRS)
    yield from build('raw_borrow', B, EXPRS)
    for k in OPS: yield from [c('binary', a, kind(k), b) for a, b in [(X, X)] + [(e, X) for e in EXPRS] + [(X, e) for e in EXPRS]]
    yield from build('range', opt(EXPRS), B, opt(EXPRS), pairs=False)
    yield from build('cast', EXPRS, TYPES)
    yield from build('call', EXPRS, lists(EXPRS), pairs=False)
    yield from build('method_call', EXPRS, seg, lists(EXPRS), pairs=False)
    yield from build('field', EXPRS, names + [q('0')])
    yield from build('index', EXPRS, EXPRS)
    yield from build('try', EXPRS); yield from build('await', EXPRS)
    yield from build('struct', [path('S'), deep('a', 'S'), deep('Self')] + [path(w) for w in CONTEXTUAL], lists(FIELD_VALUES), opt(EXPRS), pairs=False)
    yield from build('tuple', lists(EXPRS)); yield from build('array', lists(EXPRS))
    yield from build('repeat', EXPRS, EXPRS, pairs=False)
    yield from build('closure', B, lists(PARAMS[:1] + [c('pattern_parameter', p, t) for p in PATS for t in ['Ast.none', ast_some(U8)]]), ['Ast.none'], ['Ast.nil'], EXPRS, pairs=False)
    yield from build('closure', B, ['Ast.nil', many(PARAMS[0])], opt(TYPES), lists(CLAUSES), [BLOCK])
    for e in build('let_test', PATS, EXPRS, pairs=False): yield c('if_else', e, many(EV), 'Ast.none')
    yield from build('return', opt(EXPRS)); yield from build('break', LIFE, opt(EXPRS))
    for k in ['block', 'unsafe', 'const_block']: yield from build(k, BODY)
    yield from build('labeled', LIFE[1:], BODY)
    yield from build('async', B, lists(CLAUSES), BODY)
    yield from build('do_finally', BODY, BODY)
    yield from build('if_else', CONDITIONS, BODY, opt([BLOCK, c('if_else', X, many(EV), 'Ast.none')]))
    yield from build('match', EXPRS, lists(ARMS), pairs=False)
    yield from build('loop', LIFE, BODY); yield from build('while', LIFE, CONDITIONS, BODY); yield from build('for', LIFE, PATS, EXPRS, BODY, pairs=False)
    yield from EXPRS
    yield from [c('named', c('plain_path', many(s))) for s in seg]

def patterns():
    names = [q('x')] + [q(w) for w in CONTEXTUAL]
    ends = opt([p for p in PATS if 'literal_pattern' in p[:22] or p.startswith('(Ast.path_pattern')])
    yield from PATS
    # A name with no `ref`, `mut` or `pin` is a path.
    yield from (x for x in build('binding', B, ACCESS, names) if not x.startswith(c('binding', 'false', ACCESS[0], '')[:-1]))
    yield from build('at_pattern', [ppath(n) for n in ['x'] + CONTEXTUAL] + [c('binding', 'true', ACCESS[1], q('x'))], PATS)
    yield from build('range_pattern', ends, B, ends)
    yield from build('reference_pattern', B, PATS)
    for k in ['tuple_pattern', 'slice_pattern']: yield from build(k, lists(PATS + ['Ast.rest_pattern']))
    yield from build('or_pattern', [many(a, b) for a in PATS for b in (PX, PATS[7])] + [many(PX, b) for b in PATS])
    yield from build('variant_pattern', [path('Some'), deep('a', 'B')] + [path(w) for w in CONTEXTUAL], lists(PATS + ['Ast.rest_pattern']))
    yield from build('struct_pattern', [path('S'), deep('Self')] + [path(w) for w in CONTEXTUAL], lists(FIELD_PATS), B, pairs=False)

def statements():
    for e in expressions():
        yield c('evaluate', e, 'true')
    for p in patterns(): yield c('let_statement', p, 'Ast.none', ast_some(X), 'Ast.none')
    yield from build('let_statement', PATS, opt(TYPES), opt(EXPRS), ['Ast.none', ast_some(many(EV)), ast_some('Ast.nil')], pairs=False)
    yield from [c('let_statement', PX, a, b, d) for a in opt(TYPES) for b in opt([X]) for d in ['Ast.none', ast_some(many(EV))]]
    for t in TYPES: yield c('evaluate', c('cast', X, t), 'true')
    # An inner attribute is no statement, and a macro's call is an expression.
    for i in items():
        if 'Ast.inner_attribute' not in i and 'Ast.macro_item' not in i: yield '(as_statement %s)' % i

ITEMS_BODY = 'Ast.nil'
def declared(what, attributes='Ast.nil', seen='Ast.private', mods='no_modifiers'): return c('declared', attributes, seen, mods, what)
def mods(**k):
    d = dict(is_final='false', is_const='false', is_async='false', is_unsafe='false', word='None'); d.update(k)
    return '(record { %s })' % '; '.join('%s = %s' % x for x in d.items())

def generics_():
    attr = ['Ast.nil', many(c('attribute_named', 'false', q('cfg'), 'Ast.none', many(X)))]
    out = [c('type_parameter', 'Ast.nil', q('T'), 'Ast.nil', 'Ast.none')]
    out += build('lifetime_parameter', attr, [q("'a")], lists(BOUNDS[1:2]))
    out += build('type_parameter', attr, [q('T')] + [q(w) for w in CONTEXTUAL], lists(BOUNDS), opt(TYPES), pairs=False)
    out += [c('type_parameter', 'Ast.nil', q('T'), many(b), ast_some(U8)) for b in BOUNDS]
    out += build('const_parameter', attr, [q('N')] + [q(w) for w in CONTEXTUAL], TYPES, opt(ARGS[2:6]))
    out += build('level_parameter', attr, [q('l')] + [q(w) for w in CONTEXTUAL])
    return out

def predicates_():
    out = [c('bounded', '[]', c('type_argument', ty('T')), many(CP))]
    out += build('bounded', ['[]', '[ %s ]' % q("'a")[1:-1]], [c('type_argument', t) for t in TYPES], lists(BOUNDS), pairs=False)
    out += [c('bounded', '[]', c('lifetime_argument', q("'a")), many(BOUNDS[1]))]
    out += [c('logic_level', q('l')), c('level_bound', q('l'), num())] + [c('level_bound', q('l'), e) for e in (X, c('binary', X, kind('+'), num()))]
    return out

def items():
    attr_ = [c('attribute_named', 'false', q('cfg'), 'Ast.none', 'Ast.nil')]
    # An attribute has a value or arguments. `x = 1 (2)` would be a call.
    args = lists([X, num(), c('binary', X, kind('='), num('"s"')), c('call', X, many(X))])
    named_ = [q('cfg'), q('unsafe'), q('derive')]
    attrs = lists(attr_ + build('attribute_named', ['false'], named_, ['Ast.none'], args)
                  + build('attribute_named', ['false'], named_, opt([X, num(), num('"s"')]), ['Ast.nil']))
    g = generics_(); p = predicates_()
    seen = ['Ast.private', 'Ast.public', c('restricted', path('crate')), c('restricted', deep('a', 'b')), c('restricted', deep('super'))]
    names = [q('f')] + [q(w) for w in CONTEXTUAL]
    fnbody = [some(src('{ }')), 'None']
    G = ['Ast.nil', many(g[0])]; W = ['Ast.nil', many(p[0]), many(p[-3]), many(p[-2])]
    results = opt(TYPES + [c('impl_type', many(b)) for b in BOUNDS] + [c('dyn_type', many(b)) for b in BOUNDS] + [c('impl_type', many(CP, b)) for b in BOUNDS])
    fn = lambda **k: None
    out = []
    add = lambda xs, **k: out.extend(declared(x, **k) for x in xs)
    add(build('function_item', ['None', some(q('"C"'))], names, G, lists(PARAMS), results, W, lists(CLAUSES), fnbody, pairs=False))
    add([c('function_item', 'None', q('f'), 'Ast.nil', 'Ast.nil', r, w, k, b) for r in results for w in W for k in ['Ast.nil'] + [many(x) for x in CLAUSES] for b in fnbody])
    add([c('function_item', 'None', q('f'), many(x), 'Ast.nil', 'Ast.none', 'Ast.nil', 'Ast.nil', fnbody[0]) for x in g])
    add([c('function_item', 'None', q('f'), 'Ast.nil', 'Ast.nil', 'Ast.none', many(x), k, b) for x in p for k in ['Ast.nil'] + [many(x) for x in CLAUSES] for b in fnbody])
    fields = [c('real_field', 'Ast.nil', 'Ast.private', 'false', some(q('a')), U8)] + build('real_field', attrs[:3], seen, B, [some(n) for n in names], TYPES, pairs=False) + build('real_field', ['Ast.nil'], seen, B, [some(q('a'))], TYPES)
    tuples = [c('real_field', 'Ast.nil', 'Ast.private', 'false', 'None', U8)] + build('real_field', attrs[:3], seen, B, ['None'], TYPES)
    ghosts = build('ghost_field', attrs[:2], seen, names, [q(TERM)])
    shapes = ['Ast.no_fields'] + [c('named_fields', l) for l in lists(fields[:1] + ghosts) + [many(f) for f in fields]] + [c('tuple_fields', l) for l in lists(tuples)]
    add(build('struct_item', names, G, W, shapes, pairs=False))
    add([c('struct_item', q('S'), 'Ast.nil', many(x), s) for x in p for s in ['Ast.no_fields', shapes[2], c('tuple_fields', many(tuples[0]))]])
    add([c('struct_item', q('S'), many(x), 'Ast.nil', 'Ast.no_fields') for x in g])
    variants = build('variant_named', attrs[:3], [q('A')] + names[1:], shapes[:60], opt(EXPRS), pairs=False)
    add(build('enum_item', names, G, W, lists(variants), pairs=False))
    add([c('enum_item', q('E'), 'Ast.nil', many(x), 'Ast.nil') for x in p])
    f0 = declared(c('function_item', 'None', q('f'), 'Ast.nil', 'Ast.nil', 'Ast.none', 'Ast.nil', 'Ast.nil', 'None'))
    mem = ['Ast.nil', many(f0), many(f0, f0)]
    add(build('trait_item', [q('T')] + names[1:], G, lists(BOUNDS), W, mem))
    add([c('trait_item', q('T'), 'Ast.nil', b, many(x), 'Ast.nil') for x in p for b in ['Ast.nil', many(CP)]])
    add(build('impl_item', G, ['None', some(kind('!'))], opt([path('Tr'), FN, deep('a', 'Tr')] + [path(w) for w in CONTEXTUAL]), TYPES, ['None', some(q('n'))] , W, mem))
    add([c('impl_item', many(x), 'None', 'Ast.none', U8, 'None', 'Ast.nil', 'Ast.nil') for x in g] + [c('impl_item', 'Ast.nil', 'None', 'Ast.none', t, 'None', many(x), 'Ast.nil') for x in p for t in TYPES[:6]])
    # With no `=`, nothing tells the later predicates from the earlier ones.
    add(build('type_alias', [q('A')] + names[1:], G, lists(BOUNDS), W, opt(TYPES), ['Ast.nil']))
    add(build('type_alias', [q('A')] + names[1:], G, lists(BOUNDS), W, opt(TYPES)[1:], W))
    add([c('type_alias', q('A'), 'Ast.nil', 'Ast.nil', many(x), ast_some(U8), 'Ast.nil') for x in p] + [c('type_alias', q('A'), 'Ast.nil', 'Ast.nil', 'Ast.nil', ast_some(U8), many(x)) for x in p])
    add(build('const_item', [q('C'), q('_')] + names[1:], TYPES, opt(EXPRS), pairs=False))
    add(build('static_item', B, [q('C')] + names[1:], TYPES, opt(EXPRS), pairs=False))
    inner = [declared(c('const_item', q('C'), U8, ast_some(num()))), f0, declared(c('macro_item', path('m'), src('{ 1 }')))]
    add(build('module_item', [q('m')] + names[1:], opt(lists(inner))))
    add(build('extern_crate', [q('c'), q('self')] + names[1:], ['None', some(q('d')), some(q('_'))]))
    add(build('extern_block', [q('"C"')], lists(inner)))
    add(build('ghost_item', names, ['None', some(q(TERM))], ['None', some(q(TERM))]))
    add([c('ghost_use', q('{ from a use b }'))])
    leaf = ['Ast.import_all'] + build('import_name', names + [q('self'), q('crate')], ['None', some(q('b')), some(q('_'))])
    within = [c('import_within', n, l) for n in names + [q('crate'), q('self'), q('super')] for l in leaf[:4]]
    add([c('use_item', i) for i in leaf + within + [c('import_group', l) for l in lists(leaf[1:] + within)] + [c('import_within', q('a'), c('import_group', many(i))) for i in leaf + within]])
    add([c('macro_rules', q(n), src('{ ( ) => { } }')) for n in ['m'] + CONTEXTUAL])
    macros = [path('m'), deep('a', 'm'), deep('crate', 'm'), deep('self', 'm'), deep('super', 'm')] + [path(w) for w in CONTEXTUAL if w != 'macro_rules'] + [deep(w, 'm') for w in CONTEXTUAL]
    add([c('macro_item', m, src('{ 1 }')) for m in macros] + [c('macro_item', m, src('( 1 ) ;')) for m in []])
    plain = c('function_item', 'None', q('f'), 'Ast.nil', 'Ast.nil', 'Ast.none', 'Ast.nil', 'Ast.nil', fnbody[0])
    for a, b in [(a, 'Ast.private') for a in attrs] + [('Ast.nil', s) for s in seen]: out.append(declared(plain, a, b))
    for a in itertools.product(B, repeat=4):
        m = mods(is_final=a[0], is_const=a[1], is_async=a[2], is_unsafe=a[3])
        for abi in ['None', some(q('"C"'))]: out.append(declared(plain.replace('function_item None', 'function_item %s' % abi, 1), mods=m))
        for w in ['safe', 'asm']: out.append(declared(plain, mods=mods(is_final=a[0], is_const=a[1], is_async=a[2], is_unsafe=a[3], word=some(q(w)))))
    out.append(declared(c('static_item', 'false', q('C'), U8, 'Ast.none'), mods=mods(word=some(q('safe')))))
    for x in (build('attribute_named', ['true'], [q('cfg'), q('allow')], opt([num('"s"')]), ['Ast.nil'])
              + build('attribute_named', ['true'], [q('cfg'), q('allow')], ['Ast.none'], lists([X]))): out.append(declared(c('inner_attribute', x)))
    return list(dict.fromkeys(out))

if __name__ == '__main__':
    s = list(dict.fromkeys(statements())); i = items()
    print(len(s), 'statements', len(i), 'items')

#!/usr/bin/env python3
"""Prints each tree of `trees.py`, parses the text with the grammar, and reports the trees that don't come back."""
import argparse, collections, concurrent.futures as cf, json, os, pathlib, re, subprocess
import trees

HERE = pathlib.Path(__file__).resolve().parent
HEAD = '''from Prim.Native.Nat use ℕ
from Rattle.base.specs.Text use Text
from Rattle.syntax.specs.Ast use Ast, Sort, no_modifiers
from Rattle.syntax.specs.Grammar use body, file
from Rattle.syntax.specs.Input use from_source
from Rattle.syntax.specs.Lookahead use spelled
from RattleLemmas.Text use codes
from RoundTrip.Print use as_statement, print_body, print_file
from std.Bool use Bool, false, true
from std.List use List, [], map, ◌++◌, ◌∷◌
from std.Option use Option, none as None, some as Some
from std.Path use refl, ◌≡◌

'''
VERDICTS = '''abbrev pub value : List (Option (Ast (Sort.many Sort.%(sort)s)) × Ast (Sort.many Sort.%(sort)s))
value = map (λ it. (%(parse)s, it)) [
%(trees)s
]
'''
TEXTS = '''abbrev shown : Ast (Sort.many Sort.%(sort)s) → List Text
shown it = print_%(what)s %(hints)s it ∷ elim (%(parse)s) [ None ↦ [] | Some found ↦ [ print_%(what)s %(hints)s found ] ]

abbrev pub value : List (List Text)
value = map shown [
%(trees)s
]
'''
SORTS = {'statement': ('body', 'body (from_source (print_body %s it))'), 'item': ('file', 'file (print_file %s it)')}

def run(work, name, text, command='nf'):
    file = work / 'src' / (name + '.antt')
    file.write_text(text)
    args = [os.environ.get('ANTT', 'antt'), command, '--step-limit', '400000000000', '--memory-limit', '64GiB']
    args += ['--whole', str(file), 'value'] if command == 'nf' else [str(file)]
    return subprocess.run(args, capture_output=True, text=True, cwd=work)

def setup(work, names, rattle):
    """A project for the batches, and a copy of the printer that names the same grammar."""
    project = json.loads((HERE / 'antt-project.json').read_text())
    at = lambda path: os.path.abspath(path.replace('../rattle', str(rattle), 1))
    mounts = {name: at(path) for name, path in project['mounts'].items()}
    for folder in (work / 'src', work / 'printer/src'): folder.mkdir(parents=True, exist_ok=True)
    for file in (HERE / 'src').glob('*.antt'): (work / 'printer/src' / file.name).write_text(file.read_text())
    (work / 'printer/antt-project.json').write_text(json.dumps(project | {'mounts': mounts}, indent=1))
    (work / 'antt-project.json').write_text(json.dumps(
        project | {'name': 'Batches', 'mounts': mounts | {'RoundTrip': str(work / 'printer')}}, indent=1))
    (work / 'src/Lib.antt').write_text(''.join('pub mod %s\n' % n for n in names))

def verdicts(text):
    """For each pair of what a text parses as and its tree: 0 it is refused, 1 it comes back, 2 another tree does."""
    text = ' '.join(text.split()); out = []; depth = start = 0; comma = None
    for m in re.finditer(r'[()\[\]{},]', text):
        if m[0] in '([{':
            if not depth: start = m.start() + 1; comma = None
            depth += 1
        elif m[0] in ')]}':
            depth -= 1
            if not depth and comma:
                found, it = text[start:comma].strip(), text[comma + 1:m.start()].strip()
                out.append(0 if found == 'None' else 1 if found in ('Some (%s)' % it, 'Some ' + it) else 2)
        elif depth == 1 and comma is None: comma = m.start()
    return out

def filled(form, sort, some, hints):
    what, parse = SORTS[sort]; hints = 'true' if hints else 'false'
    listed = ',\n'.join('  (Ast.cons %s Ast.nil)' % t for t in some)
    return HEAD + form % dict(sort=sort, what=what, hints=hints, parse=parse % hints, trees=listed)

def scan(rattle, work, hints=False, every=1, jobs=4, batch=400, source=None):
    """The verdict on each tree, as (sort, tree, verdict)."""
    todo = [(sort, i, some[i:i + batch]) for sort, some in (source or {'statement': trees.statements(), 'item': trees.items()}).items()
            for some in [list(dict.fromkeys(some))[::every]] for i in range(0, len(some), batch)]
    work = pathlib.Path(work).resolve()
    name = lambda job: 'S%s%06d' % (job[0][0], job[1])
    setup(work, [name(job) for job in todo], rattle)
    def one(job):
        sort, _, some = job
        text = filled(VERDICTS, sort, some, hints)
        r = run(work, name(job), text)
        found = verdicts(r.stdout)
        if r.returncode or len(found) != len(some):
            why = run(work, name(job), text, 'check')
            raise RuntimeError(name(job) + ' could not run\n' + (why.stdout + why.stderr)[:2000])
        return [(sort, t, v) for t, v in zip(some, found)]
    with cf.ThreadPoolExecutor(jobs) as pool: return [x for part in pool.map(one, todo) for x in part]

def nested(text):
    """Reads a list of lists as antt prints it, `(1 ∷ 2 ∷ []) ∷ []`."""
    stack = [[]]
    for token in re.findall(r'[()]|\d+', text):
        if token == '(': stack.append([])
        elif token == ')': last = stack.pop(); stack[-1].append(last)
        else: stack[-1].append(int(token))
    return stack[0]

def texts(rattle, work, failures, hints, batch=200):
    """The source of each failure, and of what it parses as."""
    work = pathlib.Path(work).resolve(); out = []
    setup(work, ['Shown'], rattle)
    for sort in SORTS:
        some = [t for s, t, _ in failures if s == sort]
        for i in range(0, len(some), batch):
            for t in nested(run(work, 'Shown', filled(TEXTS, sort, some[i:i + batch], hints)).stdout):
                t = [bytes(x).decode() for x in t]
                out.append((t[0], t[1] if len(t) > 1 else None))
    return out

HINT = re.compile(r'# (! )?\[ allow \( x \) \] ')
WORD = r'\b(spec|always|canceled|panics_only_if|total_if) (\{|requires|ensures|ghost|for "|logic|spec|always|canceled|panics_only_if|total_if)'

def cause(text):
    bare = HINT.sub('', text)
    for what, pattern in (
        ('`pin` before a type that starts with a `(` or a `<`', r'struct .*\bpin (\(|<)'),
        ('`pin` before a type that starts with no name', r'struct .*\bpin (&|\*|\[|_|!|dyn|impl|fn|for|unsafe|extern)'),
        ('an impl for `!`', r'impl (< T , > )?! (\{|where|as)'),
        ('an impl for `<T as Tr>::X`', r'impl < u8 as Tr >'),
        ('a label as a `break`\'s value', r"break 'a : "),
        ('`const` or `async` before `safe` or `asm`', r'(const|async) (safe|asm) '),
        ('a ghost item in a body', r'^\{ ghost '),
        ('a `safe` or `async extern` item in a body', r'^\{ (safe|async extern) '),
        ('a target\'s clause after bounds', r'for "x86-64-v3"'),
        ('a clause\'s word as a bound', WORD),
    ):
        if re.search(pattern, bare): return what
    if re.search(r'# \[ allow \( x \) \] async (move )?\|', text): return 'a hint before an `async` closure'
    if re.search(r'^# \[ allow \( x \) \] (crate|self|super|Self|::|macro_rules) ', text): return 'a hint before a macro\'s path'
    if re.search(r'\] \}', text): return 'a block that holds only a hint'
    if re.search(r'\] b?["\']', text): return 'a hint before a quoted literal'
    return 'unexplained'

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rattle', default=str(HERE.parent / 'rattle'), help='the clone whose grammar is read')
    p.add_argument('--hints', action='store_true', help='print a hint wherever the grammar reads one')
    p.add_argument('--every', type=int, default=1, help='take one tree in this many')
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--examples', type=int, default=3, help='how many failures to show for each cause')
    p.add_argument('--work', default=str(HERE / 'build/scan'))
    a = p.parse_args()
    found = scan(a.rattle, a.work, a.hints, a.every, a.jobs)
    failures = [x for x in found if x[2] != 1]
    count = collections.Counter(v for _, _, v in found)
    print('%d trees: %d come back, %d are refused, %d come back as another tree' % (len(found), count[1], count[0], count[2]))
    groups = collections.defaultdict(list)
    for shown in texts(a.rattle, a.work, failures, a.hints): groups[cause(shown[0])].append(shown)
    for what, some in sorted(groups.items(), key=lambda x: -len(x[1])):
        print('\n%d  %s' % (len(some), what))
        for text, other in sorted(some, key=lambda x: len(x[0]))[:a.examples]:
            print('    ' + text.strip() + ('\n        is read as  ' + other.strip() if other else ''))

if __name__ == '__main__': main()

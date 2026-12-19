#!/usr/bin/env python3
"""Checks that a changed grammar reads Rattle's own files as the released one does, function bodies included."""
import argparse, concurrent.futures as cf, pathlib, re, sys
import roundtrip

FOLDERS = ['library', 'tests/language', 'tests/programs']
HEAD = roundtrip.HEAD.replace('use ℕ', 'use ℕ, ◌*◌, ◌+◌, ◌%◌', 1).replace('use from_source', 'use Input, from_source')
SUMMARY = '''abbrev checksum : ℕ → Text → ℕ
checksum so_far [] = so_far
checksum so_far (byte ∷ rest) = checksum ((so_far * 257 + byte) % 1000000007) rest

abbrev bodies : {s : Sort} → Ast s → List Input
bodies (Ast.cons first rest) = bodies first ++ bodies rest
bodies (Ast.some it) = bodies it
bodies (Ast.declared _ _ _ it) = bodies it
bodies (Ast.impl_item _ _ _ _ _ _ members) = bodies members
bodies (Ast.trait_item _ _ _ _ members) = bodies members
bodies (Ast.module_item _ items) = bodies items
bodies (Ast.extern_block _ items) = bodies items
bodies (Ast.function_item _ _ _ _ _ _ _ (Some it)) = [ it ]
bodies _ = []

-- 0 for a body that the grammar refuses
abbrev of_body : Input → ℕ
of_body it = elim (body it) [ None ↦ 0 | Some tree ↦ checksum 1 (print_body false tree) ]

abbrev summary : Text → List ℕ
summary text = elim (file text) [ None ↦ [] | Some items ↦ checksum 1 (print_file false items) ∷ map of_body (bodies items) ]

abbrev pub value : List ℕ
value = summary (SOURCE)
'''

def literal(source):
    """The bytes as a term, with a string for each run that one can hold."""
    parts = re.findall(rb'[\x20-\x7e\n]+|[^\x20-\x7e\n]', source)
    text = lambda p: p.decode().replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
    return ' ++ '.join('codes "%s"' % text(p) if len(p) > 1 or p[0] in b'\n' or 32 <= p[0] < 127 else '[ %d ]' % p[0]
                       for p in parts) or '[]'

def read(rattle, files, work, jobs):
    work = pathlib.Path(work).resolve(); names = ['F%05d' % i for i in range(len(files))]
    roundtrip.setup(work, names, rattle)
    def one(job):
        name, file = job
        r = roundtrip.run(work, name, HEAD + SUMMARY.replace('SOURCE', literal(file.read_bytes())))
        if r.returncode: raise RuntimeError('%s could not run\n%s' % (file, (r.stdout + r.stderr)[:2000]))
        return [int(x) for x in re.findall(r'\d+', r.stdout)]
    with cf.ThreadPoolExecutor(jobs) as pool: return list(pool.map(one, zip(names, files)))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('changed', help='the clone with the changed grammar')
    p.add_argument('--rattle', default=str(roundtrip.HERE.parent / 'rattle'), help='the released clone, whose files are read')
    p.add_argument('--largest', type=int, default=120_000, help='skip a file with more bytes than this')
    p.add_argument('--shard', default='1/1', help='take the first of this many parts, as in 1/4')
    p.add_argument('--jobs', type=int, default=4)
    a = p.parse_args()
    part, parts = map(int, a.shard.split('/'))
    every = sorted(f for folder in FOLDERS for f in (pathlib.Path(a.rattle) / 'rattle' / folder).rglob('*.rt') if f.is_file())
    files = [f for f in every if f.stat().st_size < a.largest][part - 1::parts]
    before, after = (read(r, files, 'build/corpus', a.jobs) for r in (a.rattle, a.changed))
    differ = [f for f, x, y in zip(files, before, after) if x != y]
    print('%d files with %d bodies, of which the released grammar refuses %d and %d' % (
        len(files), sum(len(x[1:]) for x in before), sum(not x for x in before), sum(x[1:].count(0) for x in before)))
    print('%d files are read in another way' % len(differ))
    for f in differ[:20]: print('    %s' % f)
    sys.exit(bool(differ))

if __name__ == '__main__': main()

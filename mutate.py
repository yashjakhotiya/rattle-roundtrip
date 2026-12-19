#!/usr/bin/env python3
"""Drops one condition of the grammar's lookahead at a time, and counts how many of these edits the round trip catches."""
import argparse, json, pathlib, re, sys
import roundtrip

FILES = ['Grammar/Types', 'Grammar/Expressions', 'Grammar/Items', 'Grammar/Patterns', 'Grammar/Words', 'Lookahead', 'Hints', 'ItemText']
ATOM = re.compile(r'(?:next|second|third) "[^"]*"|(?:at|second_is|third_is) [A-Z]\w*|at_word \(codes "[^"]*"\)|at_byte b\'.\'|at_list_end \w+|at_operator \w+|holds \w+|at_\w+')

def atom_at(s, i):
    """The end of the test that starts here, or None."""
    if s.startswith('non ', i): return atom_at(s, i + 4)
    if s[i] == '(':
        depth, quoted = 0, False
        for j in range(i, len(s)):
            quoted ^= s[j] == '"'
            depth += 0 if quoted else (s[j] == '(') - (s[j] == ')')
            if depth == 0: return j + 1
    m = ATOM.match(s, i)
    return m and m.end()

def mutants(rattle):
    """Each edit, as what it drops, the file, and the file's new text."""
    for name in FILES:
        path = pathlib.Path(rattle) / 'rattle/compiler/syntax/specs' / (name + '.antt'); s = path.read_text()
        for m in re.finditer(r'\s+(or|and)\s+', s):
            line = s[s.rfind('\n', 0, m.start(1)) + 1:m.start(1)]
            if '--' in line or 'use' in line.split(): continue
            end = atom_at(s, m.end())
            if not end: continue
            dropped = s[m.end():end]
            if re.fullmatch(r'(at|second_is) (Open\w+|CloseFragment|Unknown)', dropped) and 'second_is OpenBlock' not in dropped: continue  # only a macro writes these
            head = re.findall(r'^(?:abbrev |unfoldable )?(?:pub )?([\w◌∣]+)[^\n]* :', s[:m.start()], re.M)
            yield dict(file=name, definition=head[-1] if head else '?', line=s.count('\n', 0, m.start(1)) + 1,
                       dropped=re.sub(r'\s+', ' ', s[m.start(1):end])), path, s[:m.start()] + s[end:]

def failing(rattle, hints, every, jobs):
    """The trees that don't come back, or None if the edited grammar doesn't type check."""
    try: found = roundtrip.scan(rattle, 'build/mutant', hints, every, jobs, batch=1300)
    except RuntimeError: return None
    return {(sort, tree) for sort, tree, verdict in found if verdict != 1}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('rattle', help='a clone to edit, which nothing else is using')
    p.add_argument('--out', default='build/mutants.json', help='results so far, which a second run continues')
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--every', default='20,5', help='the samples to try in turn, as one tree in this many')
    p.add_argument('--shard', default='1/1', help='take the first of this many parts, as in 1/4')
    p.add_argument('--missed', help='try only the edits that the results in this file say were missed')
    p.add_argument('--list', action='store_true', help='only list the edits')
    a = p.parse_args()
    part, parts = map(int, a.shard.split('/'))
    key = lambda m: (m['file'], m['line'], m['definition'], m['dropped'])
    found = list(mutants(a.rattle))
    if a.missed:
        missed = {key(m) for m in json.loads(pathlib.Path(a.missed).read_text()) if m['caught'] == 'no'}
        found = [x for x in found if key(x[0]) in missed]
    found = found[part - 1::parts]
    if a.list:
        for m, _, _ in found: print('%-20s %-20s %4d  %s' % (m['file'], m['definition'], m['line'], m['dropped']))
        return print('%d edits' % len(found))
    passes = [(hints, every) for every in map(int, a.every.split(',')) for hints in (True, False)]
    # The trees that fail before any edit don't count.
    before = {(h, e): failing(a.rattle, h, e, a.jobs) for h, e in passes}
    out = pathlib.Path(a.out); results = json.loads(out.read_text()) if out.exists() else []
    seen = {key(m) for m in results}
    for m, path, text in found:
        if key(m) in seen: continue
        old = path.read_text(); m['caught'] = 'no'
        try:
            path.write_text(text)
            for hints, every in passes:
                bad = failing(a.rattle, hints, every, a.jobs)
                if bad is None: m['caught'] = 'ill-typed'; break
                new = bad - before[hints, every]
                if new: m.update(caught='yes', hints=hints, trees=len(new), example=min(new, key=lambda x: len(x[1]))[1]); break
        finally: path.write_text(old)
        results.append(m); out.write_text(json.dumps(results, indent=1))
        print('%-20s %-18s %-40s %s' % (m['file'], m['definition'], m['dropped'][:40], m['caught']), flush=True)
    for verdict in ('yes', 'no', 'ill-typed'): print('%d %s' % (sum(m['caught'] == verdict for m in results), verdict))

if __name__ == '__main__': main()

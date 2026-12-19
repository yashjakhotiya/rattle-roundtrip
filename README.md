# rattle-roundtrip

A law for the spec of [Rattle](https://github.com/anthropics/rattle)'s parser, and the tools that check it.

Rattle's parser is proved equal to a grammar written in AnTT, so a surprise in the grammar is a surprise in the compiler. The law is one that a person can review without reading the grammar.

> Print any syntax tree, and the grammar reads that tree back.

```
file (print_file hints tree) ≡ Some tree
```

[`src/Print.antt`](src/Print.antt) is the printer. It looks at the tree alone. It has no lookahead, and it writes a hint such as `#[allow(x)]` wherever the grammar reads one. A printer that skips hints can't notice when the grammar mishandles one, so that second part is what finds dropped and refused hints.

## What it finds

`roundtrip.py` prints 99,515 small trees and runs the grammar on each. It takes every constructor of the syntax tree, with every small tree in each of its parts, and every pair of small trees in each two of its parts.

| | Released spec | With `spec.patch` |
|---|---|---|
| Trees that don't come back, printed without hints | 694 | 21 |
| Trees that don't come back, printed with hints | 1,742 | 22 |

The failures on the released spec have these causes. The first nine are the gaps in the seven issues that Rattle's tracker marked `[parser]` on 19 December 2026, and the law fails on each of them.

| Cause | Example | Issue |
|---|---|---|
| A hint before a quoted literal | `#[allow(x)] 'a' => 1` | [#53](https://github.com/anthropics/rattle/issues/53) |
| A clause's word as a bound | `trait T: spec { }` | [#53](https://github.com/anthropics/rattle/issues/53) |
| A target's clause after a bound | `fn f() -> impl Copy for "x86-64-v3" { 1 } { }` | [#53](https://github.com/anthropics/rattle/issues/53) |
| A block that holds only a hint | `{ #![allow(x)] }` | [#92](https://github.com/anthropics/rattle/issues/92) |
| A ghost item in a body | `{ ghost x = { 1 }; }` | [#93](https://github.com/anthropics/rattle/issues/93) |
| A hint before a macro's path | `#[allow(x)] crate::m! { }` | [#94](https://github.com/anthropics/rattle/issues/94) |
| A `safe` or `async extern` item in a body | `{ async extern "C" fn f() { } }` | [#95](https://github.com/anthropics/rattle/issues/95) |
| A hint before an `async` closure | `#[inline] async \|\| 0` | [#144](https://github.com/anthropics/rattle/issues/144) |
| An impl for a type that starts with a `<` | `impl <u8 as Tr>::X { }` | [#146](https://github.com/anthropics/rattle/issues/146) |
| A pinned tuple field whose type starts with no name | `struct S(pin [u8; 4]);` | none |
| An impl for the type `!` | `impl ! { }` | none |

The printer got two of its hint positions, the one in an otherwise empty block and the one before an `async` closure, after #92 and #144 were filed. The parser of rustc reads every example here that doesn't use `ghost`, `pin` or a target's clause, which are Rattle's own.

`spec.patch` leaves 22.

- In 10, `const` or `async` comes before `safe` or `asm`. rustc's parser refuses `const safe fn` too.
- In 9, a pinned tuple field's type starts with a `(` or a `<`. `struct S(pin (u8, u8));` already means a field whose type is named `pin`.
- In 2, a `break`'s value starts with a label. rustc's parser refuses that too.
- In 1, a hint comes before a call of a macro at `macro_rules::m`.

The patch changes nothing that Rattle's own code relies on. `corpus.py` reads the 1,668 files under 120 KB in its library, language tests and test programs with both grammars. All 15,273 function bodies come out the same.

## What a tree needs before the law can hold for all of them

Rattle's type for trees allows many that no text means, so the law can't hold for every value of the type. `trees.py` avoids those by hand. `invariants.py` lists 19 facts that it relies on, each with a tree that breaks it, and checks that the grammar reads none of these back. A type that ruled them out would come close to one that the law can be stated over.

## How much the law misses

`mutate.py` drops one condition of the lookahead at a time, such as `or next "&"`, and runs the law on each edited grammar. On one tree in five it catches 153 of the 254 edits.

Of the 101 that it misses there, 27 only change what a hint may be named or hold, and the printer writes one hint. The law also can't see an edit that only makes the grammar accept more.

## What is proved

- [`proofs/released/src/Refused.antt`](proofs/released/src/Refused.antt) proves that the released grammar refuses a program for each cause above but one. The kernel evaluates the grammar on each text. Ghost items aren't there because the grammar reads them as another tree.
- [`proofs/fixed/src/Hint.antt`](proofs/fixed/src/Hint.antt) proves that the patched grammar reads the hint `#[allow(x)]` whole, whatever text follows it.

```
pub hint_is_read : (is_closure : Bool) (rest : Text)
    → after_hint is_closure (from_source (codes "#[allow(x)]" ++ rest)) ≡ Some (past_trivia (from_source rest))
```

The same proof stops on the released grammar with a goal that depends on the token after the hint's `]`. That is the cause of the first row.

## Running it

It needs `antt`, Python 3, and a clone of Rattle at commit `3237c1496` beside this one.

```bash
git clone https://github.com/anthropics/rattle ../rattle
```

```bash
git clone ../rattle build/rattle && git -C build/rattle apply ../../spec.patch
```

```bash
python3 roundtrip.py --hints
```

```bash
python3 roundtrip.py --hints --rattle build/rattle
```

```bash
python3 invariants.py
```

```bash
python3 corpus.py build/rattle
```

```bash
antt check proofs/released/src/Refused.antt
```

```bash
antt check proofs/fixed/src/Hint.antt
```

`--every 40` takes a sample in a few seconds. `mutate.py` needs a patched clone of its own to edit.

## Limits

- The law is checked on these trees, and isn't proved for all of them.
- It compares what the two trees print, so it can't see a difference that the printer doesn't show.
- It finds text that the grammar refuses or misreads. Text that the grammar should refuse needs the law's converse, that every text it accepts is a printing of the tree it gives.
- `spec.patch` changes the spec alone. Rattle's parser and its proofs would need the same change.

## Credits

modulovalue's [post](https://modulovalue.com/blog/bugs-in-a-verified-parser/) found the first three causes, jimicze and alpaylan reported the next six, and kennethanceyer suggested a round trip through a printer in the discussion of that post. The direction of the law is that of "Parser Completeness" in [CakeML](https://www.cl.cam.ac.uk/~mom22/popl14.pdf), which says that a parser finds a tree if there is one.

The code is under the Apache License 2.0. `spec.patch` changes files of Rattle's and keeps their licenses.

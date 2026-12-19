# rattle-roundtrip

A law for the spec of [Rattle](https://github.com/anthropics/rattle)'s parser, with a proof for types and tests for the rest of the language.

Rattle's parser is proved equal to a grammar written in AnTT. A mistake in the grammar is therefore a mistake in the compiler. This law can be reviewed without reading the grammar.

> Print any syntax tree, and the grammar reads that tree back.

## Proved for types

[`proofs/types`](proofs/types) proves the law for every type in its syntax tree, at any depth.

```
pub round_trip : (ty : Tree type)
    → 2 * length (type_text ty) + 1 < MAX_FILE_BYTES
    → parse any_type (from_source (type_text ty)) ≡ Some (erase ty)
```

`parse` and `any_type` come from Rattle's spec, and so does the fuel that `parse` runs with. `type_text` prints the type. The second line asks for a text under 2 GiB. The proof uses no axioms, and `antt` checks it in a few seconds. [`Examples.antt`](proofs/types/src/Examples.antt) applies it to `&mut Vec<T>`.

[`Tree`](proofs/types/src/Tree.antt) is an intrinsically typed syntax tree. A path in it always has a segment, and a name is always text that Rattle's scanner reads as one identifier. `erase` turns it into Rattle's own `Ast`.

It covers paths, generic arguments, bounds, references, pointers, slices, tuples, function types, `dyn` and `impl`. It leaves out types that hold an expression or a macro call, such as `[T; n]` and `m!(x)`.

The theorem is about the grammar with `spec.patch`, which changes where a list of bounds ends.

## Tested for the rest

```
file (print_file hints tree) ≡ Some tree
```

[`src/Print.antt`](src/Print.antt) is the printer for a whole file. It only looks at the tree and has no lookahead. With `--hints` it also writes a hint such as `#[allow(x)]` everywhere the grammar reads one. That finds hints that the grammar drops or refuses.

`roundtrip.py` prints 99,298 small trees and parses each one with the grammar. It builds them from every constructor of the syntax tree. Each part of a constructor gets every small tree, and each two parts get every pair of small trees.

| | Released spec | With `spec.patch` |
|---|---|---|
| Trees that don't come back, printed without hints | 797 | 24 |
| Trees that don't come back, printed with hints | 2,593 | 25 |

The failures on the released spec have these causes. The first nine are all the gaps in the `[parser]` issues up to #146. I found no report of the last two as of 19 December 2026.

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
| A pinned tuple field whose type starts with no name | `struct S(pin &u8);` | none |
| An impl for the type `!` | `impl ! { }` | none |

I added two of the printer's hint positions after reading #92 and #144. They are the hint in an empty block and the hint before an `async` closure.

`ghost`, `pin` and a target's clause are Rattle's own syntax. rustc's parser accepts all the other examples.

`spec.patch` leaves 25.

- In 10, `const` or `async` comes before `safe` or `asm`. rustc's parser refuses `const safe fn` too.
- In 12, a pinned tuple field's type starts with a `(` or a `<`. `struct S(pin (u8, u8));` already means a field whose type is named `pin`.
- In 2, a `break`'s value starts with a label. rustc's parser refuses that too.
- In 1, a hint comes before a call of a macro at `macro_rules::m`.

`corpus.py` checks that the patch doesn't change how Rattle's own code is read. It parses 1,668 files from the library, the language tests and the test programs with both grammars. All 15,273 function bodies come out the same. It skips files over 120 KB.

## What the `Ast` type would need

Rattle's `Ast` type allows many trees that no program has, such as a path with no segments. The law can't hold for those, and `trees.py` avoids them by hand. `invariants.py` lists 21 facts that the type would have to carry to rule them out. Each comes with a tree that breaks it, and the script checks that none of those trees comes back. `Tree` carries the ones about types.

## How much the law misses

`mutate.py` breaks the grammar on purpose. It drops one condition of the lookahead at a time, such as `or next "&"`, and checks the law again. It lists the edits that the law catches and the ones it misses.

The law misses an edit that only makes the grammar accept more. It also misses most edits to what a hint may be named or hold, because the printer always writes the same hint.

[rattle-audit](https://github.com/dhruvildarji/rattle-audit) does this for contracts. It breaks a function's code to see what the contract lets through.

## Smaller proofs

- [`proofs/released/src/Refused.antt`](proofs/released/src/Refused.antt) proves that the released grammar refuses the examples above. The kernel evaluates the grammar on each text. The ghost item isn't there because the grammar reads it as another tree.
- [`proofs/fixed/src/Hint.antt`](proofs/fixed/src/Hint.antt) proves that the patched grammar reads the hint `#[allow(x)]` whole, whatever text follows it.

## Running it

It needs `antt`, Python 3, and a clone of Rattle at commit `3237c1496` beside this one.

```bash
git clone https://github.com/anthropics/rattle ../rattle
```

```bash
git clone ../rattle build/rattle && git -C build/rattle apply ../../spec.patch
```

```bash
antt check proofs/types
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

- Patterns, expressions, statements and items are only tested.
- The law tries one text for each tree. The printer writes `(break) as u8`, which the grammar reads. The grammar refuses `break as u8`, and the law misses that. This is [#245](https://github.com/anthropics/rattle/issues/245), and [#246](https://github.com/anthropics/rattle/issues/246) is missed the same way.
- The law can't find text that the grammar accepts and should refuse.
- `spec.patch` changes the spec alone. Rattle's parser and its proofs would need the same change.

## Credits

modulovalue's [post](https://modulovalue.com/blog/bugs-in-a-verified-parser/) found the first three causes. jimicze and alpaylan reported the next six. kennethanceyer suggested a round trip through a printer in the Hacker News discussion of that post. [CakeML](https://www.cl.cam.ac.uk/~mom22/popl14.pdf) has a similar theorem called "Parser Completeness".

The code is under the Apache License 2.0. `spec.patch` changes files of Rattle's and keeps their licenses.

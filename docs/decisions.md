# Design decisions

The choices that shaped Michael, and what each one cost.

## The writer never checks itself

A language model that invented a sentence is a poor judge of it. The writer (qwen2.5) only drafts. A separate natural
language inference model decides whether a quote supports each sentence, and it can only say yes to text that is really
in the source. **Cost:** a second model, and about a second per pair on a CPU.

## Wrong is worse than missing

The support threshold is 0.70, and a change that recovers more correct sentences is dropped if it lets through one
additional wrong one. That rule switched off a writing style that gave 18% more correct sentences per note.
**Cost:** many true sentences are removed. [results.md](results.md#winning-back-correct-sentences) shows the work to
win them back.

## Looser evidence needs a higher score

A single quote passes at 0.70. A whole paragraph, two joined quotes or a library-wide search needs 0.90, because
extra context lets vague sentences through. At 0.70, joining two quotes lost fewer correct sentences (12.8% against
15.1%), but an existing unit test showed it accepting a sentence on context alone.

## A title can explain a pronoun, not replace a quote

Many true sentences failed because the quote said "it". Putting the source title in front of the quote fixed that, and
also accepted a true sentence about the Sieve of Eratosthenes on an unrelated quote, at 0.99. I noticed it while using
the trust panel. The quote must now share the sentence's own wording as well, and that case is a test.

## A wrong formula that was marked verified

While rendering formulas for a screenshot I saw this in a real note, marked *supported* with a maths tick:

> finding all x for which x^k **≉** a (mod n)

The source says x^k **≡** a. The maths check had four gaps:

1. It compared both sides of a formula but never the relation between them.
2. One matching symbol, such as `n`, was enough for the tick.
3. The quote ended in "for which:" and the formula after the colon was not read.
4. `x^k ≠ a` counted as found if the source mentioned `a` anywhere.

All four are fixed and tested. Re-checking all 587 verified sentences in my library with the new rules found no other
wrong formula. The first version of the fix also rejected a true sentence ("if d[v][v] < 0 there is a negative cycle",
where the source says it is *initially* 0), so an equation no longer rules out an inequality.

## Sources are saved word for word

Articles are stored unchanged and no model edits them. Generated notes are never used as evidence, so Michael cannot
cite itself. An overview is replaced only when the new version verifies at least as many sentences as the old one.

## One backend, many front ends

Obsidian, the dashboard, the browser extension and the MCP server are thin clients of one local API. The models take
gigabytes, so they are loaded once. **Cost:** if the backend is down, nothing works, so the clients start it or say so.

## The browser card appears before the answer

The extension first waited for the backend, and on a busy laptop the card never came. Now the card always appears at
the reading time and fills in within five seconds, or offers to save the page for later.

## Long jobs stay out of the way

Library builds run below normal priority, save after every item and can resume. Before that, an overnight job resumed
during the day and took the whole CPU.

"""A general Kannada word language model for CTC beam search (round v7), built locally.

Source: Kannada Wikipedia, wikimedia/wikipedia 20231101.kn (CC BY-SA 4.0), one parquet file,
SHA-256 48cf7050... (checked below). NO project text is used: not the templates, not gold,
not the drug lexicon. The model only knows how general written Kannada strings words together.

Interpolated Kneser-Ney trigram (one discount per order, D = 0.75), written as an ARPA file
that ctc-beam-decoder's bundled KenLM reads. Words: Kannada-script tokens after the project's
comparison normalisation; vocabulary = words seen at least MIN_COUNT times; trigrams seen once
are pruned.

    uv run python -m integration.kn_lm      # -> ~/.maatumitra/runtime/lm/kn-wiki-3gram.arpa
"""

from __future__ import annotations

import hashlib
import math
import os
from collections import Counter
from pathlib import Path

import regex

from m7_eval.textnorm import compare_norm

LM_DIR = Path(os.environ.get("USERPROFILE", Path.home())) / ".maatumitra/runtime/lm"
SOURCE = LM_DIR / "knwiki-20231101/train-00000-of-00001.parquet"
SOURCE_SHA256 = "48cf705042fa685b649a83d802b760387803a01fc57393f77a759e48fdb31845"
ARPA = LM_DIR / "kn-wiki-3gram.arpa"
MIN_COUNT = 3
D = 0.75
SENT = regex.compile(r"[.!?।\n]+")
WORD = regex.compile(r"^[\u0C80-\u0CFF]+$")


def sentences():
    import pyarrow.parquet as pq

    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError("Wikipedia source file changed")
    for text in pq.read_table(SOURCE, columns=["text"]).column("text").to_pylist():
        for s in SENT.split(text):
            words = [w for w in compare_norm(s).split() if WORD.match(w)]
            if len(words) >= 2:
                yield words


def build(out: Path = ARPA) -> Path:
    uni = Counter()
    for ws in sentences():
        uni.update(ws)
    vocab = {w for w, c in uni.items() if c >= MIN_COUNT}
    tri, bi = Counter(), Counter()
    for ws in sentences():
        seq = ["<s>"] + [w if w in vocab else "<unk>" for w in ws] + ["</s>"]
        bi.update(zip(seq, seq[1:], strict=False))  # noqa: RUF007
        tri.update(zip(seq, seq[1:], seq[2:], strict=False))
    # continuation counts, from ALL trigrams (before pruning)
    n1_bi_left = Counter()  # N1+(. v w) for bigram (v,w)
    for _u, v, w in tri:
        n1_bi_left[(v, w)] += 1
    tri = Counter({k: c for k, c in tri.items() if c >= 2 and "<unk>" not in k[1:]})
    for v, w in bi:  # bigrams that start a sentence have no left context in trigrams
        if v == "<s>":
            n1_bi_left[(v, w)] = max(n1_bi_left[(v, w)], bi[(v, w)])
    n1_uni_left = Counter(w for (_, w) in bi)
    total_uni = sum(n1_uni_left.values())
    words = sorted(vocab | {"</s>", "<unk>"})
    p1 = {w: max(n1_uni_left[w], 1) / total_uni for w in words}

    ctx2_total, ctx2_types = Counter(), Counter()
    for (v, _w), c in n1_bi_left.items():
        ctx2_total[v] += c
        ctx2_types[v] += 1
    p2, bow1 = {}, {}
    for (v, w), c in n1_bi_left.items():
        if w not in p1:
            continue
        gamma = D * ctx2_types[v] / ctx2_total[v]
        p2[(v, w)] = max(c - D, 0) / ctx2_total[v] + gamma * p1[w]
    for v in ctx2_total:
        bow1[v] = D * ctx2_types[v] / ctx2_total[v]

    ctx3_types = Counter()
    for u, v, _ in tri:
        ctx3_types[(u, v)] += 1
    p3, bow2 = {}, {}
    for (u, v, w), c in tri.items():
        if (v, w) not in p2:
            continue
        denom = bi[(u, v)]
        gamma = D * ctx3_types[(u, v)] / denom
        p3[(u, v, w)] = max(c - D, 0) / denom + gamma * p2[(v, w)]
    for u, v in ctx3_types:
        bow2[(u, v)] = D * ctx3_types[(u, v)] / bi[(u, v)]

    def lg(x: float) -> str:
        return f"{math.log10(x):.6f}"

    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"\\data\\\nngram 1={len(words) + 1}\nngram 2={len(p2)}\nngram 3={len(p3)}\n\n")
        fh.write("\\1-grams:\n")
        fh.write(f"-99\t<s>\t{lg(bow1.get('<s>', 1.0))}\n")
        for w in words:
            b = bow1.get(w)
            fh.write(f"{lg(p1[w])}\t{w}" + (f"\t{lg(b)}\n" if b else "\n"))
        fh.write("\n\\2-grams:\n")
        for (v, w), p in p2.items():
            b = bow2.get((v, w))
            fh.write(f"{lg(p)}\t{v} {w}" + (f"\t{lg(b)}\n" if b else "\n"))
        fh.write("\n\\3-grams:\n")
        for (u, v, w), p in p3.items():
            fh.write(f"{lg(p)}\t{u} {v} {w}\n")
        fh.write("\n\\end\\\n")
    print(f"vocab {len(words)}, bigrams {len(p2)}, trigrams {len(p3)} -> {out}")
    return out


if __name__ == "__main__":
    build()

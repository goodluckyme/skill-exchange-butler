#!/usr/bin/env python3
"""Generate the deterministic mock libraries (see src/mockgen.py).

Default: print a summary only, write nothing.
--out DIR: materialize lib-a/ and lib-b/ SKILL.md trees plus a
manifest.json under DIR. The planted "secrets" in lib-b are obviously
fake seed-derived strings for the sanitize demo; do not commit a
generated tree to a public repo (it is gitignored as mock-large/).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.mockgen import generate  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--common", type=int, default=170)
    ap.add_argument("--diverged", type=int, default=25)
    ap.add_argument("--only-a", type=int, default=70)
    ap.add_argument("--only-b", type=int, default=150)
    ap.add_argument("--leaky", type=int, default=6)
    ap.add_argument("--review", type=int, default=18)
    ap.add_argument("--out", type=Path, default=None,
                    help="write lib-a/ lib-b/ trees + manifest.json here")
    args = ap.parse_args()

    mock = generate(seed=args.seed, common=args.common,
                    diverged=args.diverged, only_a=args.only_a,
                    only_b=args.only_b, leaky=args.leaky, review=args.review)
    a, b = mock["a"], mock["b"]
    print(f"seed={args.seed} A={len(a)} B={len(b)} "
          f"common={len(set(a) & set(b))} only-A={len(set(a) - set(b))} "
          f"only-B={len(set(b) - set(a))} "
          f"planted leaky={len(mock['planted']['leaky'])} "
          f"review={len(mock['planted']['review'])}")

    if args.out:
        for lib, texts in (("lib-a", a), ("lib-b", b)):
            for name, text in sorted(texts.items()):
                path = args.out / lib / name / "SKILL.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
        manifest = {"seed": args.seed, "a": sorted(a), "b": sorted(b),
                    "planted": mock["planted"]}
        (args.out / "manifest.json").write_text(json.dumps(manifest, indent=1))
        print(f"wrote {args.out}/lib-a, {args.out}/lib-b, manifest.json "
              "(fake planted secrets inside; do not commit)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

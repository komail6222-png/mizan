"""Build the static Hugging Face Space: the GitHub Pages site, with links that static hosting can open, and its card.

python scripts/build_hf_space.py [--out var/hf-space] [--expected-key FINGERPRINT]

The site is built by scripts/build_site.py, with all of its checks. Static Spaces do not serve a folder's index.html
(report/visa/ leads to a 404), so a relative link to a folder is rewritten to name it: report/visa/index.html. Only the
introduction has such links; every other file stays byte for byte as build_site.py wrote it. README.md, the Space's
card, is site/hf-space.md with its figures filled from reports/, like the introduction's.

The script writes files only; uploading them is the operator's step.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402
from mizan.core.contract import strict_load  # noqa: E402

CARD = ROOT / "site/hf-space.md"
# A link to a relative folder, with any query or fragment: not a URL with a scheme, //host, /root or #fragment.
FOLDER_LINK = re.compile(r'(<a\b[^>]*?\bhref=")(?![a-z][a-z0-9+.-]*:|/|#)([^"?#]*/)((?:[?#][^"]*)?")', re.I)


def explicit_index(text):
    return FOLDER_LINK.sub(r"\1\2index.html\3", text)


def space_card(figures):
    card = re.sub(r"\{\{(\w+)\}\}", lambda m: figures[m.group(1)], CARD.read_text(encoding="utf-8"))
    if "{{" in card:
        build_site.fail("site/hf-space.md has an unfilled placeholder")
    return card


def build(out, expected_key=build_site.PINNED_KEY):
    out = Path(out)
    build_site.build(out, expected_key)
    for page in sorted(out.rglob("*.html")):
        text = page.read_bytes().decode("utf-8")
        explicit = explicit_index(text)
        if explicit != text:
            page.write_bytes(explicit.encode("utf-8"))
            print(f"{page.relative_to(out)}: folder links now name index.html")
    (out / ".nojekyll").unlink()
    card = space_card(build_site.facts(strict_load(build_site.PACKET.read_bytes())))
    (out / "README.md").write_bytes(card.encode("utf-8"))
    print(f"README.md <- site/hf-space.md; Space written to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=ROOT / "var/hf-space")
    parser.add_argument("--expected-key", default=build_site.PINNED_KEY,
                        help="SHA-256 fingerprint of the publisher key (default: the pinned exhibit key)")
    args = parser.parse_args()
    build(args.out, args.expected_key)

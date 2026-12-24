import argparse
from functools import partial

from .core import C, run
from .inputs import check
from .prepare import prepare


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="stage", required=True)
    sub.add_parser("check")
    sub.add_parser("sample")
    p = sub.add_parser("prepare")
    p.add_argument("--months", nargs="+", choices=C["months"][:2], default=C["months"][:2])
    args = parser.parse_args()
    if args.stage == "check":
        run("check", check)
    elif args.stage == "sample":
        run("sample", partial(prepare, months=(1,), mode="sample"))
    elif args.stage == "prepare":
        months = sorted({int(m[-2:]) for m in args.months})
        run("prepare", partial(prepare, months=months))


if __name__ == "__main__":
    main()

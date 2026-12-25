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
    sub.add_parser("report")
    sub.add_parser("calibrate")
    sub.add_parser("freeze")
    sub.add_parser("rehearse")
    sub.add_parser("evaluate").add_argument("--frozen", action="store_true", required=True)
    sub.add_parser("train").add_argument("--study", choices=["schedule","rotation"], required=True)
    from .audit import audit, causes
    from .rotations import rotations
    steps = dict(audit=audit, rotations=rotations, causes=causes)
    for stage in steps:
        sub.add_parser(stage).add_argument("--split", choices=["development"], default="development")
    p = sub.add_parser("prepare")
    p.add_argument("--months", nargs="+", choices=C["months"][:2], default=C["months"][:2])
    args = parser.parse_args()
    if args.stage == "report":
        from .reporting import report
        return run("report", report)
    if args.stage in ["freeze","rehearse","evaluate"]:
        from .lock import freeze, evaluate
        from .evaluation import rehearsal
        return run(args.stage, {"freeze":freeze,"evaluate":evaluate,"rehearse":rehearsal}[args.stage])
    if args.stage == "calibrate":
        from .calibration import calibrate
        return run("calibrate", calibrate)
    if args.stage == "train":
        from .models import train
        return run(args.study, partial(train, study=args.study))
    if args.stage in steps:
        return run(args.stage, steps[args.stage])
    if args.stage == "check":
        run("check", check)
    elif args.stage == "sample":
        run("sample", partial(prepare, months=(1,), mode="sample"))
    elif args.stage == "prepare":
        months = sorted({int(m[-2:]) for m in args.months})
        run("prepare", partial(prepare, months=months))


if __name__ == "__main__":
    main()

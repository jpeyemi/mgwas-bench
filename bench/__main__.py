"""Command line: python -m bench <command> ..."""
from __future__ import annotations

import argparse
import sys

from . import data as D
from . import methods as MM


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m bench")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("data", help="convert Zenodo data, build PanX tiers, or verify checksums")
    s.add_argument("action", choices=["convert", "panx", "verify"])
    s.add_argument("--species", nargs="*", help="PanX species (default: all 11)")
    s.add_argument("--scenarios", nargs="*", help="plasmode cogain hardnull joint (default: all)")
    s.add_argument("--force", action="store_true", help="rebuild existing PanX datasets")

    s = sub.add_parser("list", help="list methods and pinned versions")

    s = sub.add_parser("env", help="create the conda environment for a method")
    s.add_argument("methods", nargs="+")
    s.add_argument("--force", action="store_true")

    s = sub.add_parser("run", help="run methods on a tier and score them")
    s.add_argument("methods", nargs="+", help="method names, or 'all'")
    s.add_argument("--tier", default="smoke")
    s.add_argument("--datasets", nargs="*", help="subset of dataset ids, e.g. msprime_0/es5")
    s.add_argument("--threads", type=int)
    s.add_argument("--prefix", help="use this existing environment instead of building one")
    s.add_argument("--keep", action="store_true", help="keep the work directory")
    s.add_argument("--shard", help="K/N: run only slice K (0-based) of N of each dataset's pairs")
    s.add_argument("--no-score", action="store_true", help="skip scoring (cluster array tasks)")

    s = sub.add_parser("merge", help="combine finished shards, then score")
    s.add_argument("methods", nargs="+")
    s.add_argument("--tier", default="full")

    s = sub.add_parser("tasks", help="write the cluster task table for a tier")
    s.add_argument("methods", nargs="+", help="method names, or 'all'")
    s.add_argument("--tier", default="full")
    s.add_argument("--todo", action="store_true", help="only tasks without a finished result")

    s = sub.add_parser("score", help="re-score raw results")
    s.add_argument("methods", nargs="+")
    s.add_argument("--tier", default="smoke")

    s = sub.add_parser("report", help="aggregate scores and build the site")
    s.add_argument("--tiers", nargs="*", default=["quick", "full"])

    s = sub.add_parser("check-releases", help="look for newer upstream releases")
    s.add_argument("--write", action="store_true", help="bump method.yaml versions")
    s.add_argument("--json", help="write the list of updates to this file")

    a = ap.parse_args(argv)
    if a.cmd == "data":
        if a.action == "convert":
            D.convert_from_zenodo()
        elif a.action == "panx":
            from . import panx
            sp = a.species or D.load_tiers()["panx-plasmode"]["species"]
            panx.build(sp, a.scenarios or panx.SCENARIOS, force=a.force)
        else:
            bad = D.verify_manifest()
            print("all files match manifest" if not bad else "\n".join(["MISMATCH:"] + bad))
            return 1 if bad else 0
    elif a.cmd == "list":
        for n in MM.all_methods():
            m = MM.Method.load(n)
            print(f"{n:14s} {m.version:12s} {m.upstream.get('source')}:{m.upstream.get('package', m.upstream.get('repo'))}")
    elif a.cmd == "env":
        for n in (MM.all_methods() if a.methods == ["all"] else a.methods):
            print(MM.ensure_env(MM.Method.load(n), a.force))
    elif a.cmd in ("run", "score"):
        names = MM.all_methods() if a.methods == ["all"] else a.methods
        failed = 0
        for n in names:
            m = MM.Method.load(n)
            if not m.runs_tier(a.tier):
                print(f"skip {n}: not enabled for tier {a.tier}")
                continue
            if a.cmd == "run":
                shard = tuple(int(x) for x in a.shard.split("/")) if a.shard else None
                df = MM.run_method(n, a.tier, a.datasets, a.threads, a.prefix, a.keep, shard,
                                   score=not a.no_score)
                if a.no_score:
                    continue
            else:
                df = MM.score_method(n, a.tier)
            failed += int((df.status != "ok").sum()) if len(df) else 1
            cols = [c for c in ("label", "dataset", "status", "recall_BH@0.05", "fdp_BH@0.05",
                                "null_fpr@0.05", "avg_precision", "wall_s") if c in df]
            if len(df):
                print(df[cols].to_string(index=False, float_format=lambda x: f"{x:.3g}"))
        return 1 if failed else 0
    elif a.cmd == "merge":
        names = MM.all_methods() if a.methods == ["all"] else a.methods
        for n in names:
            left = MM.merge_shards(n, a.tier)
            df = MM.score_method(n, a.tier)
            ok = int((df.status == "ok").sum()) if len(df) else 0
            print(f"{n}: {ok} dataset rows scored" + (f"; incomplete: {', '.join(left)}" if left else ""))
    elif a.cmd == "tasks":
        names = MM.all_methods() if a.methods == ["all"] else a.methods
        print("method\tdataset\tshard\tcpus\tmem_gb\thours")
        for n in names:
            m = MM.Method.load(n)
            if not m.runs_tier(a.tier):
                continue
            k = m.shards(a.tier)
            h = m.hpc
            todo = []   # (dataset, shard)
            for ds in D.tier_datasets(a.tier):
                for i in range(k):
                    sh = (i, k) if k > 1 else None
                    if a.todo and (MM.raw_path(a.tier, m, ds, sh).with_suffix(".json").exists()
                                   or MM.raw_path(a.tier, m, ds).with_suffix(".json").exists()):
                        continue
                    todo.append((ds, f"{i}/{k}" if sh else "-"))
            # short tasks are grouped so each cluster job runs long enough (hpc.batch per task)
            b = int(h.get("batch", 1)) if k == 1 else 1
            for j in range(0, len(todo), b):
                grp = todo[j:j + b]
                print(f"{n}\t{','.join(d for d, _ in grp)}\t{grp[0][1]}\t{h.get('cpus', m.threads)}\t"
                      f"{h.get('mem_gb', 8)}\t{h.get('hours', 2)}")
    elif a.cmd == "report":
        from . import report
        report.build(a.tiers)
    elif a.cmd == "check-releases":
        from . import releases
        return releases.main(write=a.write, json_out=a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())

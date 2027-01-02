"""Command line: load data, ask questions, investigate and run evals."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from nyc_data_agent.agent import MODES, Agent, Result, Step
from nyc_data_agent.consistency import check_single_number_answer
from nyc_data_agent.db import Database, Limits, QueryError
from nyc_data_agent.investigation import DEFAULT_YEAR, METHOD, SOURCE, investigate_noise
from nyc_data_agent.models import DEFAULT_MLX_MODEL, load_model

DEFAULT_DATA = Path("data")
DEFAULT_QUESTIONS = Path("evals/questions.toml")
DEFAULT_RESULTS = Path("results")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="nyc-agent", description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA, help="data folder (default: data)")
    env = Limits.from_env()
    p.add_argument("--memory-limit", default=env.memory,
                   help=f"most memory DuckDB may use before spilling to disk (default {env.memory}, "
                        "or NYC_AGENT_MEMORY_LIMIT)")
    p.add_argument("--threads", type=int, default=env.threads,
                   help=f"DuckDB threads (default {env.threads}, or NYC_AGENT_THREADS)")
    sub = p.add_subparsers(dest="cmd", required=True)

    lp = sub.add_parser("load", help="download NYC Open Data and build data/nyc.duckdb")
    lp.add_argument("--since", type=dt.date.fromisoformat,
                    help="first date for 311 and NYPD rows (default: Jan 1 two years back)")
    lp.add_argument("--refresh", action="store_true", help="download again even if cached")
    lp.add_argument("--only", nargs="*", help="only download and rebuild these tables")

    sub.add_parser("tables", help="list the loaded tables")

    ap = sub.add_parser("ask", help="ask a question (no question: interactive)")
    ap.add_argument("question", nargs="?")
    _model_args(ap)
    ap.add_argument("--verbose", "-v", action="store_true", help="show every tool call")

    ip = sub.add_parser("investigate-noise", help="check how two addresses affect the 311 noise ranking")
    ip.add_argument("--year", type=int, default=DEFAULT_YEAR)

    wp = sub.add_parser("serve", help="a web page for asking questions")
    _model_args(wp)
    wp.add_argument("--host", default="127.0.0.1",
                    help="address to listen on (default 127.0.0.1; the page has no login)")
    wp.add_argument("--port", type=int, default=8000)
    wp.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                    help="another name the page is opened under, e.g. a Tailscale name (repeatable; "
                         "IP addresses, localhost and this machine's name always work)")

    ep = sub.add_parser("eval", help="run, report or inspect the question set")
    esub = ep.add_subparsers(dest="eval_cmd", required=True)
    rp = esub.add_parser("run", help="run every question through one model and mode")
    _model_args(rp)
    rp.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    rp.add_argument("--only", nargs="*", help="question ids to run")
    rp.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    rp.add_argument("--phrasings", type=int,
                    help="templated questions: ask only the first n wordings of each (default: all)")
    rp.add_argument("--sample", type=int, help="run only this many randomly chosen question groups")
    rp.add_argument("--seed", type=int, default=0, help="random seed for --sample (default 0)")
    rp.add_argument("--repeats", type=int, default=1,
                    help="run the whole set this many times, one result file per run")
    rp.add_argument("--checkpoint", type=Path,
                    help="append each graded question here and skip those already in it, so "
                         "the same command resumes a stopped run (one run only)")
    sp = esub.add_parser("report", help="summarize result files as a markdown table")
    sp.add_argument("files", nargs="*", type=Path)
    tp = esub.add_parser("stats", help="confidence intervals, consistency and paired comparisons")
    tp.add_argument("files", nargs="*", type=Path)
    tp.add_argument("--by", default="skill", help="breakdown field: skill or level (default skill)")
    tp.add_argument("--compare", action="store_true",
                    help="also compare every pair of configs on their shared questions")
    gp = esub.add_parser("regrade", help="grade stored answers again against the current questions")
    gp.add_argument("files", nargs="+", type=Path)
    gp.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    gp.add_argument("--out", type=Path, required=True, help="folder for the regraded copies")
    cp = esub.add_parser("rescore", help="add format-repaired grades to older result files")
    cp.add_argument("files", nargs="+", type=Path)
    cp.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    fp = esub.add_parser("refs", help="print each reference query and its answer on your data")
    fp.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    fp.add_argument("--phrasings", type=int, default=1,
                    help="templated questions: show the first n wordings (default 1)")
    fp.add_argument("--check", action="store_true",
                    help="print only references that fail, return no rows, or return only zero or NULL")

    args = p.parse_args(argv)
    if args.cmd == "load":
        return _load(args)
    if args.cmd == "eval" and args.eval_cmd == "report":
        return _report(args)
    if args.cmd == "eval" and args.eval_cmd == "stats":
        return _stats(args)
    db = Database(args.data / "nyc.duckdb", limits=Limits(args.memory_limit, args.threads))
    if args.cmd == "tables":
        from nyc_data_agent.tools import Tools

        print(Tools(db).list_tables())
        return 0
    if args.cmd == "ask":
        return _ask(args, db)
    if args.cmd == "investigate-noise":
        with db:
            return _investigate_noise(args.year, db)
    if args.cmd == "serve":
        return _serve(args, db)
    if args.eval_cmd == "run":
        return _eval_run(args, db)
    if args.eval_cmd == "rescore":
        return _rescore(args, db)
    if args.eval_cmd == "regrade":
        return _regrade(args, db)
    return _refs(args, db)


def _model_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--model", default=f"mlx:{DEFAULT_MLX_MODEL}",
                   help="mlx:<hf-id> (local, Apple Silicon) or llm:<name> (the llm CLI), "
                        f"default mlx:{DEFAULT_MLX_MODEL}")
    p.add_argument("--mode", choices=MODES, default="agent")
    p.add_argument("--price-in", type=float, help="USD per million input tokens")
    p.add_argument("--price-out", type=float, help="USD per million output tokens")
    p.add_argument("--llm-arg", action="append", default=[],
                   help="extra argument for the llm CLI, repeatable (e.g. --llm-arg=-o ...)")


def _model(args: argparse.Namespace):
    return load_model(args.model, args.price_in, args.price_out, args.llm_arg)


def _load(args: argparse.Namespace) -> int:
    from nyc_data_agent.load import load_all

    counts = load_all(args.data, since=args.since, refresh=args.refresh,
                      only=set(args.only) if args.only else None,
                      limits=Limits(args.memory_limit, args.threads))
    for name, n in counts.items():
        print(f"{name}: {n:,} rows")
    print(f"Built {args.data / 'nyc.duckdb'}")
    return 0


def _print_result(r: Result) -> None:
    if r.kind == "none":
        print(f"No answer ({r.stopped or 'the model never called answer'}).")
        if r.text:
            print(r.text)
    else:
        check = check_single_number_answer(r)
        if check is not None and check.status == "mismatch":
            print(check.actual_value)
            print(f"\nWarning: {check.message}")
            print(f"Raw model output: {r.text}")
        else:
            print(r.text or f"({r.kind})")
    if r.sql:
        print("\nSQL:\n" + r.sql)
        if r.rows is not None:
            print("\n" + r.rows.as_text())
        if r.sql_error:
            print(f"\nThe query failed: {r.sql_error}")
    toks = f", {r.input_tokens:,} in / {r.output_tokens or 0:,} out tokens" if r.input_tokens else ""
    print(f"\n[{r.model}, {r.mode}, {len(r.steps)} steps, {r.seconds:.1f}s{toks}]")


def _ask(args: argparse.Namespace, db: Database) -> int:
    def show(step: Step) -> None:
        if args.verbose and step.tool and step.tool != "answer":
            print(f"> {step.tool}\n{(step.observation or '')[:1500]}\n", file=sys.stderr)

    agent = Agent(_model(args), db, mode=args.mode, on_step=show)
    if args.question:
        _print_result(agent.ask(args.question))
        return 0
    print("Ask about NYC 311, restaurant inspections, NYPD complaints, street trees or ZIP areas.")
    print("Empty line to quit.")
    while True:
        try:
            q = input("\n? ").strip()
        except EOFError:
            return 0
        if not q:
            return 0
        _print_result(agent.ask(q))


def _investigate_noise(year: int, db: Database) -> int:
    try:
        report = investigate_noise(db, year)
    except (QueryError, ValueError) as e:
        print(f"Noise investigation failed: {e}", file=sys.stderr)
        return 1
    print(f"NYC 311 noise complaints in {year}")
    print(report.summary)
    print(report.date_note)
    print(f"Source: {SOURCE}")
    if report.loaded_at:
        print(f"Database loaded: {report.loaded_at}")
    print(METHOD)
    if report.ranking.rows:
        print("\nBorough         Reported (rank)     After exclusion (rank)")
        for borough, reported, adjusted, _, before_rank, after_rank in report.ranking.rows:
            adjusted_rank = f"#{after_rank}" if after_rank is not None else "—"
            print(f"{borough.title():<15} {reported:>8,} (#{before_rank}) {adjusted:>20,} ({adjusted_rank})")
        sites = report.ranking.rows[0][3] or []
        if sites:
            print("\nExcluded addresses and their counts")
            for site in sites:
                print(f"  {site['address']}  {site['complaints']:,}")
    print(f"\nRanking SQL\n{report.ranking.sql}\n\nDate coverage SQL\n{report.coverage.sql}")
    return 0


def _serve(args: argparse.Namespace, db: Database) -> int:
    from nyc_data_agent.web import make_server

    server = make_server(Agent(_model(args), db, mode=args.mode), args.host, args.port, args.allow_host)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"Listening on {args.host}. The page has no login, so anyone who can reach it can ask questions.",
              file=sys.stderr)
    print(f"Open http://{'localhost' if args.host in ('127.0.0.1', '::1') else args.host}:{args.port}/ "
          "(Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def _eval_run(args: argparse.Namespace, db: Database) -> int:
    from nyc_data_agent.evals.runner import load_questions, report_markdown, run_eval, sample_groups

    questions = load_questions(args.questions, phrasings=args.phrasings)
    qset = args.questions.stem
    if args.only:
        questions = [q for q in questions if q.id in set(args.only)]
        qset += "-only"
    if args.sample:
        # Sample from every group, skipped ones included, so a skip doesn't change
        # which groups a seed picks; then drop the skipped ones.
        keep = {q.id for q in questions}
        every = load_questions(args.questions, phrasings=args.phrasings, keep_skipped=True)
        if args.only:
            every = [q for q in every if q.id in set(args.only)]
        questions = [q for q in sample_groups(every, args.sample, args.seed) if q.id in keep]
        qset += f"-sample{args.sample}s{args.seed}"
    if args.phrasings:
        qset += f"-p{args.phrasings}"

    def show(rec: dict) -> None:
        mark = "pass" if rec["passed"] else f"miss ({rec['miss']})"
        if not rec["passed"] and rec.get("repaired_passed"):
            mark += ", passes after format repair"
        print(f"{rec['id']} L{rec['level']} {mark}  {rec['seconds']:.1f}s", flush=True)

    if args.checkpoint and args.repeats > 1:
        print("--checkpoint works with one run at a time; leave out --repeats.")
        return 2
    model = _model(args)
    summaries = []
    for run in range(args.repeats):
        if args.repeats > 1:
            print(f"--- run {run + 1} of {args.repeats}")
        _, summary, path = run_eval(model, db, questions, args.mode, args.out, on_record=show,
                                    run=run, question_set=qset, checkpoint=args.checkpoint)
        summaries.append(summary)
        print(f"Wrote {path}")
    print()
    print(report_markdown(summaries))
    return 0


def _stats(args: argparse.Namespace) -> int:
    import itertools

    from nyc_data_agent.evals.stats import compare, compare_report, load_configs, report

    files = args.files or sorted(DEFAULT_RESULTS.glob("*.jsonl"))
    configs = load_configs(files)
    if not configs:
        print("No result files. Run `nyc-agent eval run` first.")
        return 1
    print(report(configs, by=args.by))
    if args.compare and len(configs) > 1:
        pairs = [compare(a, b) for a, b in itertools.combinations(configs, 2)
                 if a.question_set == b.question_set]
        if pairs:
            print()
            print(compare_report(pairs))
    return 0


def _regrade(args: argparse.Namespace, db: Database) -> int:
    """Grade every stored answer again, after a question or reference changes.

    No model is called: each record keeps the reply's kind, text and final SQL.
    Copies go to --out with the same file names; the originals stay as they were.
    """
    import json

    from nyc_data_agent.evals.grader import grade
    from nyc_data_agent.evals.runner import load_questions, summarize

    questions = {q.id: q for q in load_questions(args.questions)}
    # A group taken out of the set (a false premise, say) leaves the file too.
    # Only skipped groups are dropped; any other unknown id is kept as it was.
    skipped = {q.id for q in load_questions(args.questions, keep_skipped=True)} - set(questions)
    args.out.mkdir(parents=True, exist_ok=True)
    for path in args.files:
        lines = [json.loads(x) for x in path.read_text().strip().splitlines()]
        recs = [r for r in lines if "id" in r]
        dropped = [r["id"] for r in recs if r["id"] in skipped]
        recs = [r for r in recs if r["id"] not in skipped]
        changed = [f"{i} dropped: no longer in the question set" for i in dropped]
        for rec in recs:
            q = questions.get(rec["id"])
            if q is None or rec.get("error"):
                continue
            res = Result(question=q.question, mode="", model="", kind=rec.get("kind") or "none",
                         text=rec.get("text") or "", sql=rec.get("sql"))
            g = grade(q, res, db)
            if g.passed != rec["passed"]:
                changed.append(f"{rec['id']} {'pass' if rec['passed'] else 'miss'} -> "
                               f"{'pass' if g.passed else 'miss'}")
            rec.update(passed=g.passed, miss=g.miss,
                       detail=rec.get("detail", "") if res.kind == "none" else g.detail)
            if rec.get("repaired") and not g.passed and q.answerable:
                fixed = Result(question=q.question, mode="", model="", kind="answer", text="",
                               sql=rec.get("repaired_sql"))
                rg = grade(q, fixed, db)
                rec.update(repaired_passed=rg.passed, repaired_miss=rg.miss)
            else:
                rec["repaired_passed"] = g.passed
        old = next((r["summary"] for r in lines if "summary" in r), {})
        summary = {**old, **summarize(recs, model=old.get("model", ""), mode=old.get("mode", ""))}
        summary["regraded"] = True
        out = args.out / path.name
        out.write_text("".join(json.dumps(r, default=str) + "\n" for r in recs + [{"summary": summary}]))
        print(f"{path.name}: {old.get('passed')} -> {summary['passed']} passed")
        for c in changed:
            print(f"  {c}")
    return 0


def _rescore(args: argparse.Namespace, db: Database) -> int:
    """Add format-repaired grades to result files written before they existed."""
    import json

    from nyc_data_agent.evals.grader import grade
    from nyc_data_agent.evals.repair import repaired_answer
    from nyc_data_agent.evals.runner import load_questions

    questions = {q.id: q for q in load_questions(args.questions)}
    for path in args.files:
        lines = [json.loads(x) for x in path.read_text().strip().splitlines()]
        fixed = 0
        for rec in lines:
            if "id" not in rec:
                continue
            rec.setdefault("repaired_passed", rec["passed"])
            rec.setdefault("repaired", False)
            q = questions.get(rec["id"])
            if rec["passed"] or rec.get("kind") != "none" or q is None:
                continue
            replies = rec.get("replies") or [rec.get("text") or ""]
            res = repaired_answer(replies, q.question, "", "")
            if res is None:
                continue
            g = grade(q, res, db)
            rec.update(repaired=True, repaired_passed=g.passed, repaired_miss=g.miss,
                       repaired_sql=res.sql)
            fixed += g.passed
        for rec in lines:
            if "summary" in rec:
                recs = [r for r in lines if "id" in r]
                rec["summary"]["repaired_passed"] = sum(bool(r["repaired_passed"]) for r in recs)
        path.write_text("".join(json.dumps(r, default=str) + "\n" for r in lines))
        print(f"{path}: {fixed} more pass after format repair")
    return 0


def _report(args: argparse.Namespace) -> int:
    from nyc_data_agent.evals.runner import read_summaries, report_markdown

    files = args.files or sorted(DEFAULT_RESULTS.glob("*.jsonl"))
    if not files:
        print("No result files. Run `nyc-agent eval run` first.")
        return 1
    print(report_markdown(read_summaries(files)))
    return 0


def _refs(args: argparse.Namespace, db: Database) -> int:
    from nyc_data_agent.evals.runner import load_questions

    flagged = 0
    for q in load_questions(args.questions, phrasings=args.phrasings):
        if not q.answerable:
            if not args.check:
                print(f"## {q.id} (level {q.level}) {q.question}")
                print(f"Expected: {q.expect}\n")
            continue
        try:
            res = db.query(q.sql or "", row_limit=50)
            problem = _ref_problem(res)
            body = res.as_text(max_rows=50)
        except QueryError as e:
            problem, body = "query failed", f"Reference query failed: {e}"
        if args.check and not problem:
            continue
        flagged += bool(problem)
        print(f"## {q.id} (level {q.level}) {q.question}")
        if problem:
            print(f"Problem: {problem}")
        if q.note:
            print(f"Note: {q.note}")
        print(q.sql)
        print(body)
        print()
    if args.check:
        print(f"{flagged} reference(s) flagged.")
    return 0


def _ref_problem(res) -> str | None:
    if not res.rows:
        return "no rows"
    values = [v for row in res.rows for v in row]
    if all(v is None or v == 0 for v in values):
        return "only zero or NULL"
    return None


if __name__ == "__main__":
    raise SystemExit(main())


"""Command line: load data, ask questions, run and report evals."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from nyc_data_agent.agent import MODES, Agent, Result, Step
from nyc_data_agent.db import Database, Limits, QueryError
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

    wp = sub.add_parser("serve", help="a web page for asking questions")
    _model_args(wp)
    wp.add_argument("--host", default="127.0.0.1",
                    help="address to listen on (default 127.0.0.1; the page has no login)")
    wp.add_argument("--port", type=int, default=8000)

    ep = sub.add_parser("eval", help="run, report or inspect the question set")
    esub = ep.add_subparsers(dest="eval_cmd", required=True)
    rp = esub.add_parser("run", help="run every question through one model and mode")
    _model_args(rp)
    rp.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    rp.add_argument("--only", nargs="*", help="question ids to run")
    rp.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    sp = esub.add_parser("report", help="summarize result files as a markdown table")
    sp.add_argument("files", nargs="*", type=Path)
    fp = esub.add_parser("refs", help="print each reference query and its answer on your data")
    fp.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)

    args = p.parse_args(argv)
    if args.cmd == "load":
        return _load(args)
    if args.cmd == "eval" and args.eval_cmd == "report":
        return _report(args)
    db = Database(args.data / "nyc.duckdb", limits=Limits(args.memory_limit, args.threads))
    if args.cmd == "tables":
        from nyc_data_agent.tools import Tools

        print(Tools(db).list_tables())
        return 0
    if args.cmd == "ask":
        return _ask(args, db)
    if args.cmd == "serve":
        return _serve(args, db)
    if args.eval_cmd == "run":
        return _eval_run(args, db)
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
        print(r.text or f"({r.kind})")
    if r.sql:
        print("\nSQL:\n" + r.sql)
        if r.rows is not None:
            print("\n" + r.rows.as_text())
        if r.sql_error:
            print(f"\nThe query failed: {r.sql_error}")
    toks = f", {r.input_tokens:,} in / {r.output_tokens:,} out tokens" if r.input_tokens else ""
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


def _serve(args: argparse.Namespace, db: Database) -> int:
    from nyc_data_agent.web import make_server

    server = make_server(Agent(_model(args), db, mode=args.mode), args.host, args.port)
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
    from nyc_data_agent.evals.runner import load_questions, report_markdown, run_eval

    questions = load_questions(args.questions)
    if args.only:
        questions = [q for q in questions if q.id in set(args.only)]

    def show(rec: dict) -> None:
        mark = "pass" if rec["passed"] else f"miss ({rec['miss']})"
        print(f"{rec['id']} L{rec['level']} {mark}  {rec['seconds']:.1f}s", flush=True)

    _, summary, path = run_eval(_model(args), db, questions, args.mode, args.out, on_record=show)
    print()
    print(report_markdown([summary]))
    print(f"\nWrote {path}")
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

    for q in load_questions(args.questions):
        print(f"## {q.id} (level {q.level}) {q.question}")
        if q.note:
            print(f"Note: {q.note}")
        if not q.answerable:
            print(f"Expected: {q.expect}\n")
            continue
        print(q.sql)
        try:
            print(db.query(q.sql or "", row_limit=50).as_text(max_rows=50))
        except QueryError as e:
            print(f"Reference query failed: {e}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


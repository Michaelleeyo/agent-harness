"""Command-line interface for agent-harness."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from agent_harness import acceptance, client_config, experience, guidance, impact, knowledge, paths, runner, tasks


def _print_json(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-harness",
        description="Deterministic engineering harness for coding agents.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="Initialize local SQLite task ledger")

    p_start = sub.add_parser("start", help="Start a new task with baseline file snapshot")
    p_start.add_argument("key", help="Unique task ID")
    p_start.add_argument("root", help="Target project root directory")
    p_start.add_argument("requirement", help="Verbatim redacted requirement")
    p_start.add_argument("--intent", choices=["diagnosis", "fix", "release"], help="Auto-inferred from requirement if omitted")
    p_start.add_argument("--workspace", default="default")
    p_start.add_argument("--project")
    p_start.add_argument("--env", choices=acceptance.ENVIRONMENTS, default="local")
    p_start.add_argument("--scope")
    p_start.add_argument("--preserve")
    p_start.add_argument("--profile", action="append", dest="profiles")
    p_start.add_argument("--impact", action="append", choices=sorted(impact.RULES))
    p_start.add_argument("--channel", choices=["write", "external"])
    p_start.add_argument("--scenario", action="append")
    p_start.add_argument("--clarify-first", action="store_true", help="Lock coding edits until scope/actors/criteria are confirmed")
    p_start.add_argument("--question", action="append", dest="open_questions", help="Open clarification question to resolve before coding")
    p_start.add_argument("--actors", help="Confirmed roles/actors for this task")
    p_start.add_argument("--require", action="append")
    p_start.add_argument("--allow-file", action="append")

    p_revise = sub.add_parser("revise", help="Revise or append requirements on an active task")
    p_revise.add_argument("key")
    p_revise.add_argument("revision", type=int)
    p_revise.add_argument("requirement")
    p_revise.add_argument("--append", action="store_true")
    p_revise.add_argument("--intent", choices=["diagnosis", "fix", "release"])
    p_revise.add_argument("--scope")
    p_revise.add_argument("--preserve")
    p_revise.add_argument("--impact", action="append", choices=sorted(impact.RULES))
    p_revise.add_argument("--channel", choices=["write", "external"])
    p_revise.add_argument("--scenario", action="append")
    p_revise.add_argument("--require", action="append")
    p_revise.add_argument("--allow-file", action="append")

    p_clarify = sub.add_parser("clarify", help="Confirm scope, actors, criteria, and answer open questions")
    p_clarify.add_argument("key")
    p_clarify.add_argument("revision", type=int)
    p_clarify.add_argument("--confirm-scope", action="store_true")
    p_clarify.add_argument("--actors")
    p_clarify.add_argument("--confirm-criteria", action="store_true")
    p_clarify.add_argument("--answer", action="append", help="Question=Answer pair")
    p_clarify.add_argument("--note", default="Updated requirement clarification")
    p_clarify.add_argument("--next", default="Proceed with scoped implementation")

    p_verify = sub.add_parser("verify", help="Run a registered machine verification case and attach tamper-evident proof")
    p_verify.add_argument("key")
    p_verify.add_argument("case")
    p_verify.add_argument("--cases", dest="cases_file")
    p_verify.add_argument("--verified-env", choices=acceptance.ENVIRONMENTS, default="local")

    p_suite = sub.add_parser("verify-suite", help="Run all registered scenarios on a task sequentially (fail-fast)")
    p_suite.add_argument("key")
    p_suite.add_argument("--cases", dest="cases_file")
    p_suite.add_argument("--verified-env", choices=acceptance.ENVIRONMENTS, default="local")

    for act, help_txt in (("pause", "Pause an active task with a resumable checkpoint"), ("block", "Mark an active task blocked with reason and next step")):
        p_act = sub.add_parser(act, help=help_txt)
        p_act.add_argument("key")
        p_act.add_argument("revision", type=int)
        p_act.add_argument("--note", required=True)
        p_act.add_argument("--next", required=True)

    p_resume = sub.add_parser("resume", help="Resume a paused or blocked task and detect offline file changes")
    p_resume.add_argument("key")
    p_resume.add_argument("revision", type=int)
    p_resume.add_argument("--scope")
    p_resume.add_argument("--note", default="Resumed task")
    p_resume.add_argument("--next", default="Re-check status and continue")

    p_handoff = sub.add_parser("handoff", help="Generate a verified handoff brief for a new session or model")
    p_handoff.add_argument("key")
    p_handoff.add_argument("--markdown", action="store_true")

    p_ev = sub.add_parser("evidence", help="Record verification evidence for a criterion")
    p_ev.add_argument("key")
    p_ev.add_argument("revision", type=int)
    p_ev.add_argument("label")
    p_ev.add_argument("state", choices=tasks.STATES)
    p_ev.add_argument("observed")
    p_ev.add_argument("source")
    p_ev.add_argument("--level", type=int, choices=range(1, 6))
    p_ev.add_argument("--proof")
    p_ev.add_argument("--watch", action="append")
    p_ev.add_argument("--verified-env", choices=acceptance.ENVIRONMENTS, default="local")
    p_ev.add_argument("--note", default="Recorded verification evidence")
    p_ev.add_argument("--next", default="Continue verification")

    p_recheck = sub.add_parser("recheck", help="Export blind review packet or submit review JSON")
    p_recheck.add_argument("key")
    p_recheck.add_argument("--file", help="Path to reviewer JSON output")
    p_recheck.add_argument("--revision", type=int, help="Expected revision when submitting review")

    p_finish = sub.add_parser("finish", help="Attempt to finish a task after all gates pass")
    p_finish.add_argument("key")
    p_finish.add_argument("revision", type=int)
    p_finish.add_argument("--note", default="Verified and completed")

    p_accept = sub.add_parser("accept", help="Evaluate current acceptance status (read-only)")
    p_accept.add_argument("key")
    p_accept.add_argument("--markdown", action="store_true")
    p_accept.add_argument("--at-finish", action="store_true")

    sub.add_parser("list", help="List all tasks")

    p_show = sub.add_parser("show", help="Inspect a task or its revision history")
    p_show.add_argument("key")
    p_show.add_argument("--history", action="store_true")

    p_learn = sub.add_parser("learn", help="Backfill lessons from completed tasks")
    p_learn.add_argument("--refresh", action="store_true")

    p_lessons = sub.add_parser("lessons", help="Recall lessons for a workspace/project")
    p_lessons.add_argument("workspace")
    p_lessons.add_argument("project")
    p_lessons.add_argument("--env", choices=acceptance.ENVIRONMENTS, default="local")
    p_lessons.add_argument("--profile", action="append", dest="profiles")
    p_lessons.add_argument("--related", action="store_true")

    p_promote = sub.add_parser("promote", help="Promote a completed task into a redacted candidate knowledge card")
    p_promote.add_argument("key")
    p_promote.add_argument("--card-id")
    p_promote.add_argument("--portable", action="store_true", help="Strip workspace, project, file hashes, and task ID for cross-project sharing")
    p_promote.add_argument("--ttl-days", type=int, default=90, help="Expiry window in days (default: 90)")
    p_promote.add_argument("--supersedes", help="Mark an older card ID as superseded by this new card")
    p_promote.add_argument("--dry-run", action="store_true")

    p_kb = sub.add_parser("knowledge", help="Search verified (and optional candidate) knowledge cards")
    p_kb.add_argument("query", nargs="?", default="")
    p_kb.add_argument("--workspace")
    p_kb.add_argument("--project")
    p_kb.add_argument("--profile", action="append", dest="profiles")
    p_kb.add_argument("--include-candidates", action="store_true")
    p_kb.add_argument("--audit", action="store_true", help="Include expired, stale, and superseded cards for review")
    p_kb.add_argument("--project-root", help="Optional project root for checking file-hash staleness")
    p_kb.add_argument("--limit", type=int, default=5)

    p_clients = sub.add_parser("setup-clients", help="Generate ready-to-use MCP, Hooks, and Skill configs for clients")
    p_clients.add_argument("--dest", help="Output directory (defaults to data/clients)")
    p_clients.add_argument("--python", dest="python_bin", help="Python executable path to embed in configs")
    p_clients.add_argument("--enable-tasks", action="store_true", help="Include AGENT_HARNESS_TASKS=1 in MCP config")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "init":
            db = tasks.init()
            _print_json({"db": str(db), "status": "initialized"})
        elif args.cmd == "start":
            task = tasks.update(
                args.key,
                "new",
                0,
                project_root=args.root,
                requirement=args.requirement,
                intent=args.intent,
                workspace=args.workspace,
                project=args.project,
                env=args.env,
                scope=args.scope,
                preserve=args.preserve,
                profiles=args.profiles,
                impact=args.impact,
                channel=args.channel,
                scenario=args.scenario,
                require_clarification=args.clarify_first,
                open_questions=args.open_questions,
                actors=args.actors,
                require=args.require,
                allow_file=args.allow_file,
            )
            _print_json(
                {
                    "task": task,
                    "guidance": list(guidance.instructions(task["acceptance"])),
                    "knowledge_cards": knowledge.search(
                        args.requirement,
                        workspace=task["workspace"],
                        project=task["project"],
                        profiles=task["acceptance"]["profiles"],
                    ),
                    "lessons": experience.recall(
                        task["workspace"],
                        task["project"],
                        task["env"],
                        profiles=task["acceptance"]["profiles"],
                        include_related=True,
                    ),
                }
            )
        elif args.cmd == "revise":
            task = tasks.update(
                args.key,
                "revise",
                args.revision,
                requirement=args.requirement,
                append=args.append,
                intent=args.intent,
                scope=args.scope,
                preserve=args.preserve,
                impact=args.impact,
                channel=args.channel,
                scenario=args.scenario,
                require=args.require,
                allow_file=args.allow_file,
            )
            _print_json(task)
        elif args.cmd == "clarify":
            answers: dict[str, str] = {}
            for pair in args.answer or []:
                q, sep, a = pair.partition("=")
                if not sep or not q.strip() or not a.strip():
                    raise ValueError("--answer must use 'question=answer' format")
                answers[q.strip()] = a.strip()
            task = tasks.update(
                args.key,
                "progress",
                args.revision,
                clarify={
                    "scope_confirmed": True if args.confirm_scope else None,
                    "actors": args.actors,
                    "criteria_confirmed": True if args.confirm_criteria else None,
                    "answers": answers,
                },
                note=args.note,
                next=args.next,
            )
            _print_json(task)
        elif args.cmd == "verify":
            _print_json(
                runner.run_case(
                    args.key,
                    args.case,
                    cases_file=Path(args.cases_file) if args.cases_file else None,
                    verified_env=args.verified_env,
                )
            )
        elif args.cmd == "verify-suite":
            _print_json(
                runner.run_suite(
                    args.key,
                    cases_file=Path(args.cases_file) if args.cases_file else None,
                    verified_env=args.verified_env,
                )
            )
        elif args.cmd in ("pause", "block"):
            _print_json(tasks.update(args.key, args.cmd, args.revision, note=args.note, next=args.next))
        elif args.cmd == "resume":
            _print_json(
                tasks.update(args.key, "resume", args.revision, scope=args.scope, note=args.note, next=args.next)
            )
        elif args.cmd == "handoff":
            pkt = tasks.handoff(args.key)
            if args.markdown:
                print(tasks.render_handoff(pkt))
            else:
                _print_json(pkt)
        elif args.cmd == "evidence":
            task = tasks.update(
                args.key,
                "progress",
                args.revision,
                check=[args.label, args.state, args.observed, args.source],
                level=args.level,
                proof=args.proof,
                watch=args.watch,
                verified_env=args.verified_env,
                note=args.note,
                next=args.next,
            )
            _print_json(tasks.report(args.key))
        elif args.cmd == "recheck":
            if args.file:
                if args.revision is None:
                    raise ValueError("--revision is required when submitting a review file")
                review = json.loads(Path(args.file).read_text(encoding="utf-8"))
                task = tasks.update(
                    args.key,
                    "progress",
                    args.revision,
                    recheck=review,
                    note="Submitted independent blind review",
                    next="Verify completion gate",
                )
                _print_json(tasks.report(task["id"]))
            else:
                rep = tasks.report(args.key)
                _print_json(rep.get("review_packet") or {"review_packet": None})
        elif args.cmd == "finish":
            task = tasks.update(args.key, "finish", args.revision, note=args.note)
            _print_json(task["delivery"])
        elif args.cmd == "accept":
            rep = tasks.report(args.key, at_finish=args.at_finish)
            if args.markdown:
                print(acceptance.render(rep))
            else:
                _print_json(rep)
        elif args.cmd == "list":
            _print_json(tasks.read())
        elif args.cmd == "show":
            _print_json(tasks.read(args.key, history=args.history))
        elif args.cmd == "learn":
            _print_json({"captured": experience.backfill(refresh=args.refresh)})
        elif args.cmd == "lessons":
            _print_json(
                experience.recall(
                    args.workspace,
                    args.project,
                    args.env,
                    profiles=args.profiles,
                    include_related=args.related,
                )
            )
        elif args.cmd == "promote":
            _print_json(
                experience.promote(
                    args.key,
                    card_id=args.card_id,
                    dry_run=args.dry_run,
                    portable=args.portable,
                    ttl_days=args.ttl_days,
                    supersedes=args.supersedes,
                )
            )
        elif args.cmd == "knowledge":
            _print_json(
                knowledge.search(
                    args.query,
                    workspace=args.workspace,
                    project=args.project,
                    profiles=args.profiles,
                    include_candidates=args.include_candidates,
                    include_inactive=args.audit,
                    project_root=Path(args.project_root) if args.project_root else None,
                    limit=args.limit,
                )
            )
        elif args.cmd == "setup-clients":
            _print_json(
                client_config.generate(
                    dest=Path(args.dest) if args.dest else None,
                    python_bin=args.python_bin,
                    enable_tasks=args.enable_tasks,
                )
            )
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

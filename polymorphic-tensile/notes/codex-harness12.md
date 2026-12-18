# Claude guardrails for future sessions

## Enable (owner, before the first new Claude launch)

1. Review and integrate the session branch. Use the updated launcher and a worktree
   containing these project files. Do not transplant hooks into running sessions.
2. Outside Git, create `~/pt-local/deny-patterns.txt` with mode 600. Use
   `.claude/hooks/deny-patterns.example` for the **format**, not the contents.
   Supply one literal per line for every forbidden endpoint, alias and sensitive
   identifier, including retired resources. ASCII case is ignored. Use specific
   substrings: dots and brackets are literal, not regex. Blank and `#` lines are
   ignored. Never send the list to a model or commit it. Do not put live values
   in command lines; use approved indirection for permitted compute.
3. From `polymorphic-tensile/`, run `python3 -I .claude/hooks/guard.py check`
   and the isolated tests below. Launch normally. Missing, empty or template-only
   patterns stop Claude launch before prompt creation (`orchestration/launch.sh:35`;
   `.claude/hooks/guard.py:patterns`). This checks syntax, **not completeness**.
   Review the project hooks before trusting the checkout. No global install.

## What changed and why

**Verified in code.** `orchestration/launch.sh:54` changes directory inside the newly
generated runner, before the first and continued Claude invocations. Codex stays at
the Git root. Continuations use absolute session paths (`orchestration/launch.sh:68`).
No active prompt, private settings or running process was changed. `CLAUDE.md:1` and
`orchestration/specs/_common.md:1` replace directory tours and superseded directives
with a short contract (combined 21,212 → 5,200 bytes). `REVIEW.md:1` asks for line
evidence, gate gaps and at most five nits. `.claude/skills/verify/SKILL.md:1` checks
chronology, disclosure and the registered primary; smoke alone proves none of them.
For a public phase-11 example see `tools/review11_score.py:publication,projections,check_labels`.

- `.claude/settings.json:permissions.deny` blocks direct Edit and Write on plans,
  releases (including the older prefix spelling), commitments, labels, reveals,
  jobs, packets, traces, held-out files, freezes, ledgers, hooks, settings and gate
  scripts. Examples: `graph/eval11/a-plan.json:primary`, `graph/perfwave9/release-b.json:1`,
  `orchestration/ledger/frozen.json:1`, `orchestration/libsample/freeze.json:1`.
  Name rules apply even to new files. Use the designated producer, not hand edits.
  `orchestration/bin/ptq:prediction` is the registry writer and verifier.
- `.claude/hooks/guard.py:pre,check_push` reloads owner literals for Bash, Edit,
  Write and NotebookEdit, checks additional registered prediction paths and backs
  up the Bash push denials with checks for options, quoting and refspecs. A detected
  push also scans Git before execution. `.claude/hooks/guard.py:scan` checks commit
  messages and zero-context additions and path headers in the index and every
  commit in `origin/polymorphic-tensile..HEAD`, **not just the net diff**. A missing
  base ref fails closed. Fetch the base and run `python3 -I .claude/hooks/guard.py scan`
  to diagnose without printing matches. Never push a leaked intermediate commit;
  refer history repair to the owner.
- `.claude/hooks/on-stop.sh:11` serializes by `PT_SESSION` (fallback: Claude session
  ID). It fails fast on scan errors, then runs the real smoke gate with `/dev/dxg`
  masked, never unmasked. Scan budget 12 s; smoke uses the remainder of 115 s with
  a 2 s kill grace and a private PID namespace. The outer hook timeout is 119 s
  (`.claude/settings.json:hooks.Stop`). `orchestration/smoke.py:main` queues two
  long suites first and uses eight workers only for Stop instead of four. Same
  suite discovery, assertions and failure handling. A timeout is a failure.
- Failures 1–3 exit 2 with short redacted stderr. Further consecutive failures
  allow termination and append to `sessions/<session>/.stop-hook/allowed.log`;
  success resets the counter (`.claude/hooks/on-stop.sh:25`, `.gitignore:4`).
  Inspect the log before accepting a session. An override is **not** a green gate.

**Boundary.** This is mistake prevention for Claude Code, not an OS sandbox or a
server-side push policy. A shell, another tool or an external program can write files
without Edit/Write. Token checks cannot resolve arbitrary aliases, generated commands,
environment expansion or network destinations. Literal scanning cannot infer new
secrets or inspect encoded data. Stop does not scan untracked/unstaged work; a
compound stage-and-push command can change its inputs after preflight. Require branch
protection, review and independent replay. Codex does not gain Claude hooks.

## Reproduction and observations (2026-12-18, CPU only)

From the project directory on a machine supporting the prescribed user/mount and
PID namespaces:

```sh
python3 -B tools/harness12/probe.py
python3 -B -m pytest -q -p no:cacheprovider tools/harness12
unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec orchestration/bin/ptgate smoke'
```

| Observed | Evidence / expected behavior |
| --- | --- |
| Claude Code 2.1.345: 58 permission denials | `tools/harness12/probe.py:probe` ran the installed noninteractive CLI with the launcher's permission bypass flag, fresh home/settings, synthetic streaming provider and disposable Git repo with transports disabled. In a settings-only copy, 27 paths × Edit/Write plus four push commands returned permission errors, not shell failures. |
| Project dispatch | The full copy discovered `/verify`, rejected synthetic private Bash input, allowed a note and benign command, and reached the stub gate only with the mask in place (`tools/harness12/probe.py:Fixture,probe`). No model request to an external provider. |
| Seven scratch cases passed | `tools/harness12/test_hooks.py:test_runtime_policy,test_push,test_launch`: literal matching, rotation, missing/placeholder refusal, registered path, restricted and allowed push forms, launch refusal and both runner directories with stub executables. |
| Stop: 0, 2, 2, 2, 0, 0 | `tools/harness12/test_hooks.py:test_cap_and_reset`: clean then persistent gate failure, two logged overrides, separate fallback session, recovery then a fresh block. Stub deliberately emits private text; hook stderr and log do not. |
| Index/history | `tools/harness12/test_hooks.py:test_history`: allowed deletion of old content, rejected new staged content and empty-file name outside the project, intermediate commits later removed, commit message and missing base. |
| Masked smoke | Baseline 43 suites / 1,543 passed in 138 s. CPU profiling of `orchestration/smoke.py:run` found `tools/steer7` (61.9 s) and `tools/graph_viz` (55.3 s) late in the queue. Stop scheduling passed 43 suites in 116 s before adding tests and 44 suites / 1,550 tests in 77 s afterward. Load varies; the former would exhaust the hook budget. These are not paired speedup measurements. |

**End-to-end check:** with an isolated home the real Stop hook blocked at 104.62 s
and 69.28 s when dependencies were missing. The unabridged gate identified a missing
build artifact and CPU replay failure; the latter reproduced as missing `msgpack`
when `tools/gfx950_11/cpu.sh:11` replaced `PYTHONPATH`. With the existing `pt-build`
and `pt-data` fixtures linked into the temporary home, `PYTHONUSERBASE` pointing
to installed Python packages, throwaway settings and synthetic owner patterns, the
real hook exited **0 in 62.73 s** and cleared its count. No override. The final
standard masked gate passed **44 suites / 1,550 tests in 92 s**.

No kernel edit, GPU access, held-out acquisition or performance claim. Prediction,
label and primary replay checks are not applicable to this tooling change.

<!-- backlog-format: 4 -->
# explorables backlog

Open work for explorables. Closed work is in [explorables-archive.md](explorables-archive.md). Facts git can't show are in [explorables-notes.md](explorables-notes.md). The rules for this file are at the [bottom](#how-this-file-works).

## Links

- Repo: https://github.com/kphutt/explorables
- Board: this file
- Infrastructure: https://github.com/kphutt/kphutt.github.io (`infra/`, OpenTofu; it also holds kphutt.com)
- Ask for work: [open an issue](https://github.com/kphutt/explorables/issues/new/choose)

## Overview

**Goal:** every explainable works in a real browser when it ships and looks right when someone shares its link, and the repository takes the site's name.

**Background:** three pages are live: the landing page and two explainables. The site was renamed from explorables to explainables because the new name says what the pages are, and the repository follows in the order EX-9 to EX-16 (`docs/decisions/0004-rename-to-explainables.md`). Terms such as the deploy identity and the review tooling are defined in [explorables-notes.md](explorables-notes.md).

Next ID: EX-31

## Needs the maintainer

- EX-12: May an agent rename this repository to explainables? Recommended: yes. Old links forward, and four more rows wait on it. Everything that could break was checked but one: automatic review may stop firing under the new name, and then you would re-arm it.
- EX-30: Which explainable comes next: draft 1, 2, 3 or none? Recommended: draft 1, because its data is public and one slider can carry it. That a slider teaches more than a table is a guess.

## In progress

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|
| | Nothing in progress | | | | |

## Blocked

| # | Item | Who | Description | Next step | Done when | Since |
|---|---|---|---|---|---|---|
| EX-13 | Point the review tooling's per-repository record at the new name | agent | The review tooling's binding file for this repository is named for the old name. Blocked by EX-12. Blocks EX-14. | Waiting on: EX-12 done | The tooling's own test run finds the binding file under the new name | 2026-12-10 |
| EX-14 | Prove deploy and review under the new name | agent | Merge a trivial pull request, then dispatch `rollback.yml` as a no-op, to show authentication, review and merge tooling all work under the new name. Blocked by EX-13. Blocks EX-15, EX-16. | Waiting on: EX-13 done | The deploy job's authentication and smoke test pass, the rollback no-op passes, and the review ran on its own and the merge tooling found its record | 2026-12-10 |
| EX-15 | Update the names that still say explorables | agent | Change the infrastructure repository's default variable, seed script and comments, `REPO` in `scripts/harden_github.py`, `SECURITY.md`, the rename sentence in `AGENTS.md`, the author's profile link, and the three backlog file names. Blocked by EX-14. | Waiting on: EX-14 done | The infrastructure plan shows no change to the provider and `git grep -n explorables` finds only the Google Cloud resource names, history, and the old name's redirect (its source host in `scripts/build.py` and `server/sws.toml`, and the text that describes the 301) | 2026-12-10 |
| EX-16 | Point each local clone's origin at the new name | agent | After the rename, a clone's `origin` still names the old repository, which GitHub forwards only until another repository takes that name. Blocked by EX-14. | Waiting on: EX-14 done | `git remote get-url origin` prints `https://github.com/kphutt/explainables.git` in the agent's clone, and the maintainer has confirmed theirs prints the same | 2026-12-10 |

## Ready to build

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|
| EX-26 | Open every page in a real browser in CI | agent | No check opens a page in a browser, so markup or script that the site's headers block could ship with part of a page blank. Today a person has to look (README, "Adding an explainable", step 6). | Add `scripts/browser_check.py`, driving the Chrome already on the CI machine through the DevTools client in `scripts/measure_idle_cpu.py`, and run it in `ci.yml` after the container's smoke test | The `ci` job opens the landing page and both explainables with no console error and no blocked load, and the same check fails a test page that sets an inline style |
| EX-27 | Give super-element a share picture | agent | A shared link to backup-power shows a picture and one to super-element shows text only, because `pages/super-element/index.html` has no `og:image`. The picture is public the moment a branch holding it is pushed, so the maintainer sees it first. | Draw a JPEG or PNG from `pages/assets/previews/super-element-still.svg` and show it to the maintainer before pushing any branch that holds it; after their yes, add it with its `og:image` tags and the gate rule | `python scripts/check.py public` passes, and fails when any explainable has no `og:image` naming a JPEG or PNG in the build |
| EX-12 | Rename the repository to explainables | maintainer | Rename the repository now that deploys are proven under the name-free identity condition and the review tooling finds a repository by id, and `explorables-notes.md` records what a rename could break, one check per item, with the review routine's trigger the one unverified item. Blocks EX-13. | If the repository is still named explorables and no deploy is queued, save `gh api repos/kphutt/explorables/actions/variables --jq '.variables[].name'`, then run `gh api -X PATCH repos/kphutt/explorables -f name=explainables`; `scripts/harden_github.py` still names the old repository until EX-15 and works through GitHub's redirect | `gh api repos/kphutt/explainables --jq .id` returns 1455785428, `gh api repos/kphutt/explainables/environments/cloud-run --jq .name` returns `cloud-run`, the variables list matches the saved one, `gh api repos/kphutt/explainables/environments/cloud-run/deployment-branch-policies --jq '.branch_policies[].name'` prints `main`, and `python scripts/harden_github.py --check` reports no drift |

## Needs definition

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|
| EX-30 | Pick the next explainable | maintainer | Three drafts are written, each with what a visitor does, its size and the case against it, and the maintainer has them outside this repository. Nothing is built until one is picked. | Missing: the maintainer's pick of draft 1, 2, 3 or none | a merged change to `ROADMAP.md` § Roadmap that names the pick, or says none for now |
| EX-28 | Something to play with on super-element | agent | The landing page promises explainers you can play with, and super-element ships no script. That readers would want a control there is a guess. | Missing: which result in the thesis has printed numbers a control could be checked against; list them with page numbers, and drop the row if there are none | The page has one control that works by keyboard and changes a figure, and a test compares that figure with a number printed in the thesis |
| EX-29 | A link that reopens your backup-power setup | agent | A visitor who picks a backup, a length and a household cannot send that setup to a friend. That anyone wants to is a guess: the site counts no visits. | Missing: evidence of demand; the cheapest check is asking two readers whether they wanted to send their setup, and the row is dropped if neither did | Loading `/backup-power/` with a setup in the address fragment shows that setup, and a malformed fragment shows the default one |

## On hold

| # | Item | Who | Description | Next step | Done when | Since |
|---|---|---|---|---|---|---|
| EX-8 | Review the old name's redirect | agent | explorables.kphutt.com answers 301 to explainables.kphutt.com, and every deploy checks it. `docs/decisions/0004-rename-to-explainables.md` says to review it no earlier than 2027-12. | Needs definition: parked under the Deferred line of 2026-12-10; re-check its trigger | Open: a decision on whether to keep, shorten or drop the redirect | 2026-12-10 |

## How this file works

<!-- backlog-rules v2. Rules block from kphutt/skills backlogs at ed228b0. -->

- One writer. Only the maintainer's backlog-sync PRs (titled `chore(backlog):`) edit this file, the archive and the notes. The backlog step runs from `main` after merges, as its own small PR, one at a time. Feature PRs, contributor PRs included, never edit these three files.
- Closing. A PR names the item it finishes with a `Closes: EX-12` line in its body, or `Closes: none, <reason>`. After merge, the backlog step moves the row to the archive with the PR, the commit and, once a release contains it, the version. If a PR closes a row and also edits the board, its archive row cites "the commit that adds this row", and the next sync replaces that with the full hash. If the PR that opened a row never merged, the archive row cites the PR that replaced it, and that sync PR says `Closes: none, <reason>`.
- IDs. Every item has a permanent ID that is never reused. The `EX-` prefix keeps GitHub from reading it as an issue or PR number. Only the backlog step assigns IDs, from the `Next ID` line near the top of this file, and raises it in the same commit.
- Order. A row's position is its order. The next item is the top row of In progress, or else the top row of Ready to build. A Features table ranks Ready to build (see Features). The top In progress row names its PR in Description or Next step, and its Next step says when with `Waiting on:`, once, when, if, until or after; the top Ready to build row names a PR, path or link to start from.
- Sections are status. In progress: one of our own open PRs, draft allowed, carries the item's `Closes:` line. Blocked: waiting on something named in Next step, since the date in Since. A row that reads "blocked, then only if X" is a decision, not a wait: it goes in Needs definition with Who set to the person who decides. Ready to build: defined, with a Done when. Needs definition: not yet ready to build. On hold: parked by the maintainer (see On hold).
- Decision rows. A design question is a Needs definition row with Who `maintainer`. Its Next step starts `Missing: ` and names the choice still to make. Its Done when is "a merged change to <doc> § <section>", naming the doc and the section that will hold the answer.
- Features. An optional `## Features` section holds one table that says which open rows serve which feature: a short name, the outcome in one sentence that says who notices it, a runnable Done when, and the row IDs in the Rows cell, the only place that link is written. Every open row, Needs definition, On hold and Research included, is listed under exactly one feature. A Rows cell lists only open rows, never archived ones. The maintainer reviews features and sets their order.
- Features for review. A sync PR that adds, changes, reorders or finishes a feature, or moves a row out of On hold, starts its body with a short list of each, saying what changed and why. A feature is archived only after the maintainer confirms, so that PR is held until they answer. A PR that changes only rows needs no list.
- Feature order. The top feature comes first, and Ready to build rows follow it, except where a Blocks or Blocked by link says otherwise.
- Finishing a feature. Once the maintainer confirms its Done when held, the same PR adds one line under `## Features done` in the notes file (the date, the feature name, the IDs of the rows it shipped (from the archive), and the PR or check that showed the Done when held) and removes the feature's row from the table.
- Needs the maintainer. An optional `## Needs the maintainer` section, after `Next ID` and above In progress, lists in one place every open row whose Who is `maintainer`. Each line is `- <ID>: <the one thing the maintainer must do, in plain words>` (a decision, an approval, a login, or a reserved action such as a publish, new access or a secret value), or the one line `- none`. It is an index, not a status: nothing moves, and the row's Who and its own section stay the source of truth. Every listed row exists, is open and has Who `maintainer`, and every open row with Who `maintainer` is listed. Who is `maintainer` here only when the maintainer must act now: a reserved action (a publish, an install, new access, a secret value, a public post), or a decision that blocks ready work and that data cannot settle. A row the maintainer parked in On hold also has Who `maintainer`, since only they can move it out, and its index line says what they must decide (for example "say go or keep holding"). A row parked under a recorded Deferred line with a reopen trigger has Who `agent`, even in On hold, and the agent re-checks the trigger. When the trigger fires, the agent sets Who to `maintainer`, says in the Next step that the trigger fired, and lists the row in the index, so the maintainer decides whether to move it out. A choice that no data ranks becomes a Dial or Deferred line with Who `agent`, never an ask, unless deferring it would block ready work (then it is a decision row with Who `maintainer`), and a wording approval is settled by review, so Who is `agent`.
- On hold. An optional `## On hold` section, after Needs definition, parks work until the maintainer says go. It is not Blocked: nobody else is being waited on. Columns are the Blocked ones, Who is `maintainer` unless the row is parked under a recorded Deferred line with a reopen trigger, which sets Who to `agent` and names the line as `Deferred line of <date>` in its Next step, and Since is the date it was parked. Next step starts `Ready: ` and the first concrete step (Done when is then a runnable check. `Open:` marks a Done when that is still a question, so a `Ready:` row never starts it) or `Needs definition: ` and what is missing. Agents never pick an On hold row. Only the maintainer moves one out, in a `chore(backlog):` PR listed under Features for review, or stated in the PR body for a row in no feature, in a backlog with no Features table. A row in In progress or Ready to build never says `Blocked by` an On hold row. A feature whose open rows are all On hold stays in the Features table, last.
- Decide before measuring (optional). When work runs experiments, a migration or a measured comparison, its plan merges as its own PR before the first run. The check: the plan PR's merge time comes before the first run's start time. Delete this line if the project runs no such work.
- Work with no PR, such as a settings change, stays in Ready to build until the backlog step archives it. A settings row closes only after the setting is read back.
- Who. Whoever must act now. `agent`: any agent may pick it up. `maintainer`: the maintainer must act now, for a reserved action (such as a secret value or an account setting) or a decision that blocks ready work and that data cannot settle. A row set to `maintainer` only for a policy decision goes back to `agent` once that decision is written down, for example in AGENTS.md.
- Row bar. A Description is at most two sentences: what the item is and why it matters. Detail goes in the linked issue or decision record, or in the notes file when the row has neither. A Next step names the condition to check, not a snapshot of today: "update the branch if it conflicts with main", not "it is behind main".
- Public. This file is public. It never holds an unfixed security issue, a private link, personal data or a local path. People appear only by @handle.
- Seeding. A backlog PR from `main` may add or re-plan many rows at once. It follows every other rule here.
- Asking for work. Open a GitHub issue. Accepted issues become rows that cite the issue number. The board holds planned work: ours, plus accepted issues.
- Outside pull requests. An outside PR never edits a row while it is open. At merge, the maintainer's squash message adds `Closes: EX-12`, and the next backlog step archives the row with the PR and credits the @handle. Before starting a row, check for an open PR that links its issue, and review that PR instead. Open PRs are reviewed before the board's next item.

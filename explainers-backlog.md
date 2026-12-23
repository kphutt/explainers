<!-- backlog-format: 4 -->
# explainers backlog

Open work for explainers. Closed work is in [explainers-archive.md](explainers-archive.md). Facts git can't show are in [explainers-notes.md](explainers-notes.md). The rules for this file are at the [bottom](#how-this-file-works).

## Links

- Repo: https://github.com/kphutt/explainers
- Board: this file
- Infrastructure: https://github.com/kphutt/kphutt.github.io (`infra/`, OpenTofu; it also holds kphutt.com)
- Ask for work: [open an issue](https://github.com/kphutt/explainers/issues/new/choose)

## Overview

**Goal:** every explainer works in a real browser when it ships and looks right when someone shares its link, and both of the site's older names lead to the new one.

**Background:** three pages are live: the landing page and two explainers. The site and this repository took the name explainers on 2026-12-22 (`docs/decisions/0005-rename-to-explainers.md`). Terms such as the deploy identity and the review tooling are defined in [explainers-notes.md](explainers-notes.md).

Next ID: EX-39

## Needs the maintainer

- EX-15: Say yes to pointing this repository's homepage link on GitHub at `https://explainers.kphutt.com`. Recommended: yes, because it still shows the second name, which only redirects.
- EX-27: Look at the share picture drawn for super-element, which you have outside this repository, and say whether it can go live. Recommended: yes.
- EX-30: Which explainer comes next: draft 1, draft 3, EX-34 or none? You have the drafts, and they are not in this public file. Recommended: draft 1, because its data is public, one slider can carry it, and neither live page covers its field. That a slider teaches more than a table is a guess.
- EX-37: Say whether backup-power may end its storm with a tally of the five homes, fewest trips outside first. Recommended: yes, and before EX-36, because the page's title asks who has to go outside and the five answers are never shown together when the storm ends.
- EX-36: Say whether the wall comes first on super-element, which reverses the order you approved on 2026-12-22. Recommended: yes, because the part a visitor can play with starts almost four phone screens down.

## In progress

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|

## Blocked

| # | Item | Who | Description | Next step | Done when | Since |
|---|---|---|---|---|---|---|
| EX-13 | Point the review tooling's per-repository record at the new name | agent | The review tooling's binding file for this repository is still named for the first name, so a person looking for it by the new name misses it. Reviews and merges already work, because the tooling goes by the repository's id. | Waiting on: a change in the maintainer's own review tooling, outside this repository; an agent working there makes it | The tooling's own test run finds the binding file under the new name | 2026-12-10 |
| EX-15 | Finish the rename, here and in the infrastructure repository | maintainer | The backlog files, commands and links here carry the new name (https://github.com/kphutt/explainers/pull/52). Left are this repository's homepage link on GitHub, and six lines of comments and test text in the infrastructure repository, which that repository's own agent changes. | Waiting on: the maintainer's yes to the homepage link, then run `python scripts/harden_github.py`; and the infrastructure repository's own pull request | `python scripts/harden_github.py --check` reports no drift, and `git grep -n kphutt/explorables` finds nothing in the infrastructure repository | 2026-12-10 |
| EX-27 | Give super-element a share picture | maintainer | A shared link to backup-power shows a picture and one to super-element shows text only, because `pages/super-element/index.html` has no `og:image`. The picture is drawn, and it is public the moment a branch holding it is pushed, so the maintainer sees it first. | Waiting on: the maintainer's yes to the picture, then add it with its `og:image` tags and the gate rule | `python scripts/check.py public` passes, and fails when any explainer has no `og:image` naming a JPEG or PNG in the build | 2026-12-22 |
| EX-37 | End the storm with the answer on backup-power | maintainer | At the last hour, show one tally of the five homes, fewest trips outside first, each with its time dark. The title asks who has to go outside, but the last caption talks about gallons, and the totals (41 trips for the natural-gas portable, 30 for gasoline, 1 for the battery) show together only in a ranking far down the page, once a visitor picks 2 weeks there. | Waiting on: the maintainer's yes, because it adds something new to a live page; then build the tally in `pages/backup-power/app.js` from the values the street rows show, placed so the first home stays on a phone's first screen | `scripts/browser_check.py` moves the clock to its last hour and fails unless a tally lists all five homes, fewest trips first, with trips equal to the driver and other counts in their street rows and a time dark for each; it also fails if the tally shows at an earlier hour or its text is cut off at 375 px wide; it fails on today's page | 2026-12-22 |
| EX-36 | Put the wall first on super-element | maintainer | The wall a visitor can take apart starts 3,060 px down a 375 by 812 phone screen, below four sections, and the landing card does not say you can take it apart. That readers stop scrolling before it is a guess. | Waiting on: the maintainer's yes, because it reverses the order they approved; then move the section up, reword the lines that point back to earlier sections, and change the card in `pages/index.html` | A new test in `scripts/test_super_element.py` fails unless the "Take out a panel" heading, `wall-stage` and the numbers table all come before "Walls made of panels", and the landing card says a visitor can pull out a panel; it fails on today's page | 2026-12-22 |
| EX-38 | Watch the new name with an uptime check | agent | Google Cloud's uptime checks watch both older names, which now only redirect, and none is set up for explainers.kphutt.com itself. The checks live in the infrastructure repository. | Waiting on: a change in the infrastructure repository, which that repository's own agent makes | `gcloud monitoring uptime list-configs` lists a check for `explainers.kphutt.com`, and its latest results pass | 2026-12-22 |

## Ready to build

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|

## Needs definition

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|
| EX-30 | Pick the next explainer | maintainer | The choice is draft 1, draft 3, EX-34 or none; draft 2 became EX-28. The maintainer has the drafts outside this repository, and nothing is built until one is picked. | Missing: the maintainer's pick of draft 1, draft 3, EX-34 or none | a merged change to `ROADMAP.md` § Roadmap that names the pick, or says none for now |
| EX-34 | An explainer that tests this site's own policy | agent | A new page whose own script tries six things this site's policy forbids and shows the browser's own report for each, plus one thing the policy does not stop, such as a link that carries data in its address. Neither live page shows a security subject; pages like it exist elsewhere, and that readers want this one is a guess. | Missing: EX-30's pick; if it is this page, list for each button the directive Chrome reports, and say in the pull request that the browser check will now expect those errors | `scripts/browser_check.py` presses each button and passes only on its listed directive or Trusted Types error, fails on a copy served with `connect-src` loosened, and still fails any console error not on the list |
| EX-29 | A link that reopens your backup-power setup | agent | A visitor who picks a backup, a length and a household cannot send that setup to a friend. That anyone wants to is a guess: the pages count no visits. | Missing: evidence of demand; the cheapest is what two real readers say, which an agent cannot collect alone, and the row is dropped if neither wanted to send their setup | Loading `/backup-power/` with a setup in the address fragment shows that setup, and a malformed fragment shows the default one |

## On hold

| # | Item | Who | Description | Next step | Done when | Since |
|---|---|---|---|---|---|---|
| EX-8 | Review the older names' redirects | agent | explorables.kphutt.com answers 301 to explainers.kphutt.com, explainables.kphutt.com has done the same since 2026-12-22, and every deploy checks each live redirect. `docs/decisions/0004-rename-to-explainables.md` says to review the first no earlier than 2027-12. | Needs definition: parked under the Deferred line of 2026-12-10; re-check its trigger | Open: a decision on whether to keep, shorten or drop the redirects | 2026-12-10 |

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

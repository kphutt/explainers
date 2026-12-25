<!-- backlog-format: 4 -->
# explainers backlog

Open work for explainers. Closed work is in [explainers-archive.md](explainers-archive.md). Facts git can't show are in [explainers-notes.md](explainers-notes.md). The rules for this file are at the [bottom](#how-this-file-works).

## Links

- Repo: https://github.com/kphutt/explainers
- Board: this file
- Infrastructure: https://github.com/kphutt/kphutt.github.io (`infra/`, OpenTofu; it also holds kphutt.com)
- Ask for work: [open an issue](https://github.com/kphutt/explainers/issues/new/choose)

## Overview

**Goal:** someone who doesn't program can play with any explainer here and leave with one idea they didn't have, and every number they see has a source or is marked as assumed.

**Background:** three pages are live: the landing page and two explainers. The site and this repository took the name explainers on 2026-12-22 (`docs/decisions/0005-rename-to-explainers.md`). Terms such as the deploy identity and the review tooling are defined in [explainers-notes.md](explainers-notes.md).

Next ID: EX-44

## Needs the maintainer

- EX-42: Say yes to correcting super-element, which says four of the thesis's six chapters are digitized. Recommended: yes, because all six are, and so are the appendices.
- EX-40: Look at the before and after pictures of backup-power, which you have outside this repository, and say whether the fix can go live. Recommended: yes, because today the page cuts off the ends of some lines.
- EX-43: Say yes to adding Generac's spec sheet to backup-power's sources. Recommended: yes, because the page says its noise figures are sourced and lists no source for that one.
- EX-41: Say whether backup-power may get a "More explainers" link at its end. Recommended: yes, because today a visitor who finishes that page has no way to the other explainer.
- EX-27: Look at the share picture drawn for super-element, which you have outside this repository, and say whether it can go live. Recommended: yes.
- EX-15: Say yes to pointing this repository's homepage link on GitHub at `https://explainers.kphutt.com`. Recommended: yes, because it still shows the second name, which only redirects.

## In progress

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|

## Blocked

| # | Item | Who | Description | Next step | Done when | Since |
|---|---|---|---|---|---|---|
| EX-42 | Say that the whole thesis is digitized | maintainer | `pages/super-element/index.html` says the front matter and the first four of six chapters are digitized and the rest come next, but all of it is now in https://github.com/kphutt/super-element/tree/main/thesis, except one page of references missing from the scan. The new sentence is written, but not pushed. | Waiting on: the maintainer's yes, because it changes the live page; then push it as a pull request | `git grep -n "first four of six" -- pages` finds nothing; today it finds that sentence | 2026-12-25 |
| EX-40 | Stop cutting off words on backup-power | maintainer | Some lines on the page are taller or wider than their boxes, so a visitor loses the end of them: 11 different lines at 320 px wide, 8 at 390, 14 at 768 and 17 at 1,280. The fix is built and tested, but not pushed. | Waiting on: the maintainer's yes, because it changes how the live page looks; then push it as a pull request | `scripts/browser_check.py` fails on any cut-off line on backup-power at 320, 390, 768 and 1,280 px, at every hour of the storm; it fails on today's page | 2026-12-24 |
| EX-43 | Link the source for the standby generator's noise | maintainer | backup-power says its noise figures come from sources, but no source in its list gives the natural-gas standby's 61-65 dB. The number is right (Generac's spec sheet gives 61 dB for the 10 kW model and 65 for the 14 kW one, at 23 feet), and the link is added, but not pushed. | Waiting on: the maintainer's yes, because it changes the live page; then push it as a pull request | `git grep -n spec-sheets -- pages/backup-power` finds Generac's spec sheet in `index.html` and `README.md`; today it finds nothing | 2026-12-25 |
| EX-41 | Link from backup-power to the other explainers | maintainer | `pages/backup-power/index.html` has no link to the landing page or to super-element, so a visitor who finishes it is stuck. That visitors want to go on is a guess. | Waiting on: the maintainer's yes to a visible change on the live page; then push the link, which is built, as a pull request | A new test in `scripts/test_check.py` fails when an explainer has no visible link to `/`; it fails on today's backup-power page | 2026-12-24 |
| EX-27 | Give super-element a share picture | maintainer | A shared link to backup-power shows a picture and one to super-element shows text only, because `pages/super-element/index.html` has no `og:image`. The picture is drawn, and it is public the moment a branch holding it is pushed, so the maintainer sees it first. | Waiting on: the maintainer's yes to the picture, then add it with its `og:image` tags and the gate rule | `python scripts/check.py public` passes, and fails when any explainer has no `og:image` naming a JPEG or PNG in the build | 2026-12-22 |
| EX-15 | Finish the rename, here and in the infrastructure repository | maintainer | The backlog files, commands and links here carry the new name (https://github.com/kphutt/explainers/pull/52). Left are this repository's homepage link on GitHub, and six lines of comments and test text in the infrastructure repository, which that repository's own agent changes. | Waiting on: the maintainer's yes to the homepage link, then run `python scripts/harden_github.py`; and the infrastructure repository's own pull request | `python scripts/harden_github.py --check` reports no drift, and `git grep -n kphutt/explorables` finds nothing in the infrastructure repository | 2026-12-10 |
| EX-38 | Watch the new name with an uptime check | agent | Google Cloud's uptime checks watch both older names, which now only redirect, and none is set up for explainers.kphutt.com itself. The checks live in the infrastructure repository. | Waiting on: a change in the infrastructure repository, which that repository's own agent makes | `gcloud monitoring uptime list-configs` lists a check for `explainers.kphutt.com`, and its latest results pass | 2026-12-22 |

## Ready to build

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|

## Needs definition

| # | Item | Who | Description | Next step | Done when |
|---|---|---|---|---|---|
| EX-34 | An explainer that tests this site's own policy | agent | A new page whose own script tries six things this site's policy forbids and shows the browser's own report for each, plus one thing the policy does not stop, such as a link that carries data in its address. Neither live page shows a security subject; pages like it exist elsewhere, and that readers want this one is a guess. | Missing: the maintainer asking for a new explainer, and choosing this one (they said none for now, see the Deferred line on the next explainer, dated 2026-12-23, in [explainers-notes.md](explainers-notes.md)); then list for each button the directive Chrome reports, and say in the pull request that the browser check will now expect those errors | `scripts/browser_check.py` presses each button and passes only on its listed directive or Trusted Types error, fails on a copy served with `connect-src` loosened, and still fails any console error not on the list |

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

# Rename the site to explainers.kphutt.com

## Status
Accepted. Supersedes 0004, and changes the origin named in 0001 and 0003. Those records are
left as written, except that 0004's status now points here.

## Context
The site has had two names: explorables, then explainables (0004). The maintainer chose
"explainers" for the site, the repository and the collection, and "explainer" for one page.

What the evidence says, and where it stops:
- GitHub repository searches on 2026-12-22 found 779 repositories for
  `"interactive explainer" created:>=2025-12-22` and 69 for
  `"explorable explanation" created:>=2025-12-22`. That supports "explain" over "explore". It
  says little about "explainer" over "explainable": `"interactive explainable"` with the same
  date finds 759, which suggests GitHub matches the two words almost alike.
- For that choice there are only examples: explainertools.com and
  nipunbatra.github.io/interactive-articles both say "interactive explainers".
- "Explorables" is still the name of the genre, at explorabl.es for one.

## Decision
The site is served from `explainers.kphutt.com`, and everything a reader sees says explainers.
The repository is `kphutt/explainers`.

The move takes two deploys, so that neither old address is ever down:
1. The first makes the new name canonical everywhere the build and the pages name it, and
   points `explorables.kphutt.com` straight at it. `explainables.kphutt.com` still serves the
   pages, whose canonical links name the new address.
2. The second turns `explainables.kphutt.com` into a 301 to the same path on the new name.
   It waits until the first is live, because the deploy's checks then already look at the new
   address.

Each old name goes to the new one in a single hop. Both stay mapped to the same Cloud Run
service, and the redirects work as 0004 describes.

Two things keep the first word:
- Google Cloud resource names, such as the `explorables` service, image repository and
  deployer. Renaming them means replacing the live service to change names nobody sees.
- The GitHub topic `explorable-explanations`, since people look for the genre by it.

## Consequences
- Old links, bookmarks and search results land on the same page on the new name.
- Between the two deploys the pages answer at two addresses. The canonical link tells a
  search engine which one to keep.
- `connect-src` names the new address's `robots.txt`. On the old address, Lighthouse cannot
  read that file from the page (0003). Nothing a visitor uses depends on it.
- There are two old certificates to keep valid. The deploy checks each one that redirects.
- Rolling back is a revert pull request, as in 0004. `rollback.yml` checks a revision against
  `main`'s `ORIGIN`, so it refuses one from before this rename unless its smoke test is skipped.

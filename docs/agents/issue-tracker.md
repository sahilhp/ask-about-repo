# Local Markdown issue tracker

Issues and specs live under `.scratch/`, with one directory per feature.

- Store the spec at `.scratch/<feature-slug>/spec.md`.
- Store each ticket in its own file at `.scratch/<feature-slug>/issues/<NN>-<slug>.md`, starting at `01`.
- Record triage state on a `Status:` line near the top. Use the values in `triage-labels.md`.
- Append discussion under `## Comments`.

To publish a spec or ticket, create its file at the corresponding path. To fetch
a ticket, read the supplied path or use its issue number within the feature.

## Wayfinding

- Store the effort map at `.scratch/<effort>/map.md` with sections for notes, decisions so far, and fog.
- Put each child ticket in `.scratch/<effort>/issues/<NN>-<slug>.md`. Record its `Type:` as `research`, `prototype`, `grilling`, or `task`.
- List dependencies on a `Blocked by:` line. A ticket is unblocked once every listed ticket is `resolved`.
- Select the lowest-numbered open, unblocked, unclaimed ticket. Save `Status: claimed` before starting.
- To resolve it, write the answer under `## Answer`, set `Status: resolved`, and link to the answer from `## Decisions so far` in the map.

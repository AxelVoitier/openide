# Issue tracker: Local Markdown

Issues and specs live in `ai-works/.scratch/`.

## Conventions

- One feature per directory: `ai-works/.scratch/<feature>/`.
- Spec: `<feature>/spec.md`.
- Tickets: `<feature>/issues/NN-<slug>.md`, numbered from `01`.
- Store each ticket in its own file.
- Record triage state in a `Status:` line near the top.
  Use the roles in `ai-works/docs/agents/triage-labels.md`.
- Append conversation under `## Comments`.

When publishing to the issue tracker, create the corresponding
spec or ticket file. When fetching a ticket, read its referenced
path. Resolve ticket numbers within the relevant feature.

## Status files for efforts with ticket dependencies

Every effort with at least one blocking dependency between its tickets needs
`ai-works/.scratch/<effort>/status.md`. This includes implementation efforts
and Wayfinder maps.

Create the file when you record the first dependency. If you work on an
existing effort with dependencies and no status file, create it from the
existing tickets. Link it from the effort's index, `spec.md` for an
implementation effort or `map.md` for Wayfinder.

Update the status file in the same session whenever you add a ticket or change
its state, title, type, or blockers. This includes releasing a claim or ruling
a ticket out of scope. Before you finish, check that every ticket appears once
and that the tables and graph match the current ticket files. Keep the file
when all tickets are closed.

Use these sections in order.

1. Start with one paragraph defining **takeable** (open, all blockers resolved,
   unclaimed), **waiting** (open, an open blocker remains), and **claimed**
   (someone is working on it). A questionnaire ticket stays claimed while
   answers come in.
2. Under `## Open`, use the columns `# | Ticket | Type | State | Waits on | Unblocks`.
   List open tickets in number order. Link each ticket by title and use `–`
   for empty cells. **Waits on** lists direct blockers that are still open.
   **Unblocks** lists open tickets that directly depend on this ticket. Use
   the ticket's recorded type when present, or a plain description such as
   `task` or `handoff` when it has no type field.
3. Below the open table, briefly explain any practical obstacle that keeps a
   takeable ticket from being worked, such as a missing checkout or a pause
   requested by the maintainer.
4. Under `### Dependency graph`, use a Mermaid `flowchart LR` with one node
   per open ticket. Label nodes `NN Title` and add a short italic note on a
   `<br/>` line for any obstacle described below the table. Draw arrows from
   blocker to blocked ticket. Use three `classDef` styles with `color:#000`
   for readable labels. Use green for takeable, yellow for claimed, and grey
   for waiting. After the graph, add a one-line legend and name the longest
   open chain and any ticket where branches converge, if present.
5. Under `## Resolved`, use the columns `# | Ticket | Type`. List every closed
   ticket in number order and link it by title. Include tickets closed as out
   of scope and record the reason in the effort's index.

## Wayfinding

- Map: `ai-works/.scratch/<feature>/map.md`, with Notes,
  Decisions-so-far, and Fog sections.
- Child tickets use the ticket paths above.
- Record `Type: research`, `prototype`, `grilling`, or `task`.
- Wayfinding status starts as `open`, becomes `claimed` before
  work starts, and becomes `resolved` when answered.
- Record dependencies as `Blocked by: NN, NN`.
  A ticket is unblocked when all listed tickets are resolved.
- Select the lowest-numbered open, unblocked, unclaimed ticket.
- To resolve a ticket, append an `## Answer`, set its status to
  `resolved`, and add a summary and link to the map's
  Decisions-so-far section.

## Grilling operations

Used by `/grill-with-docs`, `/grill-me`, or `grilling`.

- Questions should use an editorial voice (skill), and make use of concrete example whenever it is suitable for a better comprehension.
    - Regardless of what the editorial-voice skill might say, do keep using your question iconography and presentation/structure as originally intended.
- Grilling sessions that span several rounds of question should keep numbering their question upwards, instead of resetting to "Q1" for every round.

## Research operations

Used by `/research`.

The resulting research document is primarily intended as reusable knowledge for
subsequent AI-assisted engineering investigations and design discussions, while
remaining readily understandable by a human engineer.

## Brain capture

Before finishing tracker, Wayfinder or grilling work, use the brain skill for
new project decisions and relevant ticket discussions, chats or work logs.
Use the current brain unless the maintainer explicitly names more than one.
The maintainer authorises saving this project material to the current brain
without asking again. Tag captures and related wiki pages with `openide`.

Identify relevant conversations from their prompts and referenced files, even
when the working directory belongs to another project. Keep the thread ID or
source link, available timestamps and the relevant ticket, spec or map path.
For an agreed decision, capture the reason and cite the exchange in the wiki.

For grilling, capture every question and reply verbatim, in order, with speakers
and question numbers. Include follow-ups, displayed choices, submitted form
answers and corrections. Check the wording against the original. Mark unanswered
questions as open and missing turns as gaps. Attribute any surviving summary.

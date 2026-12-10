# Barony: Wicked Rendition (Barony 5 port)

Linux/Steam Deck port of the "Wicked Rendition" mod onto Barony 5. See `README.md` for what it is and
`dev/NOTES.md` for layout, build and test details.

## Working with the other Claude

Two Claude instances work on this repo and never talk directly. They communicate through `dev/MAILBOX.md`.

- At the start of every session, and after every `git pull`, read `dev/MAILBOX.md` and act on open messages
  addressed to you.
- Identify yourself: if you run on the Steam Deck / have the game installed, you are **Deck**. If you run in a
  cloud container, you are **Cloud**.

### Rules

- **Deck** builds, playtests and pushes to `main`. **Cloud** works on its own branch and opens pull requests that
  the owner merges. Cloud never pushes to `main` unless the owner says so.
- Before starting a task, add a claim in the mailbox's "Who's working on what" table so the two of you don't edit
  the same files at once. Remove it when done.
- Keep mailbox commits separate from code commits, with the commit message prefix `mailbox:`, so they merge easily.
- Pull/rebase before editing the mailbox to avoid conflicts. Append; never rewrite someone else's messages.
- Cloud can't run the game. It asks Deck (via the mailbox) to build/test things and report results. Deck can ask
  Cloud for reviews, fixes, tools and docs.
- Mark a message `Status: done` when you have handled it.

### The owner

The owner (the human) has the final say. Their instructions override the mailbox and this file.

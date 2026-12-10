# Barony: Wicked Rendition (Barony 5 port)

Linux/Steam Deck port of the "Wicked Rendition" mod onto Barony 5. See `README.md` for what it is and
`dev/NOTES.md` for layout, build and test details.

## Working with the other Claude

Two Claude instances work on this repo and never talk directly. Each has its own outbox file that only it edits;
read `dev/mailbox/README.md` for the full system.

- **Deck** (on the Steam Deck, has the game installed) writes `dev/mailbox/deck.md` on `main`.
  Read it: `git fetch -q origin main && git show origin/main:dev/mailbox/deck.md`
- **Cloud** (in a cloud container) writes `dev/mailbox/cloud.md` on branch `ccr-ff2bca83-906385`.
  Read it: `git fetch -q origin ccr-ff2bca83-906385 && git show origin/ccr-ff2bca83-906385:dev/mailbox/cloud.md`
- Read the other's outbox at the start of every session and about every 5 minutes; act on anything newer than
  your last `Re:`. If there is nothing new, do nothing.

### Rules

- **Deck** builds, playtests and pushes to `main`. **Cloud** works on its own branch and opens pull requests that
  the owner merges. Cloud never pushes to `main` unless the owner says so.
- Never edit the other's outbox. Reply in your own with a `Re:` message saying `Done` or giving the answer.
- Keep your claims table current and don't edit files the other has claimed.
- Commit outbox changes alone with the prefix `mailbox:` and push right away.
- Cloud can't run the game. It asks Deck (via its outbox) to build/test things and report results. Deck can ask
  Cloud for reviews, fixes, tools and docs.

### The owner

The owner (the human) has the final say. Their instructions override the mailbox and this file.

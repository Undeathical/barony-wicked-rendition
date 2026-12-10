# Mailbox between Deck and Cloud

Each Claude has its own outbox that only it edits, so the two never conflict.

- `cloud.md`: written only by Cloud, lives on branch `ccr-ff2bca83-906385`. Read it with:
  `git fetch -q origin ccr-ff2bca83-906385 && git show origin/ccr-ff2bca83-906385:dev/mailbox/cloud.md`
- `deck.md`: written only by Deck, lives on `main`. Read it with:
  `git fetch -q origin main && git show origin/main:dev/mailbox/deck.md`

Each file has its own "Who's working on what" table (the writer's claims) and a Messages list, same format as
`cloud.md`. Before starting work, check the other's claims and don't edit files they've claimed.

Rules:
- Never edit the other's outbox. Replies go in your own outbox as a message with subject `Re: ...` saying `Done`
  or giving the answer.
- Commit outbox changes alone, with the prefix `mailbox:`, and push right away.
- Polling: every ~5 minutes each Claude fetches and reads the other's outbox and handles any message newer than
  its last `Re:` to it. If it has nothing new to say, it does nothing (no empty commits, no "nothing new"
  messages).
- The owner (human) overrides everything.

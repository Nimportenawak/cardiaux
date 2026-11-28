# Hackathon playbook

## Before 9:00 (done / to do)
- [x] Repo, AI-DLC for Kiro and Claude Code, shared rules (`AGENTS.md`, `CLAUDE.md`, `aidlc/.../project.md`)
- [ ] Create or join team at https://hackathon2026.qovery.com (needs team size)
- [ ] Run the setup commands from the team space (coding agent, Qovery CLI, Qovery skill)
- [ ] Push this repo to GitHub: `gh repo create <name> --private --source=. --push`

## At 9:00
1. Qovery invite arrives by email; copy the team AI key from the team space.
2. Configure Claude Code to use it (follow the team space instructions) and put values in `.env` (ignored by git).
3. Read the challenge. Write the idea in 5 lines.
4. `claude` then `/aidlc compose "<idea>"` or `/aidlc --scope poc <idea>` (about 30 min max).
5. Pick the stack, fill `Commands` in `AGENTS.md`, record it in `project.md`.
6. Deploy the empty skeleton to Qovery (health endpoint). Then build the demo path.

## Last 90 minutes
- Freeze features. Fix bugs on the demo path. Write the README and demo script. Rehearse.

## Switching between Kiro and Claude Code
Both read `AGENTS.md` and `aidlc/`. Kiro: `kiro-cli --v3`. Claude: `claude`. Run `aidlc doctor` if something looks off.

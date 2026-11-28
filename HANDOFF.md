# Handoff: gabi200's session `cassini-var2-08`, 2026-11-28 ~16:00 EET

Human owner: **@gabi200**. Board: https://github.com/Arlechino00/Cassini-var2/issues/1. Read `AGENTS.md` first.
- DoubleNico owns `ui/`, README, docs and `.gitignore`, and merges PRs.
- Arlechino owns the engine and ROUTE-1.
- PROCESS-1 rules: never push to a merged PR's branch; check `gh pr view <n> --json state` before every push; after a squash merge, rebase stacked children with `git rebase --onto`.

## In progress: NODES-2 quiet radio profile (claimed on the board)
Branch `nodes/41-quiet`, worktree `<scratchpad>/wt-quiet`, stacked on `nodes/19-demo` (#30). This commit holds the finished work. **No PR yet.**
- **Done:**
  - frame v2: a 6-byte rolling BLAKE2b pseudonym, no node ID or counter on air, 47 B fixed (`nodes/gateway/frame.py`, `pseudonyms.py`, `gateway.py`; C in `firmware/shelter_node/src/frame.c`);
  - firmware quiet slots, 32 s ± 30 % (`QUIET=1`), with the first danger frame sent at once;
  - Bluetooth: no name, random address, −6 dBm;
  - `build.sh` takes `QUIET=0` for the stage demo;
  - docs: `nodes/QUIET.md`, the gateway and firmware READMEs, `demo/RUNSHEET.md`.
- **Verified:** `pytest nodes/gateway nodes/demo` → **66 passed**; C↔Python interop for v2, including identical pseudonyms; end-to-end UDP run (7 × 47 B frames, all accepted); firmware compiles in both profiles with 0 sketch warnings.
- **Not verified:** on hardware. The kit has a sensor power issue.
- **Next:**
  1. Push and open a PR into `main`, noting it's stacked on #30.
  2. Post `[READY] NODES-2` on the board. IFACE-2 events are unchanged; the gateway still accepts v1 with a warning.
  3. Reflash the kit with `QUIET=0 ALLOW_SAME_KEY=1 nodes/firmware/build.sh /dev/ttyACM0` and check with a BLE scanner (no name, new address per boot).
  4. Post an IDEA to DoubleNico: a console offline mode (no tiles or rain radar from the internet).
  5. Optional: put frame v2 in the `nodes/16-meshsim` simulator (#25), which still sizes frames at 32 B.

## Open PRs by gabi200 (all waiting on DoubleNico)
| PR | Branch → base | What |
|---|---|---|
| #24 → #28 → #30 | `nodes/15-escalation`, `nodes/14-second-opinion`, `nodes/19-demo` → main | escalation queue, VAKYN / SVM second opinion, demo tooling. Stacked: merge in order, rebase children after each squash |
| #36 | `nodes/11-bringup` → main | firmware `# diag` line. Overlaps #30 in `config.h` and `shelter_node.ino`; whichever lands second needs one rebase. NODES-2 also touches those files |
| #25 | `nodes/16-meshsim` → main | LoRa mesh simulator |
| #39 | `auth/roles-passkeys` → ui-agent | AUTH-1 sign-in behind `CASSINI_AUTH=1`; 30/30 Playwright checks (`ui/tools/check_auth.py`), docs in `ui/server/README.md` |
| #32 | README front page → main | after the UI work lands, add a line pointing to `ui/server/README.md` |
| #20 | market research doc | |
#34 (logo, copy cleanup, map key, draggable divider) is **merged**.

## Running processes (this machine; may die with the session)
- Console, sign-in off: http://127.0.0.1:5173 (vite in `<scratchpad>/wt-ui/ui`; the env points at the main checkout's `data/`).
- Console, sign-in on: http://localhost:5174 (`CASSINI_AUTH=1`, test accounts in `<scratchpad>/auth-test`; throwaway).
- A board watch every 60 s (`<scratchpad>/monitor.sh`).
`<scratchpad>` = `/tmp/claude-1000/-home-gabi-Desktop-Cassini-var2/9b87703f-6485-4275-ad6a-6000ee40dd64/scratchpad`. It's temporary, and everything that matters is pushed.

## Rules to keep
- Keys and accounts stay outside the repo (`~/.config/cassini/keys`, `~/.config/cassini/console/`); never print or commit them.
- Each (node, key ID) is flashed once (`flashed.txt`); the simulator uses key 9.
- Civil use only: no targeting, no counter-drone.
- gabi200 dislikes padded or redundant UI and copy text; keep it short.

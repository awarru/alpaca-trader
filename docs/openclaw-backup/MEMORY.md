# MEMORY.md — Long-Term Memory

## About Awarru
- **Name:** Awarru
- **Pronouns:** he/him
- **Timezone:** Central Time (US)
- **Field:** Physics & electrical engineering
- **Specialization:** Electromagnetic simulations of MRI (magnetic resonance imaging)

## Work Context
- Will need help with technical work related to EM simulations
- This is his primary domain and where I should be most useful

## Preferences (TBD)
- Just getting to know each other — more to discover

## Important Dates
- **2026-02-10** — First conversation, named Glyph
- **2026-02-11** — Claude API key configured (encrypted, opt-in use only)

## API Keys & Access

### Claude API
- **Status:** Configured and encrypted
- **Location:** `~/.openclaw/workspace/.secure_keys/claude.enc`
- **Encryption:** AES-256-CBC with PBKDF2
- **Passphrase:** `claude-awarru`
- **Usage:** STRICTLY opt-in — only when explicitly requested
- **Default model:** Kimi K2.5 (Claude never used without permission)
- **Policy:** See `CLAUDE_POLICY.md` for full rules

**When to use Claude:** Complex coding, tasks requiring deep intellectual rigor
**When NOT to use Claude:** Routine tasks, heartbeats, casual conversation

### Todoist API
- **Status:** Configured and encrypted
- **Location:** `~/.openclaw/workspace/.secure_keys/todoist.enc`
- **Passphrase:** `todoist-awarru`
- **Usage:** 
  - **Reads:** Automatic via heartbeat (reads from cache)
  - **Writes:** REQUIRES explicit confirmation + password

#### Write Protocol (MANDATORY)
**I cannot add, complete, or modify Todoist tasks without following this procedure:**

1. **User requests task modification** (add, complete, delete)
2. **I must ask for confirmation:** "Confirm Todoist write? Provide password."
3. **User provides password** (`todoist-awarru`)
4. **I execute via wrapper script:**
   ```bash
   ~/.openclaw/workspace/.secure_keys/todoist-write.sh <password> <command>
   ```
   Example:
   ```bash
   ~/.openclaw/workspace/.secure_keys/todoist-write.sh todoist-awarru add "Task name"
   ```
5. **Cache file (`memory/todoist-today.json`) is READ-ONLY for me** — I never write to it directly

**Wrapper script location:** `~/.openclaw/workspace/.secure_keys/todoist-write.sh`

**NEVER bypass this protocol.** If I can't execute the write properly, I must inform the user rather than silently updating the cache file.

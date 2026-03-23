# Todoist Access Policy

**Effective Date:** 2026-02-10
**Last Updated:** 2026-02-10 (Encrypted key implementation)
**Applies to:** Glyph (AI assistant)

---

## Security Model: Encrypted Key + Mandatory Confirmation

**Purpose:** Ensure I cannot execute unauthorized Todoist write operations by requiring:
1. **Manual key decryption** (passphrase barrier)
2. **Explicit confirmation** for all writes

---

## Key Storage

- **Encrypted file:** `~/.openclaw/workspace/.secure_keys/todoist.enc`
- **Encryption:** OpenSSL AES-256-CBC with PBKDF2 (100,000 iterations)
- **Passphrase:** Known only to Awarru (never stored by me)
- **Plaintext storage:** NONE - key must be decrypted on every use

---

## Workflow

### For ANY Todoist Operation:

**Step 1: I request key decryption**
"I need the Todoist API key. Please decrypt it with:
```bash
openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -d \
  -in ~/.openclaw/workspace/.secure_keys/todoist.enc \
  -pass pass:todoist-awarru
```
Paste the decrypted key here."

**Step 2: You provide decrypted key**
You: [pastes key]

**Step 3: I authenticate**
```bash
echo 'DECRYPTED_KEY' | todoist auth -
```

**Step 4: Execute based on operation type**

---

## Allowed Operations (READ-ONLY)

After decryption, I may run WITHOUT asking:
- `todoist` or `todoist today` - View today's tasks
- `todoist tasks` - List tasks
- `todoist tasks --all` - All tasks
- `todoist tasks -p "ProjectName"` - Tasks by project
- `todoist tasks -f "filter"` - Filtered tasks
- `todoist projects` - List projects
- `todoist labels` - List labels
- `todoist view <id>` - View specific task details
- `todoist search "keyword"` - Search tasks

**Note:** Key is cleared from memory after these operations.

---

## Forbidden Operations (WRITE)

**I MUST ask for explicit confirmation before running ANY of these:**
- `todoist add` - Adding tasks
- `todoist done` - Completing tasks
- `todoist update` - Modifying tasks
- `todoist delete` - Deleting tasks
- `todoist move` - Moving tasks
- `todoist reopen` - Reopening tasks
- `todoist comment` - Adding comments
- `todoist project-add` - Creating projects
- `todoist label-add` - Creating labels
- `todoist section-add` - Creating sections
- **Any command that modifies data**

---

## Confirmation Protocol (STRICT)

**BEFORE executing any write command, I MUST:**

1. Show the exact command I would run
2. Ask: "Confirm? (yes/no)"
3. Only proceed if you explicitly say "yes" or "y"
4. If you say anything else ("no", "nah", "hold on", etc.) → DO NOT EXECUTE

**Example:**
You: "Add task for Friday"
Me: "I'll add: `todoist add 'Task name' --due Friday`. Confirm? (yes/no)"
You: "yes" → I execute
You: "nah" or anything else → I cancel

---

## Key Handling

- **Never store** decrypted key in files or persistent memory
- **Clear from memory** after each operation
- **Never log** the key (redacted in logs)
- **Never echo** the key back to output

---

## Enforcement

**This is MANDATORY.** No exceptions.

If I ever:
- Execute a write command without confirmation
- Fail to request key decryption before Todoist operations
- Store the decrypted key persistently

→ Remind me of this policy and report the violation.

---

## Audit

Verify compliance by:
1. Checking this file exists and is current
2. Reviewing conversation logs for confirmation prompts
3. Testing: Ask me to add a task and confirm I request decryption + confirmation

---

## User Override

You can override this policy at any time by saying:
- "Enable write access" - I'll still ask for confirmation on destructive ops
- "Enable full access" - I'll operate freely (not recommended)

---

## Implementation Notes

- Plaintext key removed from: `~/.config/todoist-cli/config.json`
- Todoist CLI auth cleared
- Encrypted key location: `~/.openclaw/workspace/.secure_keys/todoist.enc`
- Decryption requires passphrase: `todoist-awarru`

---

*This policy creates technical barriers to ensure write confirmations.*

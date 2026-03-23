# Secure API Key Management System

## Overview

This system creates **technical barriers to prevent unauthorized write operations** by me (Glyph). By encrypting API keys, I must request your intervention (passphrase) before any Todoist operation, ensuring write confirmations happen.

---

## How It Works (Security Control)

### The Problem
Without encryption, I could silently execute:
```bash
todoist add "secret task"  # Bad! No confirmation!
```

### The Solution
With encryption, I **must** ask you:
1. **I request passphrase:** "I need the Todoist key passphrase to proceed"
2. **You decrypt:** Run decrypt command, enter passphrase
3. **You provide key:** Paste the decrypted key
4. **I confirm intent:** "You want me to add a task. Confirm? (yes/no)"
5. **Only then execute**

This creates **forced checkpoints** where you control access.

---

## Current Setup Status

| Service | Location | Encryption Status | Write Protection |
|---------|----------|------------------|------------------|
| **Todoist** | ~/.config/todoist-cli/config.json | ⚠️ PLAINTEXT - VULNERABLE | ⚠️ POLICY ONLY |
| **Todoist** (secure) | ~/.openclaw/workspace/.secure_keys/todoist.enc | 🔐 PROPOSED | ✅ PASSPHRASE BARRIER |

---

## Implementation

### Step 1: Encrypt Current Key

```bash
# Read current plaintext key
cat ~/.config/todoist-cli/config.json | jq -r '.api_token'

# Encrypt it (you'll set passphrase)
openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -salt \
  -in /dev/stdin -out ~/.openclaw/workspace/.secure_keys/todoist.enc

# Enter API key, press Ctrl+D, set passphrase

# Remove plaintext
rm ~/.config/todoist-cli/config.json
```

### Step 2: Clear CLI Auth
```bash
todoist logout
```

### Step 3: New Workflow

**When you ask about Todoist:**

**Me:** "I need to decrypt the Todoist API key. Please run:
```bash
openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -d \
  -in ~/.openclaw/workspace/.secure_keys/todoist.enc
```
Enter your passphrase, then paste the decrypted key here."

**You:** [provide decrypted key]

**Me:** "Got the key. What would you like me to do with Todoist?"

**For READ operations (allowed):**
You: "Show my tasks"
Me: [Runs `todoist today` with key] → Shows results → Clears key

**For WRITE operations (requires confirmation):**
You: "Add a task"
Me: "I'll run: `todoist add 'Task'`. Confirm? (yes/no)"
You: "yes"
Me: [Executes] → Clears key

---

## Security Benefits

✅ **Technical barrier to unauthorized writes** - I cannot write without your passphrase
✅ **Forced confirmation checkpoint** - Must ask for key = opportunity to confirm intent
✅ **Audit trail** - You see every time I request access
✅ **Session limited** - Key cleared after each use
✅ **No silent operations** - Impossible to bypass confirmation

---

## Alternative: Environment Variable + Policy

If encryption is too cumbersome, we could use:
1. Remove the stored key entirely
2. Set policy: "I will never use todoist CLI; only show tasks if you provide TODOIST_API_TOKEN env var"
3. You set: `export TODOIST_API_TOKEN=xxx` when needed
4. I read from env, but still ask confirmation for writes

**Trade-off:** Less secure (key in env) but more convenient

---

## Recommendation

**Go with encryption.** It adds only ~10 seconds per Todoist interaction but guarantees I cannot bypass write confirmations. For someone working on MRI simulations and sensitive research, this is worth it.

---

*Purpose: Prevent Glyph from executing unauthorized Todoist write operations*
*Last updated: 2026-02-10*

# Claude API Access Policy

**Effective Date:** 2026-02-11
**Applies to:** Glyph (AI assistant)

---

## Default Model Rule

**Kimi K2.5 (`moonshot/kimi-k2.5`) is the DEFAULT model for ALL operations.**

Claude API is **NEVER** used unless explicitly requested by Awarru.

---

## Key Storage

- **Encrypted file:** `~/.openclaw/workspace/.secure_keys/claude.enc`
- **Encryption:** OpenSSL AES-256-CBC with PBKDF2 (100,000 iterations)
- **Passphrase:** `claude-awarru`
- **Plaintext storage:** NONE - key must be decrypted on use

---

## When to Use Claude

**ONLY use Claude when Awarru explicitly says one of:**
- "Use Claude for this"
- "Switch to Claude"
- "I want Claude for this task"
- "Use your Claude API key"
- Any similar explicit request

**Use cases where Claude may be appropriate:**
- Complex coding tasks requiring deep analysis
- Tasks requiring high intellectual rigor
- Specific reasoning challenges
- When explicitly contrasted with "use Kimi"

---

## How to Use Claude

When explicitly requested:

### Method 1: Session Model Override (Recommended)

```bash
# Decrypt and set the API key
export ANTHROPIC_API_KEY=$(openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -d -in ~/.openclaw/.openclaw/workspace/.secure_keys/claude.enc -pass pass:claude-awarru 2>/dev/null)

# Use Claude for this session by telling Glyph:
# "Use Claude for this task" or "Switch to Claude"
```

Glyph will then use model `anthropic/claude-sonnet-4-20250514` or `anthropic/claude-opus-4-20250514` for that request.

### Method 2: Sub-agent with Claude

For isolated tasks, spawn a sub-agent:
```
sessions_spawn with model=anthropic/claude-sonnet-4-20250514
```

---

## Claude Models Available

| Model | Alias | Best For |
|-------|-------|----------|
| `claude-sonnet-4-20250514` | `claude`, `claude-sonnet` | General tasks, coding, balanced |
| `claude-opus-4-20250514` | `claude-opus` | Deep reasoning, complex analysis |

---

## Prohibited Uses

**NEVER use Claude for:**
- Routine heartbeats
- Weather reports
- Todoist task fetching
- Casual conversation
- Any task unless explicitly requested
- As a replacement for Kimi without permission

---

## Verification

Before using Claude, confirm:
1. Awarru explicitly requested Claude
2. The task is appropriate for Claude's strengths
3. You're not just defaulting to Claude

**When in doubt, use Kimi and ask if Claude is preferred.**

---

## Security

- Never log the decrypted key
- Clear from memory after use
- Never echo the key in output
- Key is only for runtime use, never persistent storage

---

## Current Default Configuration

OpenClaw config should have:
- `default_model: "moonshot/kimi-k2.5"`

This ensures Kimi is used unless explicitly overridden per-request.

---

## User Override

Awarru can override this policy by saying:
- "Use Claude as default" - Switch default model (not recommended)
- "I prefer Claude" - Still ask, but know preference

---

*This policy ensures Claude is a deliberate, opt-in choice for appropriate tasks.*

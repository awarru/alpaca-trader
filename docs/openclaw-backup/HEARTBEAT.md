# HEARTBEAT.md

# Daily Tasks

## Weather Report (Every Heartbeat)
**Task:** Send current weather for Washington DC
**API:** Open-Meteo
**Location:** 38.9072°N, 77.0369°W, Fahrenheit
**Fetch:** https://api.open-meteo.com/v1/forecast?latitude=38.9072&longitude=-77.0369&current_weather=true&temperature_unit=fahrenheit
**Map weathercode:** 0=Clear, 1-3=Partly cloudy, 45-48=Fog, 51-55=Drizzle, 61-65=Rain, 71-77=Snow, 95-99=Thunderstorm
**Send:** "🌤️ DC Weather: [temp]°F, [condition]" to Telegram 8289954477

## Todoist Tasks (Every Heartbeat)
**Logic:** 
1. Check if `memory/todoist-today.json` exists and has today's date
2. If NO (first heartbeat of day): Query Todoist via API, save tasks to file
3. If YES (subsequent heartbeats): Read tasks from file (CACHE IS READ-ONLY FOR GLYPH)
4. Display tasks after weather report

**Auth:** Decrypt key first:
```bash
export TODOIST_API_TOKEN=$(openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -d -in /home/openclaw/.openclaw/workspace/.secure_keys/todoist.enc -pass pass:todoist-awarru 2>/dev/null)
```
**Query command:** `todoist today`
**Storage:** `memory/todoist-today.json` format: {"date": "2026-02-10", "tasks": [...]}
**Display format:** 
```
📋 Today's Tasks:
• Task 1
• Task 2
```

**⚠️ IMPORTANT - WRITE PROTOCOL:**
- **I (Glyph) am NOT allowed to write to the cache file directly**
- **Adding, completing, or modifying tasks requires user confirmation + password**
- See MEMORY.md for write procedure

**Note:** If Todoist fails, skip silently (don't spam errors)

---

## Trading Strategy P&L Report (Every Heartbeat)
**Task:** Report P&L for MomentumMeanReversion strategy
**Script:** `projects/alpaca-trader/scripts/strategy_runner.py --pnl-only`
**Location:** `/home/openclaw/.openclaw/workspace/projects/alpaca-trader`
**Command:**
```bash
cd /home/openclaw/.openclaw/workspace/projects/alpaca-trader && PYTHONPATH=src:.local python3 scripts/strategy_runner.py --pnl-only
```
**Send Output:** To Telegram 8289954477

**Note:** Market hours check before running (9:30 AM - 4:00 PM ET, Mon-Fri)

---

## Execution Order
1. Fetch weather → Send weather message
2. Check todoist cache date
3. If new day: Query Todoist → Save to cache (only during heartbeat refresh)
4. Read cache → Send tasks message
5. **If market open:** Run strategy P&L → Send report

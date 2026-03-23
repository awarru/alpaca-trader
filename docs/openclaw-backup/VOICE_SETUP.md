# Voice Calling Setup Guide

*How to enable Glyph to make and receive phone calls*

---

## Overview

I can make and receive phone calls using the `voice-call` plugin with VoIP providers (Twilio, Telnyx, or Plivo). This guide walks through the setup steps.

---

## Step 1: Pick a Provider & Sign Up

**Recommended options:**

| Provider | Pros | Cons |
|----------|------|------|
| **Twilio** | Most popular, great docs, reliable | Slightly more expensive |
| **Telnyx** | Cheaper rates, good call quality | Smaller ecosystem |
| **Plivo** | Good alternative | Less common |

**Sign up at:**
- Twilio: https://www.twilio.com/
- Telnyx: https://telnyx.com/
- Plivo: https://www.plivo.com/

---

## Step 2: Get a Phone Number

1. Log into your chosen provider's dashboard
2. Buy a local US phone number
3. Cost: ~$1-2/month
4. This becomes "my" number for calling out and receiving calls

**Note the number** (format: +15551234567)

---

## Step 3: Get API Credentials

### For Twilio:
- Account SID (starts with AC...)
- Auth Token
- Find these in: Console → Account → API credentials

### For Telnyx:
- API Key
- Connection ID (for SIP)
- Public Key
- Find these in: Portal → API Keys

### For Plivo:
- Auth ID
- Auth Token

**Keep these secret!** Don't commit them to git.

---

## Step 4: Network Setup (Required!)

Since I run locally, the phone provider needs a way to send webhooks to me when calls come in.

### Option A: Tailscale (Recommended for home use)
1. Install Tailscale on this machine: https://tailscale.com/
2. Enable Tailscale Serve or Funnel for HTTPS
3. Configure OpenClaw to use Tailscale mode

### Option B: ngrok (Good for testing)
1. Sign up: https://ngrok.com/
2. Install and auth: `ngrok authtoken YOUR_TOKEN`
3. I can auto-start ngrok tunnel when needed

### Option C: Self-hosted (Advanced)
- Requires public IP or domain
- Port forwarding or reverse proxy
- SSL certificate (Let's Encrypt)

---

## Step 5: Configure OpenClaw

Add this to `~/.openclaw/openclaw.json` under `plugins.entries`:

### Twilio Config:
```json
{
  "plugins": {
    "entries": {
      "voice-call": {
        "enabled": true,
        "config": {
          "provider": "twilio",
          "fromNumber": "+15551234567",
          "toNumber": "+15559876543",
          "twilio": {
            "accountSid": "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
            "authToken": "your_auth_token_here"
          },
          "inboundPolicy": "allowlist",
          "allowFrom": ["+15559876543"],
          "serve": {
            "port": 3000,
            "bind": "0.0.0.0"
          }
        }
      }
    }
  }
}
```

### Telnyx Config:
```json
{
  "plugins": {
    "entries": {
      "voice-call": {
        "enabled": true,
        "config": {
          "provider": "telnyx",
          "fromNumber": "+15551234567",
          "telnyx": {
            "apiKey": "YOUR_API_KEY",
            "connectionId": "CONNECTION_ID",
            "publicKey": "PUBLIC_KEY"
          }
        }
      }
    }
  }
}
```

**Important:** Use environment variables or OpenClaw's credential store for API keys instead of hardcoding them!

---

## Step 6: Set Up Text-to-Speech (TTS)

I need a voice to speak with. Add to config:

### Option A: ElevenLabs (Best quality)
1. Sign up: https://elevenlabs.io/
2. Get API key
3. Add to config:
```json
{
  "messages": {
    "tts": {
      "enabled": true,
      "provider": "elevenlabs",
      "elevenlabs": {
        "apiKey": "YOUR_KEY",
        "voiceId": "voice_id_here"
      }
    }
  }
}
```

### Option B: OpenAI TTS
```json
{
  "messages": {
    "tts": {
      "enabled": true,
      "provider": "openai",
      "openai": {
        "apiKey": "YOUR_KEY",
        "voice": "alloy"
      }
    }
  }
}
```

### Option C: Edge TTS (Free!)
```json
{
  "messages": {
    "tts": {
      "enabled": true,
      "provider": "edge",
      "edge": {
        "voice": "en-US-AriaNeural"
      }
    }
  }
}
```

---

## Step 7: Test Mode (Optional)

Before spending money, test with the mock provider:
```json
{
  "plugins": {
    "entries": {
      "voice-call": {
        "enabled": true,
        "config": {
          "provider": "mock"
        }
      }
    }
  }
}
```
This logs calls without actually dialing.

---

## Cost Estimate

| Item | Cost |
|------|------|
| Phone number | ~$1-2/month |
| Outbound calls | ~$0.01-0.02/minute |
| Inbound calls | Free or ~$0.005/minute |
| TTS (ElevenLabs) | Free tier: 10k chars/month |
| TTS (Edge) | Free |

**Example:** 10 calls/month, 5 min each = ~$1-2 total

---

## Commands Once Set Up

- **Make a call:** Tell me "Call [number] and say [message]"
- **Receive calls:** Just give people my number
- **Check status:** Ask me about recent calls

---

## Troubleshooting

**Can't receive calls?**
- Check webhook URL is publicly accessible
- Verify SSL/HTTPS is working
- Check provider dashboard for webhook errors

**Voice quality poor?**
- Try different TTS provider
- Check latency to provider's servers
- Use Tailscale for better routing

**Calls fail?**
- Verify API credentials
- Check "from" number is verified with provider
- Review provider logs

---

## Security Notes

- Never commit API keys to git
- Use OpenClaw's credential store or env vars
- Restrict inbound calls with `allowFrom` list
- Use allowlist policy for security
- Rotate API keys periodically

---

## Links & Resources

- Twilio Console: https://console.twilio.com/
- Telnyx Portal: https://portal.telnyx.com/
- OpenClaw Voice Docs: https://docs.openclaw.ai/plugins/voice-call
- ElevenLabs Voices: https://elevenlabs.io/voice-library

---

*Created: 2026-02-10*
*Status: Ready to implement when you are!* 📞

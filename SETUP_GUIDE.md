# Setu — Step by Step Setup Guide (Trial Version)

---

## What you need before starting
- Your Supabase project URL and service role key (same as BhaiyaBot)
- Your Twilio Account SID and Auth Token (same as BhaiyaBot)
- A GitHub account
- A Render account (same as BhaiyaBot)

---

## STEP 1 — Set up the database (Supabase)

1. Go to https://supabase.com and sign in
2. Open your existing project (same one used for BhaiyaBot)
3. Click **SQL Editor** in the left sidebar
4. Click **New query**
5. Copy and paste the entire contents of `supabase_setup.sql`
6. Click **Run** (or press Ctrl+Enter)

**How to verify it worked:**
- Click **Table Editor** in the left sidebar
- You should see two new tables: `setu_users` and `setu_matches`
- If they appear, you're done with Step 1 ✅

---

## STEP 2 — Upload code to GitHub

1. Go to https://github.com and sign in
2. Click the **+** button (top right) → **New repository**
3. Name it: `setu`
4. Set visibility to **Private**
5. Click **Create repository**
6. On the next screen, click **uploading an existing file**
7. Drag and drop all 4 files at once:
   - `main.py`
   - `requirements.txt`
   - `render.yaml`
   - `supabase_setup.sql`
8. Scroll down, click **Commit changes**

**How to verify:** You should see all 4 files listed in your new repo ✅

---

## STEP 3 — Deploy to Render

1. Go to https://dashboard.render.com and sign in
2. Click **New +** → **Web Service**
3. Click **Connect account** next to GitHub (if not already connected)
4. Find and select your `setu` repository
5. Render will auto-fill most settings from `render.yaml`
6. Confirm these settings are correct:
   - Name: `setu-bot`
   - Runtime: `Python`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

7. Scroll down to **Environment Variables** and add these 5 variables:

| Key | Where to find it |
|-----|-----------------|
| `TWILIO_ACCOUNT_SID` | Twilio Console → Account Info |
| `TWILIO_AUTH_TOKEN` | Twilio Console → Account Info |
| `TWILIO_SANDBOX_NUMBER` | Type exactly: `whatsapp:+14155238886` |
| `SUPABASE_URL` | Supabase → Settings → API → Project URL |
| `SUPABASE_KEY` | Supabase → Settings → API → service_role key (starts with eyJ...) |

8. Click **Create Web Service**
9. Wait 2–4 minutes for the build to finish
10. Copy your URL — it looks like: `https://setu-bot.onrender.com`

**How to verify:**
- Open your Render URL in a browser
- You should see: `{"app":"Setu","version":"trial","status":"live"}`
- This means your server is running ✅

---

## STEP 4 — Connect Twilio to your server

1. Go to https://console.twilio.com
2. In the left menu: **Messaging** → **Try it out** → **Send a WhatsApp message**
3. Scroll to the bottom of that page to find **Sandbox Settings**
4. In the field **"When a message comes in"**, enter:
   ```
   https://setu-bot.onrender.com/webhook
   ```
   (Replace `setu-bot` with your actual Render URL)
5. Make sure the method dropdown says **POST**
6. Click **Save**

**How to verify:**
- The URL is saved in the Sandbox Settings
- The method is POST ✅

---

## STEP 5 — Test with two phones

You need TWO phones to test this properly — one as each stranger.

**On BOTH phones (first time only):**
1. Save this number in your contacts: `+1 415 523 8886`
2. Send the sandbox join code shown on your Twilio sandbox page
   - It looks like: `join <two-words>`
   - This is only required once per phone

**Test the matching:**

On Phone 1:
- Message: `hi`
- Bot replies with Welcome + vibe options
- Reply: `1`
- Bot says: "Searching for your stranger…"

On Phone 2 (within a few seconds):
- Message: `hi`
- Reply: `1`
- Bot immediately matches both phones

Both phones should now receive: "🌉 Bridge connected!" followed by the game starting.

Play through the game on both phones. At the end, test the *connect* command from both sides to see the mutual reveal.

---

## All commands users can type

### Getting started
| Command | What happens |
|---------|-------------|
| `hi` or `new` or `setu` | Shows welcome screen |
| `1` | Match: Fun & playful |
| `2` | Match: Deep conversations |
| `3` | Match: Trivia battle |
| `4` | Match: Random surprise |

### During a game
| Command | What happens |
|---------|-------------|
| `connect` | Signals you want to stay in touch (mutual reveal if both do it) |
| `again` | Start a new game with the same stranger |
| `new` | Leave and meet a different stranger |
| `leave` | End the session entirely |

### Frequency controls (users set their own limits)
| Command | What happens |
|---------|-------------|
| `pause` | Stop being added to the matching queue |
| `resume` | Turn matching back on |
| `once a day` | Max 1 match per day |
| `twice a day` | Max 2 matches per day |
| `3 a day` | Max 3 matches per day |
| `no limit` | No daily cap |

### Account
| Command | What happens |
|---------|-------------|
| `my settings` | Shows current status, daily limit, matches used today |
| `forget me` | Deletes all their data permanently |
| `help` | Shows all commands |

---

## Common problems and fixes

**Bot doesn't reply at all:**
- Check Render logs: Dashboard → setu-bot → Logs tab
- Make sure the webhook URL in Twilio ends with `/webhook`
- Make sure both phones have sent the sandbox join code

**"Error" appears in Render logs:**
- Most common cause: wrong Supabase key (use service_role, not anon key)
- Second most common: tables don't exist — run the SQL script again

**Users can't match each other:**
- Check `setu_users` table in Supabase — the waiting user should have `status = waiting`
- Make sure both phones are on the Twilio sandbox (sent the join code)
- Both users need to pick a vibe (type 1, 2, 3, or 4)

**Messages coming through but game not starting:**
- Check Render logs for Python errors
- The `setu_matches` table must exist — run SQL setup again if missing

---

## What to watch during the trial

Track these numbers in Supabase to understand if it's working:

1. **Total users** — `select count(*) from setu_users`
2. **Total matches** — `select count(*) from setu_matches`
3. **Mutual connections** — `select count(*) from setu_matches where p1_connect = true and p2_connect = true`
4. **Games completed** — `select count(*) from setu_matches where active = false`

Your north star metric: **mutual connections ÷ total matches**.
If this is above 15% — the product is working and people are genuinely connecting.

---

## Adding payments later

When you're ready to add payments, it's designed as a clean plugin:

1. Add a `plan` column to `setu_users`
2. Add the `PLANS` limits dictionary back to `main.py`
3. Add the `can_match()` plan check before vibe selection
4. Add the `UPGRADE_INFO` message and handle the `upgrade` command
5. Integrate Razorpay webhook for automatic upgrades

None of this touches the existing game logic — it's all additive.

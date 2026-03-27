"""
╔══════════════════════════════════════════════════════════════╗
║  SETU  —  A bridge to a stranger somewhere in the world     ║
║  "Setu" = Bridge in Sanskrit / Hindi                        ║
║                                                              ║
║  TRIAL VERSION  —  fully open, no payment gates             ║
║                                                              ║
║  Stack: FastAPI + Twilio + Supabase                         ║
║  Games: 20 Questions | Hot Takes | Confessions              ║
║         Story Duel | Trivia Battle                          ║
╚══════════════════════════════════════════════════════════════╝
"""

import os
import random
from datetime import date
from fastapi import FastAPI, Form
from fastapi.responses import PlainTextResponse
from twilio.rest import Client
from supabase import create_client, Client as SupabaseClient

app = FastAPI()

# ── Clients ────────────────────────────────────────────────────────────────
twilio  = Client(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"])
SANDBOX = os.environ["TWILIO_SANDBOX_NUMBER"]
supa: SupabaseClient = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_KEY"]
)

# ══════════════════════════════════════════════════════════════════════════
#  GAMES
# ══════════════════════════════════════════════════════════════════════════
GAMES = {
    "20q": {
        "name":  "20 Questions",
        "emoji": "❓",
        "intro": (
            "Take turns asking each other ONE question.\n"
            "Answer honestly — no filter.\n\n"
            "After 10 exchanges you'll know more about this stranger "
            "than most people you've known for years."
        ),
        "turns": 10,
        "mode":  "alternating",
    },
    "hottake": {
        "name":  "Hot Takes",
        "emoji": "🔥",
        "intro": (
            "I'll send you both the same question.\n"
            "Answer privately — I reveal both at once.\n"
            "Agree or disagree. Debate it."
        ),
        "turns": 5,
        "mode":  "simultaneous",
        "questions": [
            "Is it ever okay to ghost someone after 3 dates?",
            "Can you be truly happy in a 9–5 job?",
            "Is luck more important than hard work in life?",
            "Would you sacrifice 5 years of your life to know your life's purpose?",
            "Is social media making human connection better or worse overall?",
            "Are people who don't read books missing something essential?",
            "Would you tell a close friend their partner is cheating on them?",
            "Can you be close friends with someone you fundamentally disagree with politically?",
            "Is it selfish to not want children?",
            "Would you rather be very successful but unknown, or average but famous?",
        ],
    },
    "confess": {
        "name":  "Confession Exchange",
        "emoji": "🤫",
        "intro": (
            "Both confess something true.\n"
            "No names. No stakes. No judgment.\n\n"
            "I hold both until you've each submitted — "
            "then reveal simultaneously."
        ),
        "turns": 3,
        "mode":  "simultaneous",
    },
    "story": {
        "name":  "Story Duel",
        "emoji": "📖",
        "intro": (
            "One sentence each. Alternating.\n"
            "After 10 sentences we've built a story together.\n\n"
            "I'll read it back to you at the end."
        ),
        "turns": 10,
        "mode":  "alternating",
    },
    "trivia": {
        "name":  "Trivia Battle",
        "emoji": "🧠",
        "intro": (
            "10 questions. Both answer privately.\n"
            "Scores revealed after each one.\n\n"
            "Loser buys (virtual) chai ☕"
        ),
        "turns": 10,
        "mode":  "simultaneous",
        "questions": [
            {"q": "How many bones are in the adult human body?",   "a": "206"},
            {"q": "Which planet has the most moons?",              "a": "saturn"},
            {"q": "What year did the Berlin Wall fall?",           "a": "1989"},
            {"q": "What is the capital of Iceland?",               "a": "reykjavik"},
            {"q": "How many hearts does an octopus have?",         "a": "3"},
            {"q": "What is the smallest country in the world?",    "a": "vatican"},
            {"q": "In which year did the Titanic sink?",           "a": "1912"},
            {"q": "What element has the chemical symbol Au?",      "a": "gold"},
            {"q": "How many strings does a standard guitar have?", "a": "6"},
            {"q": "What is the longest river in the world?",       "a": "nile"},
        ],
    },
}

# Vibe → which games are eligible
VIBE_MAP = {
    "1": ["hottake", "story", "confess"],
    "2": ["20q",     "confess", "hottake"],
    "3": ["trivia"],
    "4": list(GAMES.keys()),
}

# ══════════════════════════════════════════════════════════════════════════
#  STATIC MESSAGES
# ══════════════════════════════════════════════════════════════════════════
WELCOME = (
    "🌉 *Welcome to Setu*\n"
    "_A bridge to a stranger somewhere in the world._\n\n"
    "No profiles. No photos.\n"
    "Just play a game and see what happens.\n\n"
    "Pick your vibe:\n"
    "1️⃣  Fun & playful\n"
    "2️⃣  Deep conversations\n"
    "3️⃣  Trivia battle\n"
    "4️⃣  Surprise me\n\n"
    "Reply *1*, *2*, *3* or *4* to start 🌍\n\n"
    "_Type *help* anytime for all commands._"
)

HELP_MSG = (
    "🌉 *Setu — Commands*\n\n"
    "*During a game:*\n"
    "  *connect* — signal you want to stay in touch\n"
    "  *again*   — new game, same stranger\n"
    "  *new*     — meet a different stranger\n"
    "  *leave*   — end this session\n\n"
    "*Frequency controls:*\n"
    "  *pause*       — stop being matched for now\n"
    "  *resume*      — turn matching back on\n"
    "  *once a day*  — max 1 match per day\n"
    "  *twice a day* — max 2 matches per day\n"
    "  *no limit*    — match as much as you like\n\n"
    "*Account:*\n"
    "  *my settings* — see your current setup\n"
    "  *forget me*   — delete all your data\n\n"
    "_Type *new* to start matching 🌍_"
)

# ══════════════════════════════════════════════════════════════════════════
#  DATABASE HELPERS
# ══════════════════════════════════════════════════════════════════════════
def get_user(phone: str) -> dict | None:
    r = supa.table("setu_users").select("*").eq("phone", phone).execute()
    return r.data[0] if r.data else None

def upsert_user(phone: str, name: str, data: dict):
    if get_user(phone):
        supa.table("setu_users").update(data).eq("phone", phone).execute()
    else:
        supa.table("setu_users").insert({"phone": phone, "name": name, **data}).execute()

def get_active_match(phone: str) -> dict | None:
    r = supa.table("setu_matches").select("*") \
        .or_(f"player1.eq.{phone},player2.eq.{phone}") \
        .eq("active", True).execute()
    return r.data[0] if r.data else None

def create_match(p1: str, p2: str, game: str) -> dict:
    r = supa.table("setu_matches").insert({
        "player1": p1,    "player2": p2,    "game": game,
        "round": 0,       "active": True,
        "p1_answer": None,"p2_answer": None,
        "p1_score": 0,    "p2_score": 0,
        "story": [],      "whose_turn": p1,
        "p1_connect": False, "p2_connect": False,
        "games_played": 0,
    }).execute()
    return r.data[0]

def refresh(mid: int) -> dict:
    return supa.table("setu_matches").select("*").eq("id", mid).execute().data[0]

def upd(mid: int, data: dict):
    supa.table("setu_matches").update(data).eq("id", mid).execute()

def close(mid: int):
    supa.table("setu_matches").update({"active": False}).eq("id", mid).execute()

def name_of(phone: str) -> str:
    u = get_user(phone)
    return u["name"] if u else "Stranger"

def partner_of(m: dict, phone: str) -> str:
    return m["player2"] if m["player1"] == phone else m["player1"]

def is_p1(m: dict, phone: str) -> bool:
    return m["player1"] == phone

# ══════════════════════════════════════════════════════════════════════════
#  FREQUENCY / PAUSE HELPERS
# ══════════════════════════════════════════════════════════════════════════
def matches_today(phone: str) -> int:
    r = supa.table("setu_matches").select("id") \
        .or_(f"player1.eq.{phone},player2.eq.{phone}") \
        .gte("created_at", date.today().isoformat()).execute()
    return len(r.data or [])

def can_match(user: dict) -> tuple[bool, str]:
    """Check if user is allowed to start a new match right now."""
    if user.get("paused"):
        return False, (
            "⏸️ Your matching is paused.\n"
            "Reply *resume* to start meeting strangers again."
        )
    limit = user.get("daily_limit", 999)   # default = unlimited in trial
    if limit < 999 and matches_today(user["phone"]) >= limit:
        return False, (
            f"You've set a limit of {limit} match(es) per day — "
            f"you've reached it for today.\n\n"
            "Come back tomorrow, or reply *no limit* to remove the cap."
        )
    return True, ""

def get_waiting(vibe: str, exclude: str) -> dict | None:
    r = supa.table("setu_users").select("*").eq("status", "waiting").execute()
    candidates = [
        u for u in (r.data or [])
        if u["phone"] != exclude
        and not u.get("paused")
        and (u.get("vibe") == vibe or vibe == "4" or u.get("vibe") == "4")
    ]
    return candidates[0] if candidates else None

def pick_game(vibe: str) -> str:
    opts = [g for g in VIBE_MAP.get(vibe, list(GAMES.keys())) if g in GAMES]
    return random.choice(opts) if opts else random.choice(list(GAMES.keys()))

# ══════════════════════════════════════════════════════════════════════════
#  SETTINGS COMMANDS
# ══════════════════════════════════════════════════════════════════════════
FREQ_MAP = {
    "once a day":  1,  "1 a day":  1,  "once per day":  1,
    "twice a day": 2,  "2 a day":  2,  "twice per day": 2,
    "3 a day": 3, "three a day": 3,
    "5 a day": 5, "five a day":  5,
    "no limit": 999, "unlimited": 999,
}

def handle_settings(phone: str, name: str, cmd: str) -> bool:
    """Handle frequency/account commands. Returns True if handled."""

    if cmd == "pause":
        upsert_user(phone, name, {"paused": True, "status": "idle"})
        send(phone,
             "⏸️ Matching paused.\n"
             "You won't be added to the queue until you reply *resume*.")
        return True

    if cmd == "resume":
        upsert_user(phone, name, {"paused": False})
        send(phone, "▶️ Matching resumed! Type *new* to meet a stranger.")
        return True

    if cmd in FREQ_MAP:
        n = FREQ_MAP[cmd]
        label = "no daily cap" if n == 999 else f"{n} match{'es' if n > 1 else ''} per day"
        upsert_user(phone, name, {"daily_limit": n})
        send(phone, f"✅ Set to {label}.")
        return True

    if cmd == "my settings":
        user = get_user(phone)
        if user:
            limit  = user.get("daily_limit", 999)
            used   = matches_today(phone)
            paused = "⏸️ Paused" if user.get("paused") else "▶️ Active"
            cap    = "No limit" if limit >= 999 else str(limit)
            send(phone,
                 f"⚙️ *Your Setu Settings*\n\n"
                 f"Status: *{paused}*\n"
                 f"Daily limit: *{cap}*\n"
                 f"Used today: *{used}*\n\n"
                 "_Type *help* for all commands._")
        return True

    if cmd == "forget me":
        supa.table("setu_users").delete().eq("phone", phone).execute()
        send(phone,
             "🗑️ Done. All your data has been deleted from Setu.\n"
             "Type *hi* if you ever want to come back.")
        return True

    return False

# ══════════════════════════════════════════════════════════════════════════
#  END-OF-GAME PROMPT
# ══════════════════════════════════════════════════════════════════════════
def end_options() -> str:
    return (
        "\n\n─────────────\n"
        "*connect* — signal you want to stay in touch\n"
        "*again*   — new game, same stranger\n"
        "*new*     — meet someone else\n"
        "*leave*   — end here"
    )

# ══════════════════════════════════════════════════════════════════════════
#  GAME LAUNCHER
# ══════════════════════════════════════════════════════════════════════════
def launch(p1: str, p2: str, game_key: str, match_id: int | None = None):
    """
    Create a fresh match row (or reset an existing one for replays).
    Then fire the opening messages for whichever game was chosen.
    """
    if match_id is None:
        m   = create_match(p1, p2, game_key)
        mid = m["id"]
    else:
        upd(match_id, {
            "game": game_key, "round": 0, "active": True,
            "p1_answer": None, "p2_answer": None,
            "p1_score": 0,     "p2_score": 0,
            "story": [],       "whose_turn": p1,
            "p1_connect": False, "p2_connect": False,
        })
        mid = match_id

    g     = GAMES[game_key]
    intro = f"{g['emoji']} *{g['name']}*\n\n{g['intro']}"
    send(p1, f"🌉 *Bridge connected!*\n\nMatched with a stranger.\n\n{intro}")
    send(p2, f"🌉 *Bridge connected!*\n\nMatched with a stranger.\n\n{intro}")

    if game_key == "trivia":
        q = g["questions"][0]["q"]
        send(p1, f"Q1: *{q}*")
        send(p2, f"Q1: *{q}*")

    elif game_key == "story":
        upd(mid, {"whose_turn": p1})
        send(p1, "You go first ✍️\nWrite the opening sentence of your story:")
        send(p2, "Your stranger is writing the first sentence… ✍️")

    elif game_key == "20q":
        upd(mid, {"whose_turn": p1})
        send(p1, "You go first ❓\nAsk your stranger anything:")
        send(p2, "Your stranger is about to ask you something… get ready!")

    elif game_key == "hottake":
        q = random.choice(g["questions"])
        send(p1, f"🔥 Hot take:\n\n*{q}*\n\nAnswer privately — I reveal both at once:")
        send(p2, f"🔥 Hot take:\n\n*{q}*\n\nAnswer privately — I reveal both at once:")

    elif game_key == "confess":
        prompt = (
            "Confess something true 🤫\n"
            "I hold it until they confess too — then reveal both at once:"
        )
        send(p1, prompt)
        send(p2, prompt)

# ══════════════════════════════════════════════════════════════════════════
#  GAME HANDLERS
# ══════════════════════════════════════════════════════════════════════════

# ── 20 Questions ───────────────────────────────────────────────────────────
def play_20q(m: dict, phone: str, msg: str):
    partner   = partner_of(m, phone)
    my_name   = name_of(phone)
    new_round = m["round"] + 1
    total     = GAMES["20q"]["turns"]

    upd(m["id"], {"round": new_round, "whose_turn": partner})

    to_me = f"✅ Sent! Waiting for their answer… ({new_round}/{total})"
    to_p  = f"[{my_name}] Round {new_round}/{total}:\n\n_{msg}_\n\nReply honestly:"

    if new_round >= total:
        to_me += end_options()
        to_p  += end_options()
        close(m["id"])

    send(phone, to_me)
    send(partner, to_p)


# ── Hot Takes & Confessions (simultaneous reveal) ─────────────────────────
def play_simultaneous(m: dict, phone: str, msg: str, game_key: str):
    partner = partner_of(m, phone)
    p1      = is_p1(m, phone)
    field   = "p1_answer" if p1 else "p2_answer"

    upd(m["id"], {field: msg})
    cur = refresh(m["id"])
    a1, a2 = cur["p1_answer"], cur["p2_answer"]

    if a1 and a2:
        my_a    = a1 if p1 else a2
        their_a = a2 if p1 else a1
        new_round = cur["round"] + 1
        total     = GAMES[game_key]["turns"]

        label = ("Both answers revealed! 🔥"
                 if game_key == "hottake"
                 else "Both confessions revealed! 🤫")

        reveal_me = f"*{label}*\n\nYou: _{my_a}_\n\nStranger: _{their_a}_"
        reveal_pa = f"*{label}*\n\nYou: _{their_a}_\n\nStranger: _{my_a}_"

        upd(m["id"], {"p1_answer": None, "p2_answer": None, "round": new_round})
        send(phone, reveal_me)
        send(partner, reveal_pa)

        if new_round >= total:
            send(phone,   "🎉 Complete!" + end_options())
            send(partner, "🎉 Complete!" + end_options())
            close(m["id"])
        else:
            if game_key == "hottake":
                questions = GAMES["hottake"]["questions"]
                nq = questions[new_round % len(questions)]
                send(phone,   f"Next 🔥\n\n*{nq}*\n\nAnswer privately:")
                send(partner, f"Next 🔥\n\n*{nq}*\n\nAnswer privately:")
            else:
                d = new_round + 1
                send(phone,   f"Round {d} — go a little deeper:")
                send(partner, f"Round {d} — go a little deeper:")
    else:
        icon = "🔒" if game_key == "confess" else "⏳"
        send(phone, f"{icon} Locked! Waiting for your stranger…")


# ── Story Duel ─────────────────────────────────────────────────────────────
def play_story(m: dict, phone: str, msg: str):
    partner   = partner_of(m, phone)
    story     = list(m.get("story") or [])
    story.append(msg)
    new_round = m["round"] + 1
    total     = GAMES["story"]["turns"]

    upd(m["id"], {"story": story, "round": new_round, "whose_turn": partner})

    if new_round >= total:
        full   = " ".join(story)
        finale = (
            f"📖 *Your story — complete*\n\n"
            f"_{full}_\n\n"
            f"_Two strangers. One story._"
            + end_options()
        )
        close(m["id"])
        send(phone, finale)
        send(partner, finale)
    else:
        send(phone,   f"✅ Sent! ({new_round}/{total} sentences)")
        send(partner, f"[Sentence {new_round}]\n\n_{msg}_\n\nYour turn:")


# ── Trivia Battle ──────────────────────────────────────────────────────────
def play_trivia(m: dict, phone: str, msg: str):
    partner   = partner_of(m, phone)
    questions = GAMES["trivia"]["questions"]
    ri        = m["round"]

    if ri >= len(questions):
        send(phone, "Game already finished!" + end_options())
        return

    correct   = questions[ri]["a"].lower()
    right     = correct in msg.lower().strip()
    p1        = is_p1(m, phone)
    ans_f     = "p1_answer" if p1 else "p2_answer"
    scr_f     = "p1_score"  if p1 else "p2_score"
    cur_score = m["p1_score"] if p1 else m["p2_score"]

    upd(m["id"], {ans_f: msg, scr_f: cur_score + (1 if right else 0)})
    cur = refresh(m["id"])

    if cur["p1_answer"] and cur["p2_answer"]:
        p1r = correct in (cur["p1_answer"] or "").lower()
        p2r = correct in (cur["p2_answer"] or "").lower()
        p1s, p2s = cur["p1_score"], cur["p2_score"]
        nri = ri + 1

        def result(my_a, their_a, my_r, their_r, my_s, their_s):
            return (
                f"{'✅' if my_r else '❌'} You: {my_a}\n"
                f"{'✅' if their_r else '❌'} Stranger: {their_a}\n"
                f"_(Answer: {questions[ri]['a']})_\n\n"
                f"Score: You *{my_s}* — Stranger *{their_s}*"
            )

        r1 = result(cur["p1_answer"], cur["p2_answer"], p1r, p2r, p1s, p2s)
        r2 = result(cur["p2_answer"], cur["p1_answer"], p2r, p1r, p2s, p1s)

        upd(m["id"], {"p1_answer": None, "p2_answer": None, "round": nri})

        if nri >= len(questions):
            if   p1s > p2s: f1, f2 = f"🏆 You win! {p1s}–{p2s}", f"😅 Stranger wins! {p2s}–{p1s}"
            elif p2s > p1s: f1, f2 = f"😅 Stranger wins! {p1s}–{p2s}", f"🏆 You win! {p2s}–{p1s}"
            else:            f1 = f2 = "🤝 It's a tie! Both brilliant."
            send(phone,   r1 + "\n\n" + f1 + end_options())
            send(partner, r2 + "\n\n" + f2 + end_options())
            close(m["id"])
        else:
            nq = f"\nQ{nri + 1}: *{questions[nri]['q']}*"
            send(phone,   r1 + nq)
            send(partner, r2 + nq)
    else:
        send(phone, "⏳ Locked! Waiting for your stranger's answer…")


# ── Connect mechanic ───────────────────────────────────────────────────────
def handle_connect(m: dict, phone: str):
    p1      = is_p1(m, phone)
    my_f    = "p1_connect" if p1 else "p2_connect"
    their_f = "p2_connect" if p1 else "p1_connect"
    partner = partner_of(m, phone)

    upd(m["id"], {my_f: True})
    cur = refresh(m["id"])

    if cur[their_f]:
        # Mutual — share first names
        my_name = name_of(phone)
        pa_name = name_of(partner)
        close(m["id"])
        upsert_user(phone,   my_name, {"status": "idle"})
        upsert_user(partner, pa_name, {"status": "idle"})
        send(phone,
             f"✨ *Mutual connection!*\n\n"
             f"Your stranger's name is *{pa_name}*.\n"
             f"They now have your number. The rest is up to you. 🌍\n\n"
             "Type *new* to meet another stranger.")
        send(partner,
             f"✨ *Mutual connection!*\n\n"
             f"Your stranger's name is *{my_name}*.\n"
             f"They now have your number. The rest is up to you. 🌍\n\n"
             "Type *new* to meet another stranger.")
    else:
        send(phone,
             "💌 Signal sent!\n\n"
             "If they feel it too, I'll let you know instantly.\n"
             "They won't see this unless they connect too.")

# ══════════════════════════════════════════════════════════════════════════
#  MAIN WEBHOOK
# ══════════════════════════════════════════════════════════════════════════
@app.post("/webhook")
async def webhook(
    From:        str = Form(...),
    Body:        str = Form(...),
    ProfileName: str = Form(default="Friend"),
):
    phone = From
    msg   = Body.strip()
    name  = ProfileName
    low   = msg.lower().strip()

    if not msg:
        return PlainTextResponse("ok")

    # ── First-time user ────────────────────────────────────────────────────
    user = get_user(phone)
    if not user:
        upsert_user(phone, name, {
            "status":      "idle",
            "vibe":        None,
            "paused":      False,
            "daily_limit": 999,    # unlimited during trial
        })
        send(phone, WELCOME)
        return PlainTextResponse("ok")

    # ── Help ───────────────────────────────────────────────────────────────
    if low == "help":
        send(phone, HELP_MSG)
        return PlainTextResponse("ok")

    # ── Settings (work anywhere, even mid-game) ────────────────────────────
    if handle_settings(phone, name, low):
        return PlainTextResponse("ok")

    # ── Active match ───────────────────────────────────────────────────────
    match = get_active_match(phone)

    if match:
        game_key = match["game"]
        partner  = partner_of(match, phone)

        # Leave
        if low in ("leave", "quit", "stop", "exit", "bye"):
            close(match["id"])
            upsert_user(phone,   name,             {"status": "idle"})
            upsert_user(partner, name_of(partner), {"status": "idle"})
            send(phone,   "👋 Bridge closed. Type *new* to meet another stranger.")
            send(partner, "👋 Your stranger left the bridge.\nType *new* to meet someone else.")
            return PlainTextResponse("ok")

        # Connect
        if low == "connect":
            handle_connect(match, phone)
            return PlainTextResponse("ok")

        # Play again — same stranger, new game
        if low in ("again", "rematch", "new game"):
            new_game     = pick_game(match.get("game", "4")[0] if False else "4")
            games_played = match.get("games_played", 0) + 1
            upd(match["id"], {"games_played": games_played})
            launch(match["player1"], match["player2"], new_game, match["id"])
            return PlainTextResponse("ok")

        # New stranger
        if low == "new":
            close(match["id"])
            upsert_user(phone, name, {"status": "idle"})
            send(partner, "👋 Your stranger left to meet someone new.\nType *new* to do the same.")
            send(phone, WELCOME)
            return PlainTextResponse("ok")

        # Route to game handler (always refresh for latest state)
        cur = refresh(match["id"])

        if game_key == "20q":
            if cur["whose_turn"] != phone:
                send(phone, "⏳ It's your stranger's turn to ask. Wait!")
                return PlainTextResponse("ok")
            play_20q(cur, phone, msg)

        elif game_key == "story":
            if cur["whose_turn"] != phone:
                send(phone, "⏳ It's your stranger's turn to add a sentence!")
                return PlainTextResponse("ok")
            play_story(cur, phone, msg)

        elif game_key in ("hottake", "confess"):
            play_simultaneous(cur, phone, msg, game_key)

        elif game_key == "trivia":
            play_trivia(cur, phone, msg)

        return PlainTextResponse("ok")

    # ── Idle — no active match ─────────────────────────────────────────────

    if low in ("new", "hi", "hello", "setu", "start", "play", "menu"):
        upsert_user(phone, name, {"status": "idle", "vibe": None})
        send(phone, WELCOME)
        return PlainTextResponse("ok")

    # Vibe selection 1–4
    if low in ("1", "2", "3", "4"):
        ok, reason = can_match(user)
        if not ok:
            send(phone, reason)
            return PlainTextResponse("ok")

        vibe     = low
        game_key = pick_game(vibe)
        waiting  = get_waiting(vibe, phone)

        if waiting:
            pa    = waiting["phone"]
            pa_nm = waiting["name"]
            upsert_user(phone, name,  {"status": "matched", "vibe": vibe})
            upsert_user(pa,    pa_nm, {"status": "matched"})
            p1, p2 = (phone, pa) if random.random() > 0.5 else (pa, phone)
            launch(p1, p2, game_key)
        else:
            upsert_user(phone, name, {"status": "waiting", "vibe": vibe})
            gname = GAMES[game_key]["name"]
            send(phone,
                 f"🔍 Searching for your stranger…\n\n"
                 f"Game queued: *{gname}*\n\n"
                 f"Matching you with someone from anywhere in the world.\n"
                 f"I'll notify you the moment they appear! 🌍")
        return PlainTextResponse("ok")

    # Catch-all
    send(phone,
         "Type *new* to meet a stranger 🌉\n"
         "Or *help* to see all commands.")
    return PlainTextResponse("ok")


# ── Utility ────────────────────────────────────────────────────────────────
def send(to: str, body: str):
    twilio.messages.create(from_=SANDBOX, to=to, body=body)

@app.get("/")
def root():
    return {
        "app":     "Setu",
        "version": "trial",
        "tagline": "A bridge to a stranger somewhere in the world 🌉",
        "status":  "live",
    }

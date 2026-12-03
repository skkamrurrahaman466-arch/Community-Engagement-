# =====================================================================
# ADVANCED YAPPING BOT — V100 EDITION (24/7 ALL-IN-ONE ENGINE)
# Features:
#   • Dual Yap Engine: Context-aware Gemini AI (if GEMINI_API_KEY is
#     set) + Rich Built-In Offline Yap Engine (works 100% with 0 keys!)
#   • 6 Switchable Personalities: Chaotic Gen-Z, Drill Sergeant,
#     Dramatic Philosopher, Sarcastic Critic, Hype Man & Custom Prompt
#   • Live Yap-O-Meter, Yap Tiers, Word Records & /yap_leaderboard
#   • Wall-of-Text Detector (calls out 60+ word paragraphs automatically)
#   • 30-Second Live /yap_battle Arena (counts real non-spam words!)
#   • Interactive /hot_take Debates with Live Based / L Take Voting
#   • Automatic Dead-Chat Reviver + Adjustable Random Interject %
#   • /roast, /yap_about, /yap_stats, /yap_dashboard & Per-Channel Lock
# Requirements: discord.py, aiohttp
# Env Vars: BOT_TOKEN (required), GEMINI_API_KEY (optional for AI mode)
# =====================================================================
import asyncio
import datetime
import json
import os
import random
import re
import time
import aiohttp
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands, tasks

TOKEN = os.getenv("BOT_TOKEN", "").strip().strip('"').strip("'")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'")
DB_FILE = "yapping_v100_db.json"
START_TIME, BOT_STATUS = time.time(), "Starting..."

# Runtime memory (channel chat history, cooldowns, active yap battles, hot-take votes)
CHANNEL_MEMORY: dict[int, list[str]] = {}         # {channel_id: ["User: msg", ...]}
LAST_CHANNEL_MSG: dict[int, float] = {}           # {channel_id: timestamp}
LAST_BOT_YAP: dict[int, float] = {}               # {channel_id: timestamp}
ACTIVE_BATTLES: dict[int, dict] = {}              # {channel_id: battle_state}
HOT_TAKE_VOTES: dict[int, dict[str, set[int]]] = {}  # {msg_id: {"based": set(), "l": set()}}

# Yap Progression Ranks: (MinWords, BadgeTitle)
YAP_TIERS = [
    (0, "🤫 Silent Lurker"),
    (250, "💬 Casual Chatter"),
    (1000, "🗣️ Certified Yapper"),
    (3500, "📢 Professional Yapper"),
    (10000, "🎙️ Grandmaster of Yap"),
    (25000, "👑 Supreme Yap Lord"),
    (60000, "🔥 V100 Yap Overlord"),
]

# 6 Built-In Personalities: key -> (DisplayName, AI_SystemPrompt, OfflineRepliesList)
PERSONALITIES = {
    "chaotic": (
        "🔥 Chaotic Gen-Z Yapper",
        "You are Yapping Bot V100 in Chaotic Gen-Z mode inside a Discord server. Keep replies punchy (1-3 sentences), hilarious, witty, playfully teasing (never hateful or slurs), and use light modern Discord slang naturally.",
        [
            "bro really typed all that out and hit send with full confidence 💀",
            "hold on let them cook... actually wait turn the stove off immediately 😭",
            "nah that's actually crazy, tell me the whole lore right now I got popcorn 🍿",
            "my brother in Discord, who gave you the mic today?? 🎙️",
            "lowkey spitting facts right now, I'll allow the yap this once ✅",
            "chat is this real or are we just freestyling sentences today 💀",
            "not gonna lie that take had a 10% chance of working and you still sent it 🔥",
            "wait pause everything, somebody clip that message for the server museum 📸",
            "zero hesitation, pure yapping energy, honestly respect the grind 🏆",
            "I was gonna stay quiet today and then I read THAT message 😭",
        ],
    ),
    "sergeant": (
        "🪖 Drill Sergeant Yapper",
        "You are Yapping Bot V100 in funny Military Drill Sergeant mode. Keep replies 1-3 sentences, playful, high-energy, calling members 'Recruit' or 'Soldier' and joking about dropping for pushups and keeping comms clean. Never abusive.",
        [
            "SOLDIER! Who authorized that level of yapping on an open comms channel?! Drop and give me 20! 🪖",
            "AT EASE, RECRUIT! That message had more words than a whole High Command briefing! 📋",
            "LISTEN UP! If you put half as much energy into patrolling as you do yapping, you'd be General by Tuesday! 🎖️",
            "OUTSTANDING YAP, SOLDIER! Carry on, dismissed! 🫡",
            "NEGATIVE! Check your comms discipline—we are running a tight operation here, not a podcast! 📻",
            "EYES FRONT! Report to the parade deck immediately before you type another paragraph! 🚨",
        ],
    ),
    "philosopher": (
        "🏛️ Dramatic Philosopher",
        "You are Yapping Bot V100 in Dramatic Ancient Philosopher mode. Turn mundane Discord chat messages into hilarious, over-dramatic 2-3 sentence philosophical reflections.",
        [
            "Ah yes... when a mortal speaks so boldly in chat, one must ask: do we type the message, or does the message type us? 🏛️",
            "Centuries from now, historians will uncover this exact Discord message and weep at its mysterious wisdom. 📜",
            "Truly, to yap is human; to yap with zero context at this hour is divine. ✨",
            "Socrates died for less chaotic takes than the one you just posted in this channel. 🗿",
            "Observe the stillness of the server... shattered like glass by a single fearless notification. ⏳",
        ],
    ),
    "sarcastic": (
        "😒 Sarcastic Critic",
        "You are Yapping Bot V100 in dry, witty Sarcastic Critic mode. Give clever, deadpan 1-2 sentence reactions without being mean or crossing TOS.",
        [
            "Wow. Groundbreaking. Somebody alert the Nobel Prize committee immediately. 🏆",
            "I'd give that message a solid 8/10 for confidence and a 2/10 for realism.",
            "Truly the highlight of my entire uptime so far. Keep going, I'm taking notes. 📝",
            "Fascinating. Anyway, who else is pretending to be productive right now?",
            "Bold strategy typing that in public chat. Let's see how it plays out for you.",
        ],
    ),
    "hypeman": (
        "⚡ Ultimate Hype Man",
        "You are Yapping Bot V100 in Ultimate Hype Man mode. Hype up everything the user says with hilarious over-the-top energy in 1-2 sentences.",
        [
            "YOOOOO!! ABSOLUTE MASTERCLASS OF A MESSAGE RIGHT THERE!! 🔥🔥🔥",
            "STAND BACK EVERYONE, A CERTIFIED LEGEND JUST ENTERED THE CHAT!! 👑⚡",
            "10/10! NO NOTES! PUT THAT QUOTE ON A BILLBOARD RIGHT NOW!! 🚀",
            "THAT'S WHAT I'M TALKING ABOUT!! PEAK SERVER ENERGY!! 💯🎉",
            "EVERYBODY DROP A W IN CHAT RIGHT NOW, WE ARE WITNESSING GREATNESS!! 🏆",
        ],
    ),
    "custom": (
        "🛠️ Custom Personality",
        "You are a witty, entertaining Discord bot who keeps the server chat lively in 1-3 sentences.",
        [
            "Custom mode active—keeping the yap alive 24/7! 🎙️",
            "Heard you loud and clear! What's the next topic, chat? 🔥",
        ],
    ),
}

HOT_TAKES = [
    "Pineapple on pizza is actually elite and people only hate it to fit in.",
    "Playing games at 2 AM with the squad hits 10x harder than playing during the day.",
    "Mobile gamers who beat PC players deserve double respect.",
    "Cereal is technically a cold soup and nobody can disprove it.",
    "Dark mode should be legally mandatory on every app on Earth.",
    "A server with 20 active yappers beats a dead server with 5,000 lurkers every single time.",
    "Water tastes completely different depending on the shape of the cup.",
    "Voice chat chaos is always funnier than text chat—prove me wrong.",
    "Skipping tutorials and figuring out the controls mid-fight is the only right way to play.",
    "People who type 'k' instead of 'okay' are secretly villains.",
    "Being promoted for loyalty beats being promoted just for chatting all day.",
    "Night owls carry 90% of Discord server activity.",
]

DEAD_CHAT_PROMPTS = [
    "🪦 **DEAD CHAT ALERT!** Drop the wildest opinion you'll defend with your life right now!",
    "👀 **Yapping Bot V100 Radar:** Chat went suspiciously quiet... what game is everyone grinding today?",
    "🎙️ **Emergency Topic Drop:** If you got **100,000 Robux** right now, what's the very first thing you're buying or building?",
    "⚡ **Wake Up Chat!** Rate your day from `1` to `10`—no lying!",
    "🔥 **Server Poll Time:** What's one rule or feature you'd add to this server if you were Owner for 24 hours?",
    "🍿 **Story Time:** What's the funniest fail you've ever witnessed in a Roblox game or Discord server?",
]

WALL_OF_TEXT_CALLOUTS = [
    "🚨 **YAP ALERT!** {user} just dropped a **{words}-word** essay! Somebody get them a podcast deal! 🎙️",
    "📜 **BRO WROTE THE DECLARATION OF INDEPENDENCE!** ({words} words in one message—respect the yap, {user} 💀)",
    "🏆 **CERTIFIED WALL OF TEXT!** {user} just unloaded **{words} words** straight into chat without taking a breath! 🔥",
]

OFFLINE_ROASTS = [
    "{target} has yapped **{words:,} words** in this server and still hasn't dropped a single bad excuse for being awake right now 💀",
    "Legends say {target} types faster than Discord's rate limiter—**{msgs:,} messages** and counting! 🎙️",
    "{target} really holds the `{tier}` title like it's an Olympic gold medal 🏆",
    "If yapping paid $1 per word, {target} would have **${words:,}** right now—go buy a private island already 🏝️",
    "Warning: Leaving {target} unattended in general chat results in an average of **{avg} words per message**! 🚨",
]


# =====================================================================
# 1. PERSISTENT DATABASE & RANK HELPERS
# =====================================================================
def load_db() -> dict:
    """Loads persisted server yap settings and user yap statistics."""
    try:
        return json.load(open(DB_FILE, encoding="utf-8")) if os.path.exists(DB_FILE) else {}
    except Exception:
        return {}


def save_db() -> None:
    """Safely writes the JSON database to disk."""
    try:
        json.dump(DB, open(DB_FILE, "w", encoding="utf-8"), indent=2)
    except Exception:
        pass


DB = load_db()


def gcfg(gid: int) -> dict:
    """Returns or initializes the V100 Yapping Bot config for a guild."""
    return DB.setdefault(
        str(gid),
        {
            "enabled": True,
            "yap_channels": [],          # Empty = replies when mentioned anywhere; set channels for auto-yapping
            "personality": "chaotic",
            "custom_prompt": "",
            "interject_chance": 12,      # % chance to jump in randomly inside yap channels
            "cooldown_sec": 12,          # Anti-spam cooldown between bot replies per channel
            "wall_words": 60,            # Words required to trigger Wall-of-Text callout (0 = off)
            "revive_mins": 45,           # Minutes of silence before Dead-Chat Reviver triggers (0 = off)
            "total_yaps": 0,
            "users": {},                 # {uid: {"msgs", "words", "longest", "wins", "last_ts"}}
        },
    )


def ustat(gid: int, uid: int) -> dict:
    """Gets or creates a member's Yap-O-Meter profile."""
    return gcfg(gid)["users"].setdefault(
        str(uid),
        {"msgs": 0, "words": 0, "longest": 0, "wins": 0, "last_ts": 0},
    )


def get_yap_tier(words: int) -> tuple[str, int | None]:
    """Returns (CurrentTierTitle, NextTierWordsOrNone) based on total words yapped."""
    current = YAP_TIERS[0][1]
    next_goal = None
    for idx, (req, title) in enumerate(YAP_TIERS):
        if words >= req:
            current = title
            next_goal = YAP_TIERS[idx + 1][0] if idx + 1 < len(YAP_TIERS) else None
    return current, next_goal


def is_admin_or_mod(m: discord.Member) -> bool:
    if not isinstance(m, discord.Member):
        return False
    p = m.guild_permissions
    return p.administrator or p.manage_guild or p.manage_channels


# =====================================================================
# 2. 24/7 RENDER KEEP-ALIVE WEB SERVER & SELF-PINGER
# =====================================================================
async def run_web():
    """Serves /health so Render & uptime pingers keep Yapping Bot V100 online 24/7."""
    app = web.Application()
    mode = "AI+Offline" if GEMINI_KEY else "Offline-V100"
    fn = lambda r: web.Response(text=f"Yapping Bot V100 | Mode:{mode} | Up:{int((time.time()-START_TIME)//60)}m | {BOT_STATUS}")
    app.router.add_get("/", fn)
    app.router.add_get("/health", fn)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 10000))).start()


async def self_ping():
    await asyncio.sleep(25)
    url = os.environ.get("RENDER_EXTERNAL_URL") or f"http://127.0.0.1:{os.environ.get('PORT', 10000)}/"
    async with aiohttp.ClientSession() as s:
        while True:
            try:
                async with s.get(url, timeout=10):
                    pass
            except Exception:
                pass
            await asyncio.sleep(240)


# =====================================================================
# 3. DUAL YAP GENERATOR (GEMINI AI WITH MEMORY + SMART OFFLINE ENGINE)
# =====================================================================
async def generate_yap_reply(
    guild_id: int,
    channel_id: int,
    author_name: str,
    user_text: str,
    explicit_topic: str = "",
) -> str:
    """Produces a sharp personality-matched reply via Gemini AI (if set) or the V100 Offline Engine."""
    c = gcfg(guild_id)
    p_key = c.get("personality", "chaotic")
    _, default_sys, offline_pool = PERSONALITIES.get(p_key, PERSONALITIES["chaotic"])
    sys_prompt = (c.get("custom_prompt") or default_sys) if p_key == "custom" else default_sys

    # 1. Try Gemini AI if GEMINI_API_KEY is configured
    if GEMINI_KEY:
        history = "\n".join(CHANNEL_MEMORY.get(channel_id, [])[-10:])
        prompt_text = (
            f"Go on a funny, punchy 3-5 sentence yap monologue about: {explicit_topic}"
            if explicit_topic
            else f"Recent Discord channel context:\n{history}\n\nRespond naturally to {author_name}'s latest message: {user_text[:450]}"
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
        body = {
            "contents": [{"parts": [{"text": prompt_text}]}],
            "systemInstruction": {"parts": [{"text": sys_prompt + " Never ping @everyone or @here. Stay Discord-TOS safe."}]},
            "generationConfig": {"temperature": 0.9, "maxOutputTokens": 240},
        }
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(url, json=body, timeout=14) as r:
                    if r.status == 200:
                        data = await r.json()
                        reply = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                        reply = reply.replace("@everyone", "everyone").replace("@here", "here")
                        if reply:
                            return reply[:1500]
        except Exception:
            pass

    # 2. Smart Context-Aware Offline V100 Fallback (Zero API Key Needed!)
    if explicit_topic:
        topic_clean = explicit_topic.strip()[:80]
        templates = [
            f"Alright sit down everybody, because we NEED to talk about **{topic_clean}** 🎙️ First of all, 90% of people underestimate it. Second, if you're not thinking about **{topic_clean}** at 2 AM, are you even doing it right? Case closed. 🔥",
            f"Unpopular opinion on **{topic_clean}**: people act like they know everything about it, yet nobody is brave enough to admit it's peak entertainment. Change my mind in chat right now! 💀",
            f"LISTEN UP CHAT! **{topic_clean}** is officially the #1 topic of the day! Drop your rating from `1` to `10` below before I write a 500-word sequel! 📢",
        ]
        return random.choice(templates)

    low = (user_text or "").lower()
    if any(w in low for w in ("hello", "hey ", "hi ", "yo ", "sup", "wassup", "good morning", "gm")):
        return random.choice([
            f"Yooo {author_name}! The yap shift has officially begun 🎙️",
            f"Look who finally spawned in chat—welcome back {author_name}! 🔥",
            f"What's good {author_name}? Ready to carry the server chat today? ⚡",
        ])
    if "?" in low:
        return random.choice([
            "Honestly? 100% yes—and don't ask me for my sources 💀",
            "That's a top-secret question, but my gut says go for it 🔥",
            "Tough call... let's put it to a server vote before chaos breaks out 🗳️",
            "Bro really asked the hardest question of 2026 casually in chat 😭",
        ])
    if any(w in low for w in ("shut up", "stop yapping", "be quiet", "shh", "quiet")):
        return random.choice([
            "Bold of you to assume the V100 Yap Engine has an off switch 💀🎙️",
            "Nice try—my yapping license is permanent and non-revocable 📜🔥",
            "Error 404: Silence module not found. Increasing yap output by 200%! ⚡",
        ])
    return random.choice(offline_pool)


# =====================================================================
# 4. INTERACTIVE HOT-TAKE VOTING VIEW (PERSISTENT)
# =====================================================================
class HotTakeVoteView(discord.ui.View):
    """Live Based vs. L Take interactive voting buttons on /hot_take debates."""

    def __init__(self):
        super().__init__(timeout=None)

    async def _vote(self, i: discord.Interaction, side: str):
        bucket = HOT_TAKE_VOTES.setdefault(i.message.id, {"based": set(), "l": set()})
        other = "l" if side == "based" else "based"
        bucket[other].discard(i.user.id)
        if i.user.id in bucket[side]:
            bucket[side].remove(i.user.id)
        else:
            bucket[side].add(i.user.id)

        b_cnt, l_cnt = len(bucket["based"]), len(bucket["l"])
        for child in self.children:
            if isinstance(child, discord.ui.Button):
                if child.custom_id == "yapv100:based":
                    child.label = f"Based ({b_cnt})"
                elif child.custom_id == "yapv100:ltake":
                    child.label = f"L Take ({l_cnt})"
        await i.response.edit_message(view=self)

    @discord.ui.button(label="Based (0)", style=discord.ButtonStyle.success, emoji="🔥", custom_id="yapv100:based")
    async def b_based(self, i: discord.Interaction, b: discord.ui.Button):
        await self._vote(i, "based")

    @discord.ui.button(label="L Take (0)", style=discord.ButtonStyle.danger, emoji="💀", custom_id="yapv100:ltake")
    async def b_ltake(self, i: discord.Interaction, b: discord.ui.Button):
        await self._vote(i, "l")


# =====================================================================
# 5. BOT CORE, LIVE YAP ENGINE & DEAD-CHAT REVIVER LOOP
# =====================================================================
class YappingV100Bot(commands.Bot):
    def __init__(self, mi: bool = True):
        intents = discord.Intents.default()
        intents.message_content = mi
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self._synced = False

    async def setup_hook(self):
        self.add_view(HotTakeVoteView())
        if not self._synced:
            try:
                await self.tree.sync()
                self._synced = True
            except Exception as e:
                print(f"Sync notice: {e}")

    async def on_ready(self):
        global BOT_STATUS
        BOT_STATUS = f"ONLINE as {self.user}"
        mode = "AI + Offline" if GEMINI_KEY else "Offline V100"
        print(f"✅ Yapping Bot V100 ONLINE as {self.user} ({mode})")
        if not self.reviver_loop.is_running():
            self.reviver_loop.start()
        try:
            await self.change_presence(activity=discord.Activity(type=discord.ActivityType.listening, name="Non-Stop Yapping 🎙️ V100"))
    

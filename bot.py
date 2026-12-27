import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"BotGo is alive!")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

def run_keep_alive():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), KeepAliveHandler).serve_forever()

threading.Thread(target=run_keep_alive, daemon=True).start()
import discord
from discord import app_commands
from discord.ext import commands
from google import genai

DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

ai_client = genai.Client(api_key=GEMINI_API_KEY)

PLAYBOOK = """
You are BotGo, a competitive, witty Monopoly GO! strategist for our team.
You know our scouting rules:
- Check opponent net worth, landmark/shield activity, and whether they equip brand-new event tokens (a sign they are actively grinding and holding dice).
- In Tycoon Racers, analyze if rivals burn flags off the gate (often running out of steam) vs. sandbagging for the final 10 minutes.
- Keep responses sharp, fun, and tailored for our team chat.
"""

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)


class EditMemeModal(discord.ui.Modal, title="Edit Meme Caption"):
    top_text = discord.ui.TextInput(label="Top Caption", style=discord.TextStyle.short, required=False)
    bottom_text = discord.ui.TextInput(label="Bottom Caption", style=discord.TextStyle.short, required=True)

    def __init__(self, meme_view):
        super().__init__()
        self.meme_view = meme_view

    async def on_submit(self, interaction: discord.Interaction):
        new_caption = f"**{self.top_text.value.upper()}**\n{self.bottom_text.value.upper()}" if self.top_text.value else f"**{self.bottom_text.value.upper()}**"
        self.meme_view.current_caption = new_caption
        await interaction.response.edit_message(content=f"🎭 **Meme Updated!**\n{new_caption}", view=self.meme_view)


class MemeView(discord.ui.View):
    def __init__(self, context_text: str, current_caption: str):
        super().__init__(timeout=None)
        self.context_text = context_text
        self.current_caption = current_caption

    @discord.ui.button(label="Edit Caption", style=discord.ButtonStyle.secondary, emoji="✏️")
    async def edit_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(EditMemeModal(self))

    @discord.ui.button(label="Reroll", style=discord.ButtonStyle.primary, emoji="🔄")
    async def reroll_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        prompt = f"Write a completely different, hilarious Monopoly GO! meme caption (TOP / BOTTOM format) based on this chat moment: {self.context_text}"
        resp = ai_client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        self.current_caption = resp.text.strip()
        await interaction.edit_original_response(content=f"🎲 **Rerolled Meme:**\n{self.current_caption}", view=self)

    @discord.ui.button(label="Save to Favs", style=discord.ButtonStyle.success, emoji="⭐")
    async def save_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        fav_channel = discord.utils.get(interaction.guild.text_channels, name="meme-hall-of-fame")
        if fav_channel:
            await fav_channel.send(f"⭐ **Saved by {interaction.user.display_name}:**\n{self.current_caption}")
            await interaction.response.send_message("Saved to **#meme-hall-of-fame**!", ephemeral=True)
        else:
            await interaction.response.send_message("Create a `#meme-hall-of-fame` channel so I know where to save favorites!", ephemeral=True)


@bot.tree.command(name="fknmemeit", description="Turn the latest chat joke or race rage into a meme")
@app_commands.describe(prompt="Optional: describe what to meme (leave blank to read the last few messages)")
async def fknmemeit(interaction: discord.Interaction, prompt: str = None):
    await interaction.response.defer()
    if prompt:
        context_text = prompt
    else:
        messages = [f"{m.author.display_name}: {m.content}" async for m in interaction.channel.history(limit=8) if m.content]
        context_text = "\n".join(reversed(messages))

    ai_prompt = f"{PLAYBOOK}\nTurn this Monopoly GO! moment into a punchy, hilarious TOP / BOTTOM meme caption:\n{context_text}"
    resp = ai_client.models.generate_content(model="gemini-2.5-flash", contents=ai_prompt)
    caption = resp.text.strip()

    view = MemeView(context_text=context_text, current_caption=caption)
    await interaction.followup.send(content=f"🎭 **/fknmemeit**\n{caption}", view=view)


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    if bot.user.mentioned_in(message):
        clean_msg = message.content.replace(f"<@{bot.user.id}>", "").strip()
        async with message.channel.typing():
            resp = ai_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"{PLAYBOOK}\nPlayer {message.author.display_name} says: {clean_msg}"
            )
            await message.reply(resp.text[:1900])
    await bot.process_commands(message)

import random
import discord
from discord import app_commands
from renderer import THEMES_DATA, render_trade_card

class TradeThemeView(discord.ui.View):
    def __init__(self, player_name: str, sends_used: int, offering: list[str], seeking: list[str]):
        super().__init__(timeout=180)
        self.player_name = player_name
        self.sends_used = sends_used
        self.offering = offering
        self.seeking = seeking
        self.palette_id = "palette_07"
        self.font_id = "bold_impact"

        options = [
            discord.SelectOption(label=p["label"], value=p["id"], description=p["vibe"][:90])
            for p in THEMES_DATA["color_palettes"]
        ]
        select = discord.ui.Select(placeholder="Pick a Comic Theme...", options=options)
        select.callback = self.on_palette_select
        self.add_item(select)

    async def refresh_card(self, interaction: discord.Interaction):
        buf = render_trade_card(
            self.player_name, self.sends_used, self.offering, self.seeking,
            palette_id=self.palette_id, font_id=self.font_id
        )
        file = discord.File(buf, filename="trade_card.png")
        await interaction.response.edit_message(attachments=[file], view=self)

    async def on_palette_select(self, interaction: discord.Interaction):
        self.palette_id = interaction.data["values"][0]
        await self.refresh_card(interaction)

    @discord.ui.button(label="Hero Me", style=discord.ButtonStyle.success, emoji="🦸")
    async def hero_me(self, interaction: discord.Interaction, button: discord.ui.Button):
        hero_palettes = [p["id"] for p in THEMES_DATA["color_palettes"] if p["alignment"] in ("hero", "both")]
        self.palette_id = random.choice(hero_palettes)
        await self.refresh_card(interaction)

    @discord.ui.button(label="Villain Me", style=discord.ButtonStyle.danger, emoji="🦹")
    async def villain_me(self, interaction: discord.Interaction, button: discord.ui.Button):
        villain_palettes = [p["id"] for p in THEMES_DATA["color_palettes"] if p["alignment"] in ("villain", "both")]
        self.palette_id = random.choice(villain_palettes)
        await self.refresh_card(interaction)

@bot.tree.command(name="trade_card", description="Generate a live 1:1 trade card with custom comic themes")
@app_commands.describe(
    offering="Comma-separated dupes you can send (e.g. Red Skull 4★, Iceman 4★)",
    seeking="Comma-separated stickers you need",
    sends_used="How many of your 5 daily sends you already used (0-5)"
)
async def trade_card(
    interaction: discord.Interaction,
    offering: str,
    seeking: str,
    sends_used: int = 0
):
    offer_list = [x.strip() for x in offering.split(",") if x.strip()]
    seek_list = [x.strip() for x in seeking.split(",") if x.strip()]
    view = TradeThemeView(interaction.user.display_name, sends_used, offer_list, seek_list)
    buf = render_trade_card(interaction.user.display_name, sends_used, offer_list, seek_list)
    file = discord.File(buf, filename="trade_card.png")
    await interaction.response.send_message(file=file, view=view)
import json
from google.genai import types
from albums import update_from_scan, log_trade, get_account_summary, find_dupes, combine_accounts, toggle_preferred
from card_generator import load_themes, render_have_need_card

@bot.tree.command(name="import_album", description="Import an album from a .json file (full sets or dupes/missing).")
@app_commands.describe(account="Account name (e.g., dyingxstar)", file="Upload your album .json file")
async def import_album(interaction: discord.Interaction, account: str, file: discord.Attachment):
    await interaction.response.defer(ephemeral=True)
    raw = await file.read()
    text = raw.decode("utf-8").strip()
    dupes = {}
    missing = []

    try:
        parsed = json.loads(text)
        if "sets" in parsed:
            for set_data in parsed["sets"].values():
                for sticker, count in set_data.get("stickers", {}).items():
                    c = int(count)
                    if c == 0:
                        missing.append(sticker)
                    elif c > 1:
                        dupes[sticker] = c - 1
        else:
            dupes = parsed.get("dupes", {})
            missing = parsed.get("missing", [])
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError) as e:
        await interaction.followup.send(f"That JSON file had a tiny typo (`{e}`). Double-check it and try again!")
        return

    acct_name = account.strip() or "Main"
    acct_data = update_from_scan(
        interaction.user.id,
        acct_name,
        dupes,
        missing
    )

    dupe_count = sum(acct_data["dupes"].values())
    miss_count = len(acct_data["missing"])
    sends_left = 5 - acct_data["sends_used"]
    await interaction.followup.send(
        f"✅ Imported **{acct_name}**! Saved **{dupe_count}** dupe stickers and **{miss_count}** missing stickers. Sends left today: **{sends_left}/5**."
    )

    acct_name = account.strip() or "Main"
    acct_data = update_from_scan(
        interaction.user.id,
        acct_name,
        dupes,
        missing,
        sets=parsed.get("sets")
    )

    dupe_count = sum(acct_data["dupes"].values())
    miss_count = len(acct_data["missing"])
    sends_left = 5 - acct_data["sends_used"]
    await interaction.followup.send(
        f"✅ Imported **{acct_name}**! Saved **{dupe_count}** dupe stickers and **{miss_count}** missing stickers. Sends left today: **{sends_left}/5**."
    )

@bot.tree.command(name="scan_album", description="Upload an album screenshot or short video to update your dupes/needs")
@app_commands.describe(
    media="Screenshot or short screen recording (.mp4/.mov/.png/.jpg)",
    account="Name your account (e.g. Main, Alt 1, Baby, iPad)"
)
async def scan_album(
    interaction: discord.Interaction,
    media: discord.Attachment,
    account: str = "Main"
):
    await interaction.response.defer(thinking=True)

    if media.size > 20 * 1024 * 1024:
        await interaction.followup.send("That clip is a little big (over 20 MB). Try trimming it shorter or uploading screenshots!")
        return

    raw_bytes = await media.read()
    mime_type = media.content_type or "application/octet-stream"

    prompt = (
        "Analyze this Monopoly GO! album screenshot or video. "
        "Extract ONLY duplicate stickers (stickers showing +1, +2, +3, etc.) and missing stickers (grayed out / 0 count). "
        "Return STRICT JSON with this exact format and no extra commentary:\n"
        '{"dupes": {"Sticker Name 4★": 2}, "missing": ["Other Sticker 4★"]}'
    )

    try:
        resp = ai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=raw_bytes, mime_type=mime_type),
                prompt
            ]
        )
        text = resp.text.strip()
        dupes = {}
        missing = []
    
        if text.startswith("{"):
                try:
                    parsed = json.loads(text)
                    if "sets" in parsed:
                        # Full album JSON format (total counts per sticker)
                        for set_data in parsed["sets"].values():
                            for sticker, count in set_data.get("stickers", {}).items():
                                c = int(count)
                                if c == 0:
                                    missing.append(sticker)
                                elif c > 1:
                                    dupes[sticker] = c - 1
                    else:
                        # Simple dupes/missing JSON format
                        dupes = parsed.get("dupes", {})
                        missing = parsed.get("missing", [])
                except (json.JSONDecodeError, ValueError) as e:
                    await interaction.followup.send(f"That JSON had a tiny typo (`{e}`). Double-check that it wasn't cut off and try again!")
                    return
    
        acct_name = account.strip() or "Main"
        acct_data = update_from_scan(
            interaction.user.id,
            acct_name,
            dupes,
            missing
        )

    except Exception as e:
            await interaction.followup.send(f"Couldn't parse that album clip cleanly yet (`{e}`). Try a clearer screenshot or shorter clip!")
            return
    
    dupe_count = sum(acct_data["dupes"].values())
    miss_count = len(acct_data["missing"])
    sends_left = 5 - acct_data["sends_used"]

    await interaction.followup.send(
        f"**{acct_name} Album Updated!**\n"
        f"• Dupes tracked: **{dupe_count}** ({len(acct_data['dupes'])} unique)\n"
        f"• Missing tracked: **{miss_count}**\n"
        f"• Sends left today: **{sends_left}/5**\n"
        f"Log a trade anytime with `/traded` or search dupes with `/who_has`!"
    )

class AlbumFlipView(discord.ui.View):
    def __init__(self, acct_name: str, sets_dict: dict, start_index: int = 0):
        super().__init__(timeout=180)
        self.acct_name = acct_name
        # Sort numerically: "1", "2", ..., "22"
        self.set_keys = sorted(sets_dict.keys(), key=lambda k: int(k))
        self.sets_dict = sets_dict
        self.index = start_index

    def build_embed(self) -> discord.Embed:
        key = self.set_keys[self.index]
        set_data = self.sets_dict[key]
        set_name = set_data.get("name", f"Set {key}")
        stickers = set_data.get("stickers", {})

        lines = []
        for sticker, count in stickers.items():
            c = int(count)
            if c == 0:
                lines.append(f"❌ **{sticker}** — *Missing*")
            elif c == 1:
                lines.append(f"✅ {sticker} — `x1`")
            else:
                lines.append(f"✨ **{sticker}** — `+{c - 1} dupe` (total {c})")

        embed = discord.Embed(
            title=f"📖 {self.acct_name} • Set {key}: {set_name}",
            description="\n".join(lines) or "No stickers in this set.",
            color=0x9B59B6,
        )
        embed.set_footer(text=f"Page {self.index + 1} of {len(self.set_keys)}")
        return embed

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.index = (self.index - 1) % len(self.set_keys)
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.index = (self.index + 1) % len(self.set_keys)
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


@bot.tree.command(name="browse_album", description="Flip through your album set by set (Set 1–22).")
@app_commands.describe(account="Account name (e.g., dyingxstar)")
async def browse_album(interaction: discord.Interaction, account: str = "dyingxstar"):
    await interaction.response.defer(ephemeral=True)
    acct_name = account.strip() or "dyingxstar"
    acct = get_account_summary(interaction.user.id, acct_name)
    sets_dict = acct.get("sets", {})

    if not sets_dict:
        await interaction.followup.send(
            f"No set breakdown found for **{acct_name}** yet. Re-run `/import_album` with your `.json` file!"
        )
        return

    view = AlbumFlipView(acct_name, sets_dict)
    await interaction.followup.send(embed=view.build_embed(), view=view)

@bot.tree.command(
    name="export_card",
    description="Generate a downloadable HAVE/NEED PNG (combine multiple accounts safely).",
)
@app_commands.describe(
    accounts="Comma-separated account names to combine (e.g., dyingxstar, alt1)",
    theme="Pick your comic-book theme",
    include_final="Highlight the final missing sticker needed to complete a set?",
    public="Post publicly in the channel?",
)
@app_commands.choices(
    theme=[
        app_commands.Choice(name="01 • Cherry Blossom & Charcoal", value="palette_01"),
        app_commands.Choice(name="02 • Emerald, Forest & Royal Purple", value="palette_02"),
        app_commands.Choice(name="03 • Neon Spider & Pitch Black", value="palette_03"),
        app_commands.Choice(name="04 • Crimson & Chaos", value="palette_04"),
        app_commands.Choice(name="05 • Claw & Cobalt", value="palette_05"),
        app_commands.Choice(name="06 • Armor & Arc", value="palette_06"),
        app_commands.Choice(name="07 • Cosmic Sovereign", value="palette_07"),
        app_commands.Choice(name="08 • Toxic Alchemist", value="palette_08"),
        app_commands.Choice(name="09 • Glacial Monarch", value="palette_09"),
    ]
)
async def export_card(
    interaction: discord.Interaction,
    accounts: str = "dyingxstar",
    theme: app_commands.Choice[str] | None = None,
    include_final: bool = True,
    public: bool = False,
):
    await interaction.response.defer(ephemeral=not public)
    theme_id = theme.value if theme else "palette_01"
    acct_list = [a.strip() for a in accounts.split(",") if a.strip()]
    merged = combine_accounts(interaction.user.id, acct_list, need_mode="any")

    buf = render_have_need_card(
        merged=merged,
        theme_id=theme_id,
        show_final_badge=include_final,
    )
    file = discord.File(buf, filename="botgo_have_need.png")

    import os
    from albums import load_db
    db_keys = list(load_db().get(str(interaction.user.id), {}).keys())
    themes_found = [t.get("id") for t in load_themes()]
    debug = (
        f"Accounts found: `{db_keys}`\n"
        f"Themes loaded: `{themes_found}`\n"
        f"Files in cwd: `{os.listdir('.')}`"
    )
    await interaction.followup.send(
        content=f"Here's your **HAVE / NEED** card—right-click or save to share anywhere!\n{debug}",
        file=file,
    )

@bot.tree.command(name="my_album", description="View your saved dupes, missing stickers, and daily sends.")
@app_commands.describe(account="Account name (e.g., dyingxstar)")
async def my_album(interaction: discord.Interaction, account: str = "dyingxstar"):
    await interaction.response.defer(ephemeral=True)
    acct_name = account.strip() or "dyingxstar"
    acct = get_account_summary(interaction.user.id, acct_name)

    dupes = acct.get("dupes", {})
    missing = acct.get("missing", [])
    sends_used = acct.get("sends_used", 0)
    sends_left = max(0, 5 - sends_used)
    total_dupes = sum(dupes.values())

    embed = discord.Embed(
        title=f"🎴 {acct_name}'s Album",
        color=0x9B59B6,
    )
    embed.add_field(name="Dupes", value=f"**{total_dupes}** total ({len(dupes)} unique)", inline=True)
    embed.add_field(name="Missing", value=f"**{len(missing)}** stickers", inline=True)
    embed.add_field(name="Sends Left", value=f"**{sends_left}/5** today", inline=True)

    # Missing stickers list
    if missing:
        missing_text = "\n".join(f"• {s}" for s in missing)
        if len(missing_text) > 1000:
            missing_text = missing_text[:990] + "\n…"
    else:
        missing_text = "🎉 Album complete! No missing stickers."
    embed.add_field(name="❌ Missing Stickers", value=missing_text, inline=False)

    # Top dupes preview (sorted highest count first)
    if dupes:
        sorted_dupes = sorted(dupes.items(), key=lambda x: (-x[1], x[0]))
        dupes_lines = [f"• **{name}** ×{count}" for name, count in sorted_dupes]
        dupes_text = ""
        for line in dupes_lines:
            if len(dupes_text) + len(line) + 1 > 980:
                dupes_text += "\n… *(more dupes saved)*"
                break
            dupes_text += f"{line}\n"
    else:
        dupes_text = "No dupes saved yet."
    embed.add_field(name="✨ Dupes (Highest First)", value=dupes_text.strip(), inline=False)

    await interaction.followup.send(embed=embed)
    
@bot.tree.command(name="traded", description="Log a completed trade (even with a stranger!) to update your album")
@app_commands.describe(
    gave="The sticker you sent (e.g. Red Skull 4★)",
    got="The sticker you received (e.g. Tangled 4★)",
    with_who="Who you traded with (e.g. joebob)",
    account="Which of your accounts made the trade (default: Main)"
)
async def traded(
    interaction: discord.Interaction,
    gave: str,
    got: str,
    with_who: str = "stranger",
    account: str = "Main"
):
    acct_name = account.strip() or "Main"
    acct_data = log_trade(interaction.user.id, acct_name, gave, got, with_who)
    sends_left = 5 - acct_data["sends_used"]

    await interaction.response.send_message(
        f"**Trade Logged for {acct_name}!**\n"
        f"• Sent: **{gave}** *(removed 1 dupe)*\n"
        f"• Got: **{got}** *(cleared from missing)*\n"
        f"• Traded with: **{with_who}**\n"
        f"• Daily sends left: **{sends_left}/5**"
    )

@bot.tree.command(name="who_has", description="Find which teammate has a duplicate sticker to trade")
@app_commands.describe(sticker="Sticker name to search for (e.g. Red Skull)")
async def who_has(interaction: discord.Interaction, sticker: str):
    matches = find_dupes(sticker)
    if not matches:
        await interaction.response.send_message(f"No teammates have **{sticker}** logged as a dupe yet.")
        return

    lines = [
        f"• <@{m['user_id']}> (**{m['account']}**) — **{m['sticker']}** (x{m['count']}, {m['sends_left']}/5 sends left)"
        for m in matches[:15]
    ]
    await interaction.response.send_message(
        f"**Teammates with `{sticker}`:**\n" + "\n".join(lines)
    )

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"BotGo is online as {bot.user}!")


bot.run(DISCORD_TOKEN)

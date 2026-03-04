import discord
from discord.ext import commands
import json
import os
from database import Database

# ─── Config ───────────────────────────────────────────────────────────────────
with open("config.json", "r") as f:
    config = json.load(f)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
bot.db = Database("shop.db")
bot.config = config

# ─── Load Cogs ────────────────────────────────────────────────────────────────
async def load_extensions():
    for ext in ["cogs.shop", "cogs.admin", "cogs.tickets", "cogs.history"]:
        await bot.load_extension(ext)

@bot.event
async def on_ready():
    await load_extensions()
    await bot.tree.sync(guild=discord.Object(id=1473505767788380260))
    print(f"✅ {bot.user} est en ligne !")
    print(f"   Serveurs : {len(bot.guilds)}")
    activity = discord.Activity(type=discord.ActivityType.watching, name="🛒 Shop Ouvert")
    await bot.change_presence(activity=activity)

bot.run(config["token"])

import discord
from discord.ext import commands
import json
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from database import Database

# ─── Keep-Alive (pour Render free tier) ──────────────────────────────────────
class PingHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive!")
    def log_message(self, *args):
        pass  # Silence les logs HTTP

def keep_alive():
    server = HTTPServer(("0.0.0.0", 8080), PingHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    print("✅ Keep-alive server started on port 8080")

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
        try:
            await bot.load_extension(ext)
            print(f"   ✅ {ext} chargé")
        except Exception as e:
            print(f"   ❌ {ext} erreur : {e}")

@bot.event
async def on_ready():
    await load_extensions()
    guild = discord.Object(id=1473505767788380260)
    bot.tree.copy_global_to(guild=guild)
    synced = await bot.tree.sync(guild=guild)
    print(f"✅ {bot.user} est en ligne !")
    print(f"   Serveurs : {len(bot.guilds)}")
    print(f"   Commandes sync : {len(synced)}")
    activity = discord.Activity(type=discord.ActivityType.watching, name="🛒 Shop Ouvert")
    await bot.change_presence(activity=activity)

keep_alive()
bot.run(config["token"])

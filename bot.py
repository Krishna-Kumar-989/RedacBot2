import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
from database import init_db
from recharge_core import init_recharge_db

load_dotenv()

class StakeBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.voice_states = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        # Build strict DB indexes for scaling
        await init_db()
        await init_recharge_db()
        
        # Load cogs
        for filename in os.listdir("./cogs"):
            if filename.endswith(".py"):
                await self.load_extension(f"cogs.{filename[:-3]}")
        print(f"Loaded extensions: {[f for f in os.listdir('./cogs') if f.endswith('.py')]}")

    async def on_ready(self):
        print(f"Logged in as {self.user} (ID: {self.user.id})")
        print("------")
        print("Active in the following servers:")
        for guild in self.guilds:
            print(f" - {guild.name} (ID: {guild.id})")
        print("------")
        try:
            # Sync globally (for discovery, can take 1 hour)
            synced = await self.tree.sync()
            print(f"Synced {len(synced)} command(s) globally.")
            
            # Sync locally to all servers the bot is in (INSTANT)
            for guild in self.guilds:
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                print(f"Forced instant command sync to server: {guild.name}")
                
        except Exception as e:
            print(f"Failed to sync commands: {e}")

if __name__ == "__main__":
    bot = StakeBot()
    token = os.getenv("DISCORD_TOKEN")
    if token:
        bot.run(token)
    else:
        print("DISCORD_TOKEN not found in .env")

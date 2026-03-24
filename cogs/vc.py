import discord
from discord.ext import commands, tasks
from database import adjust_balance

class VCIntegration(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Track when users joined VC: {user_id: timestamp_joined}
        self.vc_sessions = {}
        # Reward rate: 50 coins per minute
        self.reward_rate = 50.0 
        self.reward_loop.start()

    def cog_unload(self):
        self.reward_loop.cancel()

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.bot:
            return

        # Joined a VC
        if before.channel is None and after.channel is not None:
            self.vc_sessions[member.id] = True

        # Left all VCs
        elif before.channel is not None and after.channel is None:
            if member.id in self.vc_sessions:
                del self.vc_sessions[member.id]

    @tasks.loop(minutes=1)
    async def reward_loop(self):
        """Give rewards to users currently in VC every minute."""
        for user_id in list(self.vc_sessions.keys()):
            # We don't check if they are deafened/muted for simplicity, 
            # but that could be added here by cross-referencing guild voice states.
            await adjust_balance(user_id, self.reward_rate)

    @reward_loop.before_loop
    async def before_reward_loop(self):
        await self.bot.wait_until_ready()
        # Initialize active VC sessions on startup
        for guild in self.bot.guilds:
            for vc in guild.voice_channels:
                for member in vc.members:
                    if not member.bot:
                        self.vc_sessions[member.id] = True

async def setup(bot: commands.Bot):
    cog = VCIntegration(bot)
    await bot.add_cog(cog)

import discord
from discord.ext import commands
from discord import app_commands

class Help(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="chhelp", description="View the official guide for all bot commands and features")
    async def chhelp(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="📖 Chakhna Command Guide",
            description="Welcome to redacCasino! Here is a complete list of commands and how to use them to grow your wealth.",
            color=0x5865F2
        )
        
        embed.add_field(
            name="🪙 ECONOMY & DASHBOARD",
            value=(
                "**`/chbalance [member]`**\nCheck your redacCoins, outstanding debt, and negative penalty status.\n\n"
                "**`/chdashboard`**\nOpen your interactive personal terminal to track borrowed/lent funds and review your last 10 transactions.\n\n"
                "**`/chlend [borrower] [amount] [rate] [duration]`**\nOffer a loan to another player. They must explicitly accept. If they fail to pay by the due date, their balance is garnished and late fees are applied!"
            ),
            inline=False
        )
        
        embed.add_field(
            name="🎲 CASINO GAMES",
            value=(
                "**`/chcrash [bet]`** - Watch the multiplier climb. Cash out before it explodes!\n"
                "**`/chmines [bet] [mines]`** - 5x5 Grid. Clear gems to raise your multiplier, avoid bombs.\n"
                "**`/chplinko [bet] [risk]`** - Drop a ball down the pegboard for huge edge multipliers.\n"
                "**`/chtower [bet]`** - Climb the 5-level grid safely to hit the jackpot.\n"
                "**`/chlimbo [bet] [target]`** - Predict the rocket's multiplier.\n"
                "**`/chdice [bet]`** - Call whether the 1-100 roll lands Over or Under 50.\n\n"
                "*Tip: Every game has a `How to Play ❓` button attached if you need the rules!*"
            ),
            inline=False
        )
        
        embed.add_field(
            name="💳 RECHARGE TOKENS",
            value=(
                "**`/chrecharge [code]`**\n"
                "Out of redacCoins? Redeem a recharge code to instantly boost your balance!\n"
                "Get your recharge tokens from our official website: [Get Recharge Tokens](https://chakhna-token-frontend.vercel.app/)"
            ),
            inline=False
        )
        
        embed.add_field(
            name="🎤 PASSIVE REWARDS",
            value="You earn **50 redacCoins every minute** automatically just by hanging out in any Voice Channel!",
            inline=False
        )
        
        embed.set_footer(text="Provably Fair • Chakhna • Use slash commands (/) to get started")
        
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))

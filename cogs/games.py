import discord
from discord.ext import commands
from discord import app_commands
import sys
import os


sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from database import get_user
from views.games.dice import DiceView
from views.games.mines import MinesView
from views.games.limbo import LimboView
from views.games.crash import CrashView
from views.games.plinko import PlinkoView
from views.games.tower import TowerView

class Games(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def check_balance(self, interaction: discord.Interaction, amount: float) -> bool:
        if amount <= 0:
            await interaction.response.send_message("Bet amount must be greater than 0.", ephemeral=True)
            return False
        
        user_data = await get_user(interaction.user.id)
        if user_data.get("balance", 0) < amount:
            await interaction.response.send_message("You do not have enough redacCoins for this bet.", ephemeral=True)
            return False
            
        return True

    @app_commands.command(name="chdice", description="Play a simple game of dice")
    @app_commands.describe(bet="Amount to bet")
    async def play_chdice(self, interaction: discord.Interaction, bet: float):
        if not await self.check_balance(interaction, bet):
            return
            
        view = DiceView(interaction.user, bet)
        view.message = await interaction.response.send_message(
            embed=discord.Embed(
                title="🎲 Stake Dice", 
                description=f"**Stake:** 🪙 `{bet:,.2f}`\n\nChoose carefully: Will the dice roll **OVER 50.50** or **UNDER 49.50**?\n*Multiplier is set at 2.0x.*", 
                color=0x5865F2
            ).set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url).set_footer(text="redacCasino"),
            view=view
        )

    @app_commands.command(name="chmines", description="Play a grid-based mines game")
    @app_commands.describe(bet="Amount to bet", mines="Number of mines (1-19)")
    async def play_chmines(self, interaction: discord.Interaction, bet: float, mines: app_commands.Range[int, 1, 19]):
        if not await self.check_balance(interaction, bet):
            return
            
        view = MinesView(interaction.user, bet, mines)
        view.message = await interaction.response.send_message(
            embed=discord.Embed(
                title="💣 Stake Mines", 
                description=f"**Stake:** 🪙 `{bet:,.2f}`\n**Mines:** 💣 `{mines}`\n\nTap a tile below to reveal a safe gem. Avoid the mines to increase your multiplier!", 
                color=0x5865F2
            ).set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url).set_footer(text="redacCasino"),
            view=view
        )

    @app_commands.command(name="chlimbo", description="Play limbo to hit a target multiplier")
    @app_commands.describe(bet="Amount to bet", target="Target multiplier (e.g., 2.0, 10.5)")
    async def play_chlimbo(self, interaction: discord.Interaction, bet: float, target: float):
        if not await self.check_balance(interaction, bet):
            return
            
        if target <= 1.0:
            await interaction.response.send_message("Target multiplier must be greater than 1x", ephemeral=True)
            return

        view = LimboView(interaction.user, bet, target)
        view.message = await interaction.response.send_message(
            embed=discord.Embed(
                title="🚀 Stake Limbo", 
                description=f"**Stake:** 🪙 `{bet:,.2f}`\n**Target:** 🎯 `{target}x`\n\nHit BLAST OFF to see if the rocket reaches your target multiplier!", 
                color=0x5865F2
            ).set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url).set_footer(text="redacCasino"),
            view=view
        )

    @app_commands.command(name="chcrash", description="Play the classic crash multiplier game")
    @app_commands.describe(bet="Amount to bet")
    async def play_chcrash(self, interaction: discord.Interaction, bet: float):
        if not await self.check_balance(interaction, bet):
            return
            
        view = CrashView(interaction.user, bet)
        # Send initial message, then start game physics
        message = await interaction.response.send_message(
            embed=view.generate_embed("playing"),
            view=view
        )
        msg_obj = await interaction.original_response()
        await view.start_game(msg_obj)

    @app_commands.command(name="chplinko", description="Drop a ball through a pegboard for multipliers")
    @app_commands.describe(
        bet="Amount to bet", 
        risk="low, medium, or high risk (changes payouts)"
    )
    @app_commands.choices(risk=[
        app_commands.Choice(name="Low Risk", value="low"),
        app_commands.Choice(name="Medium Risk", value="medium"),
        app_commands.Choice(name="High Risk", value="high")
    ])
    async def play_chplinko(self, interaction: discord.Interaction, bet: float, risk: str):
        if not await self.check_balance(interaction, bet):
            return
            
        view = PlinkoView(interaction.user, bet, risk)
        embed = discord.Embed(
            title="🔴 Stake Plinko", 
            description=f"**Stake:** 🪙 `{bet:,.2f}`\n**Risk:** `{risk.capitalize()}`\n\nDrop the ball into the board to see what multiplier slot it lands in!", 
            color=0x5865F2
        ).set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url).set_footer(text="redacCasino")
        await interaction.response.send_message(embed=embed, view=view)

    @app_commands.command(name="chtower", description="Climb the dragon tower for huge multipliers")
    @app_commands.describe(bet="Amount to bet")
    async def play_chtower(self, interaction: discord.Interaction, bet: float):
        if not await self.check_balance(interaction, bet):
            return
            
        view = TowerView(interaction.user, bet)
        # The embed generation logic is inside view.generate_embed
        await interaction.response.send_message(
            embed=view.generate_embed("playing"), 
            view=view
        )



async def setup(bot: commands.Bot):
    cog = Games(bot)
    await bot.add_cog(cog)

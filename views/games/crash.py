import discord
import random
import asyncio
from database import adjust_balance

class CrashView(discord.ui.View):
    def __init__(self, user: discord.Member, bet_amount: float):
        super().__init__(timeout=None) # Timeout handled manually via crash
        self.user = user
        self.bet_amount = bet_amount
        self.multiplier = 1.00
        self.message = None
        self.crashed = False
        self.cashed_out = False
        self.crash_point = self.generate_crash_point()
        
        # Start the update loop in the background
        self.update_task = None

    def generate_crash_point(self) -> float:
        # Crash logic: 99% RTP (1% instant crash at 1.00x)
        if random.random() < 0.01:
            return 1.00
        # Formula for typical crash distribution: E.g., e / (random(0,1) * e)
        # where max possible is bounded. Simplified:
        return max(1.00, 0.99 / random.random())

    async def start_game(self, message: discord.Message):
        self.message = message
        self.update_task = asyncio.create_task(self.run_crash())

    async def run_crash(self):
        await asyncio.sleep(2) # Give player 2 seconds to prepare
        
        while not self.crashed and not self.cashed_out:
            # Exponential growth simulation
            growth = 1.05 + (self.multiplier * 0.02) 
            self.multiplier *= growth
            
            if self.multiplier >= self.crash_point:
                self.multiplier = self.crash_point
                self.crashed = True
                await self.end_game(win=False)
                break
                
            # Cap multiplier display to 2 decimal places
            self.multiplier = round(self.multiplier, 2)
            
            try:
                 # Update discord message (Rate limit safe: ~1 edit per 1.5s)
                 await self.message.edit(embed=self.generate_embed("playing"), view=self)
            except discord.HTTPException:
                 pass
            
            await asyncio.sleep(1.5)

    def generate_embed(self, status="playing"):
        if status == "playing":
             color = 0x5865F2
             title = "📈 Crash - Rocket is flying!"
             desc = f"**Current Multiplier: `{self.multiplier:.2f}x`**"
             footer = "Cashout before it crashes!"
        elif status == "win":
             color = 0x00FF00
             title = "💸 Cashed Out!"
             profit = (self.bet_amount * self.multiplier) - self.bet_amount
             desc = f"**Multiplier: `{self.multiplier:.2f}x`**\nProfit: **`🪙 +{profit:,.2f}`**"
             footer = f"It eventually crashed at {self.crash_point:.2f}x"
        else:
             color = 0xFF0000
             title = "💥 CRASHED!"
             desc = f"**Crashed at: `{self.crash_point:.2f}x`**\nYou lost **`🪙 -{self.bet_amount:,.2f}`**"
             footer = "Too greedy!"

        embed = discord.Embed(title=title, description=desc, color=color)
        embed.set_author(name=self.user.display_name, icon_url=self.user.display_avatar.url)
        embed.add_field(name="Stake", value=f"🪙 {self.bet_amount:,.2f}", inline=True)
        embed.set_footer(text=footer)
        return embed

    async def end_game(self, win: bool):
        for item in self.children:
             item.disabled = True
        
        if not win:
             await adjust_balance(self.user.id, -self.bet_amount, "game", "Lost Crash")
        
        if self.message:
             try:
                 await self.message.edit(embed=self.generate_embed("win" if win else "loss"), view=self)
             except discord.HTTPException:
                 pass

    @discord.ui.button(label="Cashout", style=discord.ButtonStyle.success, emoji="💸", custom_id="crash_cashout")
    async def cashout(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        if self.crashed or self.cashed_out:
            return # Too late!

        self.cashed_out = True
        
        if self.update_task:
            self.update_task.cancel()
            
        profit = (self.bet_amount * self.multiplier) - self.bet_amount
        await adjust_balance(self.user.id, profit, "game", f"Won Crash ({self.multiplier:.2f}x)")
        
        button.disabled = True
        button.label = f"Cashed {self.multiplier:.2f}x"
        await interaction.response.edit_message(embed=self.generate_embed("win"), view=self)

    @discord.ui.button(label="How to Play", style=discord.ButtonStyle.secondary, emoji="❓", custom_id="crash_guide", row=1)
    async def guide_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        guide = "**📈 Crash Guide:**\n1. The rocket takes off and the multiplier climbs live!\n2. You must click Cashout before the rocket crashes.\n3. If it crashes before you cash out, you lose everything."
        await interaction.response.send_message(guide, ephemeral=True)

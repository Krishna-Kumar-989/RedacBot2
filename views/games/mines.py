import discord
import random
from database import adjust_balance

class MinesView(discord.ui.View):
    def __init__(self, user: discord.Member, bet_amount: float, mine_count: int):
        super().__init__(timeout=300)
        self.user = user
        self.bet_amount = bet_amount
        self.mine_count = mine_count
        self.safe_count = 20 - mine_count
        self.revealed_count = 0
        self.multiplier = 1.0
        self.game_over = False
        self.message = None
        
        self.grid = [False] * 20
        mine_indices = random.sample(range(20), self.mine_count)
        for i in mine_indices:
            self.grid[i] = True

        for i in range(20):
            self.add_item(MineButton(x=i % 5, y=i // 5, index=i))
            
        self.add_item(GuideButton())
        self.cancel_btn = CancelButton()
        self.add_item(self.cancel_btn)

    async def on_timeout(self):
        if not self.game_over:
            for item in self.children:
                item.disabled = True
            
            self.game_over = True
            embed = self.message.embeds[0] if self.message else None
            
            if self.revealed_count > 0:
                # The user started revealing but abandoned. Forfeit stake!
                await adjust_balance(self.user.id, -self.bet_amount, "game", f"Mines Abandoned (Timeout forfeit)")
                if embed:
                    embed.color = 0xFF0000
                    embed.description = f"⏱️ **Time's up!** You abandoned the minefield without cashing out.\n\nLost: **`🪙 -{self.bet_amount:,.2f}`**"
            else:
                # The user never clicked a tile, harmless cancel.
                if embed:
                    embed.color = 0x808080
                    embed.description = "⏱️ **Game timed out and was canceled.** You never uncovered any gems, so no funds were drawn."
                    
            if self.message and embed:
                try:
                    await self.message.edit(embed=embed, view=self)
                except discord.HTTPException:
                    pass

    def calculate_multiplier(self):
        if self.revealed_count == 0:
            return 1.0
        chance = 1.0
        for i in range(self.revealed_count):
            chance *= (self.safe_count - i) / (20 - i)
        return round((1.0 / chance) * 0.97, 2)

    def generate_embed(self, status="playing"):
        if status == "playing":
            color = 0x2B2D31
            title = "💣 Stake Mines"
            desc = f"Tap tiles to reveal gems. Avoid the bombs!\n\nCurrent Multiplier: **`{self.multiplier:.2f}x`**"
        elif status == "win":
            color = 0x00FF00
            title = "🎉 Cashed Out!"
            profit = (self.bet_amount * self.multiplier) - self.bet_amount
            desc = f"You safely withdrew your funds!\n\nMultiplier: **`{self.multiplier:.2f}x`**\nProfit: **`🪙 +{profit:,.2f}`**"
        else:
            color = 0xFF0000
            title = "💥 BOOM!"
            desc = f"You hit a mine!\n\nLost: **`🪙 -{self.bet_amount:,.2f}`**"

        embed = discord.Embed(title=title, description=desc, color=color)
        embed.set_author(name=self.user.display_name, icon_url=self.user.display_avatar.url)
        
        if status == "playing":
            embed.add_field(name="Stake", value=f"🪙 {self.bet_amount:,.2f}", inline=True)
            embed.add_field(name="Mines", value=f"💣 {self.mine_count}", inline=True)
            potential_win = self.bet_amount * self.multiplier
            embed.add_field(name="Potential Win", value=f"🪙 {potential_win:,.2f}", inline=False)
            
        embed.set_footer(text="Provably Fair • Chakhna")
        return embed

class MineButton(discord.ui.Button):
    def __init__(self, x: int, y: int, index: int):
        super().__init__(style=discord.ButtonStyle.secondary, label="\u200b", row=y, custom_id=f"mine_{index}")
        self.index = index

    async def callback(self, interaction: discord.Interaction):
        view: MinesView = self.view
        
        if interaction.user.id != view.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        if view.game_over:
            return

        # Ensure cancel button is wiped immediately on the first tap
        if hasattr(view, 'cancel_btn') and view.cancel_btn in view.children:
            view.remove_item(view.cancel_btn)

        is_mine = view.grid[self.index]
        self.disabled = True

        if is_mine:
            view.game_over = True
            self.style = discord.ButtonStyle.danger
            self.emoji = "💥"
            self.label = None
            
            for v_item in view.children:
                if isinstance(v_item, MineButton):
                    v_item.disabled = True
                    if view.grid[v_item.index] and v_item.index != self.index:
                        v_item.style = discord.ButtonStyle.success
                        v_item.emoji = "💣"
                        v_item.label = None
                    elif not view.grid[v_item.index] and not v_item.disabled:
                         # Show what could have been
                         v_item.style = discord.ButtonStyle.secondary
                         v_item.emoji = "💎"
                         v_item.label = None

            await adjust_balance(view.user.id, -view.bet_amount, "game", f"Hit a Mine ({view.revealed_count} gems)")
            await interaction.response.edit_message(embed=view.generate_embed("loss"), view=view)
            
        else:
            self.style = discord.ButtonStyle.success
            self.emoji = "💎"
            self.label = None
            view.revealed_count += 1
            view.multiplier = view.calculate_multiplier()

            cashout_exists = any(isinstance(c, CashoutButton) for c in view.children)
            if not cashout_exists:
                view.add_item(CashoutButton())
            else:
                # Update cashout button text
                for c in view.children:
                    if isinstance(c, CashoutButton):
                         profit = (view.bet_amount * view.multiplier)
                         c.label = f"Cashout 🪙 {profit:,.2f}"

            await interaction.response.edit_message(embed=view.generate_embed("playing"), view=view)

class CashoutButton(discord.ui.Button):
    def __init__(self):
        super().__init__(style=discord.ButtonStyle.primary, label="Cashout", row=4, emoji="💸")

    async def callback(self, interaction: discord.Interaction):
        view: MinesView = self.view
        if interaction.user.id != view.user.id:
            return

        view.game_over = True
        profit_total = view.bet_amount * view.multiplier
        net_profit = profit_total - view.bet_amount

        for v_item in view.children:
            if isinstance(v_item, discord.ui.Button):
                v_item.disabled = True
                
        for v_item in view.children:
            if isinstance(v_item, MineButton) and not v_item.disabled:
                if view.grid[v_item.index]:
                     v_item.style = discord.ButtonStyle.danger
                     v_item.emoji = "💣"

        await adjust_balance(view.user.id, net_profit, "game", f"Cashed Mines ({view.multiplier:.2f}x)")
        await interaction.response.edit_message(embed=view.generate_embed("win"), view=view)

class GuideButton(discord.ui.Button):
    def __init__(self):
        super().__init__(style=discord.ButtonStyle.secondary, label="How to Play", row=4, emoji="❓")

    async def callback(self, interaction: discord.Interaction):
        guide = "**💣 Mines Guide:**\n1. Tap the tiles to reveal hidden gems.\n2. Avoid the bombs! If you hit a bomb, you lose your stake.\n3. Every gem increases your multiplier. Click Cashout at any time to secure your winnings!"
        await interaction.response.send_message(guide, ephemeral=True)

class CancelButton(discord.ui.Button):
    def __init__(self):
        super().__init__(style=discord.ButtonStyle.danger, label="Cancel", row=4, emoji="✖️")

    async def callback(self, interaction: discord.Interaction):
        view: MinesView = self.view
        if interaction.user.id != view.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        view.game_over = True
        
        for item in view.children:
            item.disabled = True
            
        embed = interaction.message.embeds[0]
        embed.description = "🚫 **Bet Canceled!** The thread has safely ended and no funds were deducted."
        embed.color = 0x808080
        
        await interaction.response.edit_message(embed=embed, view=view)

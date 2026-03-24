import discord
import random
from database import adjust_balance

class TowerView(discord.ui.View):
    def __init__(self, user: discord.Member, bet_amount: float):
        super().__init__(timeout=180) # 3 mins to play tower
        self.user = user
        self.bet_amount = bet_amount
        self.current_level = 0 # 0 to 4 (bottom to top)
        self.multipliers = [1.42, 2.14, 3.21, 4.81, 7.22]
        self.game_over = False
        
        # Grid: 5 levels (rows), 3 items per level.
        # False = safe egg, True = dragon
        self.grid = []
        for _ in range(5):
            level = [False, False, False]
            dragon_idx = random.randint(0, 2)
            level[dragon_idx] = True
            self.grid.append(level)
            
        self.buttons = []
        for level in range(5):
            # Discord UI rows are 0 to 4 (top to bottom).
            # To make Level 4 visually the top row, and Level 0 visually the bottom row:
            ui_row = 4 - level 
            for col in range(3):
                btn = TowerButton(level=level, col=col, row=ui_row)
                self.add_item(btn)
                self.buttons.append(btn)
                # Only enable the bottom row (level 0) initially
                if level != 0:
                     btn.disabled = True

        # Add cashout button on the bottom row (ui_row 4)
        self.cashout_btn = discord.ui.Button(label="Cashout", style=discord.ButtonStyle.primary, row=4, emoji="💸", custom_id="tower_cashout")
        self.cashout_btn.callback = self.cashout_callback
        # Disable initially until they clear at least 1 row
        self.cashout_btn.disabled = True
        self.add_item(self.cashout_btn)

        self.guide_btn = discord.ui.Button(label="How to Play", style=discord.ButtonStyle.secondary, row=4, emoji="❓")
        self.guide_btn.callback = self.guide_callback
        self.add_item(self.guide_btn)
        
        self.cancel_btn = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.danger, row=4, emoji="✖️")
        self.cancel_btn.callback = self.cancel_callback
        self.add_item(self.cancel_btn)

    async def guide_callback(self, interaction: discord.Interaction):
        guide = "**🏰 Dragon Tower Guide:**\n1. Click one of the 3 eggs on the active row (start from the bottom).\n2. Two eggs are safe and increase your multiplier. One egg is a dragon that kills you and steals your stake!\n3. You can cashout safely at any level."
        await interaction.response.send_message(guide, ephemeral=True)

    async def cancel_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return
            
        self.game_over = True
        self.disable_all()
        
        embed = interaction.message.embeds[0]
        embed.description = "🚫 **Bet Canceled!** The thread has safely ended and no funds were deducted."
        embed.color = 0x808080
        
        await interaction.response.edit_message(embed=embed, view=self)

    def current_multiplier(self):
        if self.current_level == 0:
            return 1.0 # 1.0x (hasn't started passing rows)
        return self.multipliers[self.current_level - 1]

    async def cashout_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return
            
        if self.game_over or self.current_level == 0:
            return

        self.game_over = True
        profit = (self.bet_amount * self.current_multiplier()) - self.bet_amount
        await adjust_balance(self.user.id, profit, "game", f"Cashed Tower ({self.current_multiplier():.2f}x)")
        
        self.disable_all()
        # Reveal the whole tower
        self.reveal_tower()
        
        embed = self.generate_embed("win", profit)
        await interaction.response.edit_message(embed=embed, view=self)

    def disable_all(self):
        for item in self.children:
            item.disabled = True

    def reveal_tower(self):
        for btn in self.buttons:
            if not btn.clicked_safely:
                # Show what it was
                is_dragon = self.grid[btn.level][btn.col]
                if is_dragon:
                    btn.emoji = "🐉"
                    btn.style = discord.ButtonStyle.danger
                else:
                    btn.emoji = "🥚"
                    btn.style = discord.ButtonStyle.secondary

    def generate_embed(self, status="playing", profit=0):
        mult = self.current_multiplier()
        if status == "playing":
             color = 0x5865F2
             title = "🏰 Dragon Tower"
             desc = f"Start from the bottom and climb! Avoid the dragon.\n\nCurrent Level: **{self.current_level} / 5**\nCurrent Multiplier: **`{mult:.2f}x`**"
        elif status == "win":
             color = 0x00FF00
             title = "💸 Cashed Out!"
             desc = f"You escaped the tower!\n\nMultiplier: **`{mult:.2f}x`**\nProfit: **`🪙 +{profit:,.2f}`**"
        else:
             color = 0xFF0000
             title = "🐉 ROASTED!"
             desc = f"The dragon got you!\n\nYou lost **`🪙 -{self.bet_amount:,.2f}`**"

        embed = discord.Embed(title=title, description=desc, color=color)
        embed.set_author(name=self.user.display_name, icon_url=self.user.display_avatar.url)
        embed.add_field(name="Stake", value=f"🪙 {self.bet_amount:,.2f}", inline=True)
        if status == "playing" and self.current_level < 5:
            embed.add_field(name="Next Mulitplier", value=f"**`{self.multipliers[self.current_level]:.2f}x`**", inline=True)
        embed.set_footer(text="Provably Fair • Chakhna")
        return embed

class TowerButton(discord.ui.Button):
    def __init__(self, level: int, col: int, row: int):
        super().__init__(style=discord.ButtonStyle.secondary, label="\u200b", row=row, custom_id=f"tower_{level}_{col}")
        self.level = level
        self.col = col
        self.clicked_safely = False

    async def callback(self, interaction: discord.Interaction):
        view: TowerView = self.view
        
        if interaction.user.id != view.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        if view.game_over:
            return

        # Ensure cancel button is erased the exact moment a choice is made
        if view.current_level == 0 and hasattr(view, 'cancel_btn') and view.cancel_btn in view.children:
            view.remove_item(view.cancel_btn)

        is_dragon = view.grid[self.level][self.col]
        
        # Disable all buttons in this level
        for btn in view.buttons:
             if btn.level == self.level:
                 btn.disabled = True

        if is_dragon:
            view.game_over = True
            self.style = discord.ButtonStyle.danger
            self.emoji = "💥"
            self.label = None
            
            view.reveal_tower()
            
            await adjust_balance(view.user.id, -view.bet_amount, "game", "Burned on Tower")
            await interaction.response.edit_message(embed=view.generate_embed("loss", 0), view=view)
            
        else:
            self.style = discord.ButtonStyle.success
            self.emoji = "💎"
            self.label = None
            self.clicked_safely = True
            
            view.current_level += 1
            
            if view.current_level == 5:
                # Max win automatically cashout
                view.game_over = True
                profit = (view.bet_amount * view.current_multiplier()) - view.bet_amount
                await adjust_balance(view.user.id, profit, "game", f"Max Tower Win ({view.current_multiplier():.2f}x)")
                view.disable_all()
                view.reveal_tower()
                await interaction.response.edit_message(embed=view.generate_embed("win", profit), view=view)
                return
            
            # Enable next row
            for btn in view.buttons:
                if btn.level == view.current_level:
                    btn.disabled = False
                    
            view.cashout_btn.disabled = False
            view.cashout_btn.label = f"Cash {view.current_multiplier():.2f}x"
            
            await interaction.response.edit_message(embed=view.generate_embed("playing"), view=view)

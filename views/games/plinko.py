import discord
import random
from database import adjust_balance

class PlinkoView(discord.ui.View):
    def __init__(self, user: discord.Member, bet_amount: float, risk: str, rows: int = 14):
        super().__init__(timeout=60)
        self.user = user
        self.bet_amount = bet_amount
        self.risk = risk.lower()  # low, medium, high
        self.rows = rows # Typically 8, 12, or 14
        
        # Approximated Plinko multipliers for 14 rows. 
        # Outer edges = High multiplier, Center = Low multiplier
        self.payouts = {
            "low": [7.1, 3.1, 1.4, 1.1, 1.0, 0.5, 0.5, 0.5, 1.0, 1.1, 1.4, 3.1, 7.1],
            "medium": [40, 11, 3.1, 1.5, 0.7, 0.4, 0.2, 0.4, 0.7, 1.5, 3.1, 11, 40],
            "high": [420, 56, 18, 5, 1.9, 0.3, 0.2, 0.3, 1.9, 5, 18, 56, 420]
        }
        
    @discord.ui.button(label="Drop Ball 🔴", style=discord.ButtonStyle.primary, emoji="⏬")
    async def drop_ball(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        self.disable_all_items()
        
        # Simulate dropping the ball (0 = Left, 1 = Right)
        # Final position is the sum of rights. Range [0, rows]
        position = sum(random.choice([0, 1]) for _ in range(self.rows))
        
        # Cap position to payout index bounds (0 to 12 for 14 rows, since there are 13 buckets)
        index = min(max(position, 0), len(self.payouts[self.risk]) - 1)
        
        multiplier = self.payouts[self.risk][index]
        profit = (self.bet_amount * multiplier) - self.bet_amount
        await adjust_balance(self.user.id, profit, "game", f"Played Plinko ({multiplier}x)")
        
        # Visual representation of the board slots
        board_visual = ""
        for i, mult in enumerate(self.payouts[self.risk]):
             if i == index:
                 board_visual += f"**[{mult}x]** "
             else:
                 board_visual += f"`{mult}x` "

        color = 0x00FF00 if multiplier > 1.0 else 0xFF0000
        result_text = "🎉 Nice Drop!" if multiplier > 1.0 else "📉 Unlucky!"
        
        embed = discord.Embed(
            title="🔴 Plinko Drop",
            description=f"{result_text}\n\n**Board Payouts:**\n{board_visual}\n\nBall landed in slot **{index+1}**! Multiplier: **`{multiplier}x`**",
            color=color
        )
        embed.set_author(name=self.user.display_name, icon_url=self.user.display_avatar.url)
        embed.add_field(name="Stake", value=f"🪙 {self.bet_amount:,.2f}", inline=True)
        embed.add_field(name="Risk", value=self.risk.capitalize(), inline=True)
        
        if profit >= 0:
            embed.add_field(name="Profit", value=f"🪙 +{profit:,.2f}", inline=False)
        else:
            embed.add_field(name="Loss", value=f"🪙 {profit:,.2f}", inline=False)

        embed.set_footer(text="Provably Fair • Chakhna")

        await interaction.response.edit_message(embed=embed, view=self)

    def disable_all_items(self):
        for item in self.children:
            item.disabled = True

    @discord.ui.button(label="How to Play", style=discord.ButtonStyle.secondary, emoji="❓", row=1)
    async def guide_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        guide = "**🔴 Plinko Guide:**\n1. A ball is dropped down a pegboard.\n2. High risk means big wins on the outer edges and huge losses in the middle.\n3. Low risk gives small, steady payouts."
        await interaction.response.send_message(guide, ephemeral=True)

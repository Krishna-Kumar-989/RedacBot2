import discord
import random
from database import adjust_balance

class LimboView(discord.ui.View):
    def __init__(self, user: discord.Member, bet_amount: float, target_multiplier: float):
        super().__init__(timeout=60)
        self.user = user
        self.bet_amount = bet_amount
        self.target_multiplier = max(1.01, target_multiplier)
        self.message = None

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        
        # If it timed out, they didn't press blasted off, so no funds are drawn.
        if self.message:
            try:
                embed = self.message.embeds[0]
                embed.description = "⏱️ **Game timed out and was canceled.** Stake was not deducted."
                embed.color = 0x808080
                await self.message.edit(embed=embed, view=self)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="BLAST OFF!", style=discord.ButtonStyle.primary, emoji="🚀", custom_id="limbo_play")
    async def play_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        cancel_btn = next((x for x in self.children if getattr(x, 'custom_id', '') == "limbo_cancel"), None)
        if cancel_btn:
            self.remove_item(cancel_btn)

        for item in self.children:
            item.disabled = True
            
        rand_val = random.uniform(1.0, 100.0)
        rolled_multiplier = 99.0 / rand_val
        if rolled_multiplier < 1.0: 
            rolled_multiplier = 1.0

        win = rolled_multiplier >= self.target_multiplier
        
        profit = (self.bet_amount * self.target_multiplier) - self.bet_amount if win else -self.bet_amount
        desc = f"Won Limbo ({self.target_multiplier}x)" if win else f"Burned on Limbo ({self.target_multiplier}x)"
        await adjust_balance(self.user.id, profit, "game", desc)
        
        color = 0x00FF00 if win else 0xFF0000
        
        embed = discord.Embed(
            title="🚀 Limbo",
            description=f"{'🎉 **YOU WON!**' if win else '💥 **CRASHED!**'}",
            color=color
        )
        embed.set_author(name=self.user.display_name, icon_url=self.user.display_avatar.url)
        
        embed.add_field(name="Target", value=f"🎯 {self.target_multiplier}x", inline=True)
        embed.add_field(name="Actual Result", value=f"**`💥 {rolled_multiplier:.2f}x`**", inline=True)
        
        embed.add_field(name="Stake", value=f"🪙 {self.bet_amount:,.2f}", inline=False)
        
        if win:
            embed.add_field(name="Profit", value=f"🪙 +{profit:,.2f}", inline=False)
        else:
            embed.add_field(name="Loss", value=f"🪙 -{self.bet_amount:,.2f}", inline=False)

        embed.set_footer(text="Provably Fair • Chakhna")

        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="How to Play", style=discord.ButtonStyle.secondary, emoji="❓", custom_id="limbo_guide")
    async def guide_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        guide = "**🚀 Limbo Guide:**\n1. You set a target multiplier (e.g. 2.0x).\n2. Click BLAST OFF to roll a random multiplier from 1.0x to infinity.\n3. If the rocket flies *higher* than your target, you win! If it crashes before, you lose."
    @discord.ui.button(label="Cancel Bet", style=discord.ButtonStyle.danger, emoji="✖️", custom_id="limbo_cancel")
    async def cancel_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        for item in self.children:
            item.disabled = True
            
        embed = interaction.message.embeds[0]
        embed.description = "🚫 **Bet Canceled!** The thread has safely ended and no funds were deducted."
        embed.color = 0x808080
        
        await interaction.response.edit_message(embed=embed, view=self)

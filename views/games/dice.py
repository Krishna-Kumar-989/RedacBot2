import discord
import random
from database import adjust_balance

class DiceView(discord.ui.View):
    def __init__(self, user: discord.Member, bet_amount: float):
        super().__init__(timeout=60)
        self.user = user
        self.bet_amount = bet_amount
        self.message = None

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
            
        if self.message:
            try:
                embed = self.message.embeds[0]
                embed.description = "⏱️ **Game timed out and was canceled.** Stake was not deducted."
                embed.color = 0x808080
                await self.message.edit(embed=embed, view=self)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="Roll OVER 50", style=discord.ButtonStyle.success, emoji="📈", custom_id="dice_over")
    async def roll_over(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_roll(interaction, "over", button)

    @discord.ui.button(label="Roll UNDER 50", style=discord.ButtonStyle.danger, emoji="📉", custom_id="dice_under")
    async def roll_under(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_roll(interaction, "under", button)

    @discord.ui.button(label="How to Play", style=discord.ButtonStyle.secondary, emoji="❓", custom_id="dice_guide", row=1)
    async def guide_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        guide = "**🎲 Dice Guide:**\n1. Target is randomly rolled from 0.01 to 100.00.\n2. Guess if the roll will be OVER 50.50 or UNDER 49.50.\n3. Win a 2.0x payout if you guess correctly!"
        await interaction.response.send_message(guide, ephemeral=True)

    @discord.ui.button(label="Cancel Bet", style=discord.ButtonStyle.secondary, emoji="✖️", custom_id="dice_cancel", row=1)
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

    async def process_roll(self, interaction: discord.Interaction, guess: str, pressed_button: discord.ui.Button):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This isn't your game!", ephemeral=True)
            return

        cancel_btn = next((x for x in self.children if getattr(x, 'custom_id', '') == "dice_cancel"), None)
        if cancel_btn:
            self.remove_item(cancel_btn)

        for item in self.children:
            item.disabled = True
            if getattr(item, 'custom_id', '') != pressed_button.custom_id:
                item.style = discord.ButtonStyle.secondary

        roll = random.uniform(0.01, 100.00)
        
        # Slight house edge
        win = False
        if guess == "over" and roll > 50.50:
            win = True
        elif guess == "under" and roll < 49.50:
            win = True

        profit = self.bet_amount if win else -self.bet_amount
        desc = f"Won Dice (Rolled {roll:.2f})" if win else f"Lost Dice (Rolled {roll:.2f})"
        await adjust_balance(self.user.id, profit, "game", desc)

        color = 0x00FF00 if win else 0xFF0000
        result_text = "🎉 **YOU WON!**" if win else "💀 **YOU LOST!**"
        
        embed = discord.Embed(
            title="🎲 Stake Dice",
            description=f"{result_text}\n\nTarget: **{'Over 50.50' if guess == 'over' else 'Under 49.50'}**\nRolled: **`{roll:.2f}`**",
            color=color
        )
        embed.set_author(name=self.user.display_name, icon_url=self.user.display_avatar.url)
        embed.add_field(name="Stake", value=f"🪙 {self.bet_amount:,.2f}", inline=True)
        embed.add_field(name="Multiplier", value="2.00x", inline=True)
        
        if win:
            embed.add_field(name="Payout", value=f"🪙 +{self.bet_amount:,.2f}", inline=False)
        else:
            embed.add_field(name="Loss", value=f"🪙 -{self.bet_amount:,.2f}", inline=False)
            
        embed.set_footer(text="Provably Fair • Chakhna")

        await interaction.response.edit_message(embed=embed, view=self)

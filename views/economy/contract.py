import discord
from datetime import datetime, timedelta
import uuid
from database import get_user, update_user, users_col, loans_col, history_col

class ContractView(discord.ui.View):
    def __init__(self, lender: discord.Member, borrower: discord.Member, amount: float, rate: float, duration_minutes: int):
        super().__init__(timeout=120) # 2 mins to accept
        self.lender = lender
        self.borrower = borrower
        self.amount = amount
        self.rate = rate
        self.duration_minutes = duration_minutes
        self.resolved = False

    async def on_timeout(self):
        if not self.resolved:
            for item in self.children:
                item.disabled = True
            # Edit original message to show timeout
            # Note: The view doesn't easily have reference to the message without passing it, 
            # we can pass it if we store it when sent. But timeout handling without message ref is fine (buttons just stop working).

    def generate_embed(self, status="pending"):
        total_due = self.amount + (self.amount * (self.rate / 100))
        due_date = datetime.utcnow() + timedelta(minutes=self.duration_minutes)

        if status == "pending":
            color = discord.Color.gold()
            title = "📜 Pending Loan Contract"
            desc = f"{self.borrower.mention}, {self.lender.mention} has offered you a loan. Do you accept the terms?"
        elif status == "accepted":
            color = discord.Color.green()
            title = "🤝 Loan Contract Accepted!"
            desc = f"The loan has been finalized. Funds have been transferred."
        else:
            color = discord.Color.red()
            title = "❌ Loan Contract Declined"
            desc = f"The loan offer was rejected or expired."

        embed = discord.Embed(title=title, description=desc, color=color)
        embed.add_field(name="Lender", value=self.lender.mention, inline=True)
        embed.add_field(name="Borrower", value=self.borrower.mention, inline=True)
        embed.add_field(name="Principal", value=f"🪙 {self.amount:,.2f}", inline=False)
        embed.add_field(name="Interest Rate", value=f"{self.rate}%", inline=True)
        embed.add_field(name="Total Due", value=f"🪙 {total_due:,.2f}", inline=True)
        
        if status != "declined":
             embed.add_field(name="Due Date", value=f"<t:{int(due_date.timestamp())}:f>", inline=False)
             
        # Add warning about true debt
        if status == "pending":
             embed.set_footer(text="⚠️ WARNING: Failure to repay will garnish your balance into the negative!")
             
        return embed

    @discord.ui.button(label="Accept Terms", style=discord.ButtonStyle.success, emoji="✅")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.borrower.id:
            await interaction.response.send_message("❌ Only the borrower can accept this contract.", ephemeral=True)
            return

        self.resolved = True
        
        # Double check lender still has funds
        lender_data = await get_user(self.lender.id)
        if lender_data.get("balance", 0) < self.amount:
            await interaction.response.send_message("❌ The lender no longer has enough funds to provide this loan.", ephemeral=True)
            return

        # Disable buttons
        for item in self.children:
            item.disabled = True

        # Calculate final
        interest = self.amount * (self.rate / 100)
        total_due = self.amount + interest
        due_date = datetime.utcnow() + timedelta(minutes=self.duration_minutes)

        # Create loan record
        loan_id = str(uuid.uuid4())
        loan_doc = {
            "_id": loan_id,
            "lender_id": self.lender.id,
            "borrower_id": self.borrower.id,
            "amount": self.amount,
            "interest_rate": self.rate,
            "total_due": total_due,
            "due_date": due_date,
            "status": "active"
        }
        await loans_col.insert_one(loan_doc)

        # Update balances
        # Deduct from lender
        await update_user(self.lender.id, {"balance": lender_data["balance"] - self.amount})
        
        # Add to borrower and update debt
        borrower_data = await get_user(self.borrower.id)
        await users_col.update_one(
            {"_id": self.borrower.id},
            {
                "$inc": {"balance": self.amount, "debt": total_due},
                "$push": {"active_loans": loan_id}
            }
        )
        
        # Log to history
        await history_col.insert_many([
            {"user_id": self.lender.id, "type": "loan_given", "amount": -self.amount, "description": f"Loaned {self.borrower.display_name} @ {self.rate}%", "timestamp": datetime.utcnow()},
            {"user_id": self.borrower.id, "type": "loan_received", "amount": self.amount, "description": f"Borrowed from {self.lender.display_name} @ {self.rate}%", "timestamp": datetime.utcnow()}
        ])

        await interaction.response.edit_message(embed=self.generate_embed("accepted"), view=self)

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.danger, emoji="✖️")
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in [self.borrower.id, self.lender.id]:
            await interaction.response.send_message("❌ Only the lender or borrower can cancel this.", ephemeral=True)
            return

        self.resolved = True
        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=self.generate_embed("declined"), view=self)

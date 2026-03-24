import discord
from discord.ext import commands, tasks
from discord import app_commands
from datetime import datetime, timedelta
import os
from database import get_user, update_user, users_col, loans_col
import uuid
import sys
from recharge_core import verify_and_redeem_code

# Add parent directory to sys.path to import views
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from views.economy.contract import ContractView

class Economy(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.loan_repayment_loop.start()
        self.late_fee_loop.start()

    def cog_unload(self):
        self.loan_repayment_loop.cancel()
        self.late_fee_loop.cancel()

    @app_commands.command(name="chbalance", description="Check your redacCoins balance")
    async def chbalance(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        user_data = await get_user(target.id)
        
        balance_val = user_data.get('balance', 0)
        
        # Color red if in debt, otherwise gold
        color = 0xFF0000 if balance_val < 0 else discord.Color.gold()
        embed = discord.Embed(title=f"{target.display_name}'s Balance", color=color)
        embed.add_field(name="redacCoins", value=f"🪙 **{balance_val:,.2f}**", inline=False)
        
        if user_data.get('debt', 0) > 0:
            embed.add_field(name="Pending Loan Debt", value=f"🪙 {user_data.get('debt'):,.2f}", inline=False)
            
        if balance_val < 0:
            embed.set_footer(text="⚠️ You are in DEBT! Late fees will apply until positive.")
            
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="chlend", description="Lend redacCoins to another user")
    @app_commands.describe(
        borrower="The user to lend to",
        amount="Amount of redacCoins to lend",
        rate="Interest rate percentage (e.g., 5 for 5%)",
        duration_minutes="Duration of the loan in minutes"
    )
    async def chlend(self, interaction: discord.Interaction, borrower: discord.Member, amount: float, rate: float, duration_minutes: int):
        lender = interaction.user
        
        if lender.id == borrower.id:
            await interaction.response.send_message("❌ You cannot lend to yourself.", ephemeral=True)
            return
            
        if amount <= 0 or rate < 0 or duration_minutes <= 0:
            await interaction.response.send_message("❌ Invalid loan parameters.", ephemeral=True)
            return

        lender_data = await get_user(lender.id)
        if lender_data.get("balance", 0) < amount:
            await interaction.response.send_message("❌ You do not have enough redacCoins to lend.", ephemeral=True)
            return

        # Generate contract UI
        view = ContractView(lender, borrower, amount, rate, duration_minutes)
        await interaction.response.send_message(
            content=f"🔔 {borrower.mention}, you have a pending loan offer!", 
            embed=view.generate_embed("pending"), 
            view=view
        )

    @app_commands.command(name="chclaim", description="Claim your free 40 redacCoins allowance")
    async def chclaim(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        user_data = await get_user(user_id)
        
        cooldown_hours = float(os.getenv("CLAIM_COOLDOWN_HOURS", "24"))
        last_claim_raw = user_data.get("last_claim")
        
        now = datetime.utcnow()
        if last_claim_raw:
            # Ensure it's a datetime object
            if isinstance(last_claim_raw, datetime):
                last_claim = last_claim_raw
            else:
                last_claim = datetime.fromisoformat(str(last_claim_raw))
                
            time_passed = now - last_claim
            hours_passed = time_passed.total_seconds() / 3600
            
            if hours_passed < cooldown_hours:
                remaining_hours = cooldown_hours - hours_passed
                await interaction.response.send_message(f"⏳ You must wait **{remaining_hours:.1f} hours** before claiming your free coins again.", ephemeral=True)
                return

        # Grant coins based on environment config
        reward_amount = float(os.getenv("CLAIM_REWARD_AMOUNT", "40"))
        
        from database import adjust_balance
        await adjust_balance(user_id, reward_amount, "reward", f"Free Claim")
        await users_col.update_one({"_id": user_id}, {"$set": {"last_claim": now}})
        
        await interaction.response.send_message(f"🎉 You have claimed your free **{reward_amount:,.2f} redacCoins**! Come back later for more.")

    @app_commands.command(name="chrecharge", description="Redeem a secure 16-character recharge code")
    @app_commands.describe(code="The code generated from the web portal")
    async def chrecharge(self, interaction: discord.Interaction, code: str):
        # Delegate to the standalone Recharge logic module
        result = await verify_and_redeem_code(code, interaction.user.id)
        
        if result["success"]:
            embed = discord.Embed(
                title="✅ Recharge Successful", 
                description=result["message"], 
                color=0x2ECC71
            )
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            await interaction.response.send_message(embed=embed)
        else:
            await interaction.response.send_message(f"❌ {result['message']}", ephemeral=True)

    @tasks.loop(minutes=1)
    async def loan_repayment_loop(self):
        """Background task: Process due loans. Absolute transfer ignoring borrower balance."""
        now = datetime.utcnow()
        due_loans = loans_col.find({"status": "active", "due_date": {"$lte": now}})
        
        async for loan in due_loans:
            borrower_id = loan["borrower_id"]
            lender_id = loan["lender_id"]
            total_due = loan["total_due"]
            loan_id = loan["_id"]

            borrower_data = await get_user(borrower_id)
            current_balance = borrower_data.get("balance", 0)

            # 1. Deduct full amount from borrower (pushes them negative)
            new_borrower_balance = current_balance - total_due
            new_borrower_debt = max(0, borrower_data.get("debt", 0) - total_due) # Clear pending loan debt display
            
            await update_user(borrower_id, {
                "balance": new_borrower_balance,
                "debt": new_borrower_debt
            })
            
            # 2. Give lender ONLY what the borrower actually had available
            actual_repaid = max(0, min(current_balance, total_due))
            shortfall = total_due - actual_repaid
            
            if actual_repaid > 0:
                await users_col.update_one({"_id": lender_id}, {"$inc": {"balance": actual_repaid}})
            
            # 3. Update loan status 
            if shortfall > 0:
                # Loan goes into defaulted state for compounding and future interceptions
                await loans_col.update_one({"_id": loan_id}, {"$set": {"status": "defaulted", "shortfall": shortfall}})
                print(f"Loan {loan_id} defaulted! Lender received {actual_repaid}. Shortfall: {shortfall}")
            else:
                await loans_col.update_one({"_id": loan_id}, {"$set": {"status": "repaid"}})
                await users_col.update_one({"_id": borrower_id}, {"$pull": {"active_loans": loan_id}})
                print(f"Processed loan {loan_id}: Absolute transfer of {total_due} from {borrower_id} to {lender_id}.")

    @tasks.loop(minutes=1)
    async def late_fee_loop(self):
        """Background task: Apply late fees to users in true debt."""
        interval = int(os.getenv("LATE_FEE_INTERVAL_MINUTES", "60"))
        rate = float(os.getenv("LATE_FEE_RATE", "0.05")) # 5% default
        
        # Check if it's the right minute to run based on interval
        current_minute = datetime.utcnow().minute
        if current_minute % interval != 0:
            return
            
        # Find all defaulted loans
        defaulted_loans = loans_col.find({"status": "defaulted"})
        async for loan in defaulted_loans:
            current_shortfall = loan.get("shortfall", 0)
            if current_shortfall <= 0: continue
            
            # Fee is based on the remaining shortfall
            fee = current_shortfall * rate
            new_shortfall = current_shortfall + fee
            
            # Update loan shortfall
            await loans_col.update_one({"_id": loan["_id"]}, {"$set": {"shortfall": new_shortfall}})
            
            # Push borrower deeper into negative balance
            await users_col.update_one({"_id": loan["borrower_id"]}, {"$inc": {"balance": -fee}})
            
            print(f"Applied {fee:.2f} late fee to loan {loan['_id']}. New borrower balance impacted.")

    @late_fee_loop.before_loop
    async def before_late_fee_loop(self):
        await self.bot.wait_until_ready()

    @loan_repayment_loop.before_loop
    async def before_loan_repayment_loop(self):
        await self.bot.wait_until_ready()

async def setup(bot: commands.Bot):
  
    cog = Economy(bot)
    await bot.add_cog(cog)
  

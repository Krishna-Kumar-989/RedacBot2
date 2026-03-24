import discord
from discord.ext import commands
from discord import app_commands
from database import get_user, users_col, loans_col, history_col
from datetime import datetime

class DashboardSelect(discord.ui.Select):
    def __init__(self, user: discord.Member):
        self.target_user = user
        options = [
            discord.SelectOption(label="Overview", description="Balances and totals", emoji="📊", default=True),
            discord.SelectOption(label="Recent Activity", description="Last 10 transactions", emoji="📉"),
            discord.SelectOption(label="My Borrowing", description="Active loans you took", emoji="🤝"),
            discord.SelectOption(label="My Lending", description="Active loans you gave out", emoji="💰")
        ]
        super().__init__(placeholder="Select a dashboard page...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.target_user.id:
            await interaction.response.send_message("❌ This is not your dashboard!", ephemeral=True)
            return

        selected = self.values[0]
        
        # Reset defaults
        for option in self.options:
            option.default = (option.value == selected)
            
        embed = await self.generate_page(selected)
        await interaction.response.edit_message(embed=embed, view=self.view)

    async def generate_page(self, page: str) -> discord.Embed:
        user_id = self.target_user.id
        
        if page == "Overview":
            user_data = await get_user(user_id)
            balance = user_data.get("balance", 0)
            debt = user_data.get("debt", 0)
            
            # Aggregate loan totals
            lent_loans = loans_col.find({"lender_id": user_id, "status": {"$in": ["active", "defaulted"]}})
            borrowed_loans = loans_col.find({"borrower_id": user_id, "status": {"$in": ["active", "defaulted"]}})
            
            total_lent = 0
            lent_count = 0
            async for l in lent_loans:
                total_lent += l.get("shortfall", l.get("total_due", 0))
                lent_count += 1
                
            borrowed_count = await loans_col.count_documents({"borrower_id": user_id, "status": {"$in": ["active", "defaulted"]}})

            color = 0x5865F2 if balance >= 0 else 0xFF0000
            embed = discord.Embed(title=f"📊 {self.target_user.display_name}'s Overview", color=color)
            embed.add_field(name="Current Balance", value=f"🪙 **{balance:,.2f}**", inline=True)
            if debt > 0:
                 embed.add_field(name="Total Pending Debt", value=f"🪙 {debt:,.2f}", inline=True)
            embed.add_field(name="\u200b", value="\u200b", inline=False) # line break
            embed.add_field(name="Money Lent Out", value=f"🪙 {total_lent:,.2f} ({lent_count} loans)", inline=True)
            embed.add_field(name="Active Borrowing", value=f"{borrowed_count} loans", inline=True)

        elif page == "My Borrowing":
            embed = discord.Embed(title=f"🤝 {self.target_user.display_name}'s Owed Loans", color=0xE74C3C)
            borrowed_loans = loans_col.find({"borrower_id": user_id, "status": {"$in": ["active", "defaulted"]}}).sort([("due_date", 1)])
            
            count = 0
            async for loan in borrowed_loans:
                count += 1
                due_val = loan.get("shortfall", loan.get("total_due", 0))
                status = "🚨 DEFAULTED" if loan["status"] == "defaulted" else "🟢 Active"
                due_timestamp = int(loan['due_date'].timestamp())
                
                embed.add_field(
                    name=f"Loan from <@{loan['lender_id']}>",
                    value=f"**Owe:** 🪙 {due_val:,.2f}\n**Status:** {status}\n**Due:** <t:{due_timestamp}:R>",
                    inline=False
                )
            if count == 0:
                embed.description = "You do not currently owe money to anyone. Great job!"

        elif page == "My Lending":
            embed = discord.Embed(title=f"💰 {self.target_user.display_name}'s Lent Funds", color=0x2ECC71)
            lent_loans = loans_col.find({"lender_id": user_id, "status": {"$in": ["active", "defaulted"]}}).sort([("due_date", 1)])
            
            count = 0
            async for loan in lent_loans:
                count += 1
                due_val = loan.get("shortfall", loan.get("total_due", 0))
                status = "🚨 DEFAULTED" if loan["status"] == "defaulted" else "🟢 Active"
                due_timestamp = int(loan['due_date'].timestamp())
                
                embed.add_field(
                    name=f"Loan to <@{loan['borrower_id']}>",
                    value=f"**Owed:** 🪙 {due_val:,.2f} @ {loan['interest_rate']}%\n**Status:** {status}\n**Due:** <t:{due_timestamp}:R>",
                    inline=False
                )
            if count == 0:
                embed.description = "You haven't lent money to anyone."

        elif page == "Recent Activity":
            embed = discord.Embed(title=f"📉 {self.target_user.display_name}'s Recent Activity", color=0xF1C40F)
            history = history_col.find({"user_id": user_id}).sort([("timestamp", -1)]).limit(10)
            
            log_str = ""
            async for item in history:
                time_str = f"<t:{int(item['timestamp'].timestamp())}:R>"
                amount_str = f"🪙 +{item['amount']:,.2f}" if item['amount'] > 0 else f"🪙 {item['amount']:,.2f}"
                log_str += f"**{item['description']}**\n└ {amount_str} | {time_str}\n\n"
                
            if not log_str:
                embed.description = "No recent activity found."
            else:
                embed.description = log_str

        embed.set_thumbnail(url=self.target_user.display_avatar.url)
        return embed


class DashboardView(discord.ui.View):
    def __init__(self, user: discord.Member):
        super().__init__(timeout=180) # 3 min timeout
        self.select_menu = DashboardSelect(user)
        self.add_item(self.select_menu)


class Dashboard(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="chdashboard", description="View your complete personal economy dashboard and history")
    async def chdashboard(self, interaction: discord.Interaction):
        view = DashboardView(interaction.user)
        # Generate the default overview embed to start
        initial_embed = await view.select_menu.generate_page("Overview")
        await interaction.response.send_message(embed=initial_embed, view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(Dashboard(bot))

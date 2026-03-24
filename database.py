import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "stakebot")

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]

users_col = db["users"]
loans_col = db["loans"]
history_col = db["history"]

async def init_db():
    """Create indexes to ensure DB queries remain fast at scale."""
    # Fast dashboard fetching
    await history_col.create_index([("user_id", 1), ("timestamp", -1)])
    
    # Fast repayment/late fee loops
    await loans_col.create_index([("status", 1), ("due_date", 1)])
    
    # Fast loan fetching for dashboard
    await loans_col.create_index("borrower_id")
    await loans_col.create_index("lender_id")
    
    print("MongoDB indexes verified.")

async def get_user(discord_id: int):
    user = await users_col.find_one({"_id": discord_id})
    if not user:
        # Create new user with welcome bonus if configured
        welcome_bonus = float(os.getenv("WELCOME_BONUS", 100000))
        user = {
            "_id": discord_id,
            "balance": welcome_bonus,
            "debt": 0.0,
            "received_welcome_bonus": True,
            "active_loans": []
        }
        await users_col.insert_one(user)
    return user

async def update_user(discord_id: int, update_data: dict):
    await users_col.update_one({"_id": discord_id}, {"$set": update_data})

async def adjust_balance(discord_id: int, amount: float, activity_type: str = None, description: str = None):
    # Log the transaction if an activity description is provided
    if activity_type and description:
        await history_col.insert_one({
            "user_id": discord_id,
            "type": activity_type,
            "amount": amount,
            "description": description,
            "timestamp": datetime.utcnow()
        })
        
    if amount > 0:
        user = await get_user(discord_id)
        current_balance = user.get("balance", 0)
        
        # If adding funds and user is in debt
        if current_balance < 0:
            recovered = min(amount, abs(current_balance))
            remaining_to_distribute = recovered
            
            # Distribute recovered funds to defaulted loans chronologically
            defaulted_loans = loans_col.find({"borrower_id": discord_id, "status": "defaulted"}).sort([("due_date", 1)])
            async for loan in defaulted_loans:
                if remaining_to_distribute <= 0:
                    break
                
                lender_id = loan["lender_id"]
                loan_due = loan.get("shortfall", 0)
                
                if loan_due <= 0: continue
                
                pay_amount = min(remaining_to_distribute, loan_due)
                remaining_to_distribute -= pay_amount
                new_loan_due = loan_due - pay_amount
                
                # Pay lender
                await users_col.update_one({"_id": lender_id}, {"$inc": {"balance": pay_amount}})
                
                if new_loan_due <= 0:
                    await loans_col.update_one({"_id": loan["_id"]}, {"$set": {"status": "repaid", "shortfall": 0}})
                    await users_col.update_one({"_id": discord_id}, {"$pull": {"active_loans": loan["_id"]}})
                else:
                    await loans_col.update_one({"_id": loan["_id"]}, {"$set": {"shortfall": new_loan_due}})

    # Simply increment or decrement the balance (Negative balance acts as the true ledger)
    await users_col.update_one({"_id": discord_id}, {"$inc": {"balance": amount}})

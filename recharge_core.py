import secrets
import string
import os
import random
from datetime import datetime
from database import db, adjust_balance

# Create the isolated collection
recharge_col = db["recharge_codes"]

async def init_recharge_db():
    """Build index to make checking code validity O(1)"""
    await recharge_col.create_index("code", unique=True)

async def generate_code() -> dict:
    """
    Generates a cryptographically secure 16-character code.
    Calculates a random reward amount bound by .env parameters.
    Inserts into MongoDB with used=False.
    """
    alphabet = string.ascii_uppercase + string.digits
    secure_code = ''.join(secrets.choice(alphabet) for i in range(16))
    
    # Format code with dashes for readability (e.g. ABCD-1234-EFGH-5678)
    formatted_code = '-'.join(secure_code[i:i+4] for i in range(0, 16, 4))
    
    min_amount = float(os.getenv("RECHARGE_MIN_AMOUNT", "100"))
    max_amount = float(os.getenv("RECHARGE_MAX_AMOUNT", "500"))
    amount = round(random.uniform(min_amount, max_amount), 2)
    
    doc = {
        "code": formatted_code,
        "amount": amount,
        "used": False,
        "redeemed_by": None,
        "created_at": datetime.utcnow(),
        "redeemed_at": None
    }
    await recharge_col.insert_one(doc)
    return doc

async def verify_and_redeem_code(code: str, user_id: int) -> dict:
    """
    Looks up the code in MongoDB. 
    If found and unused, marks it as used and transfers funds.
    Returns {"success": bool, "message": str, "amount": float}
    """
    code = code.strip().upper()
    
    # Attempt to atomically find and update the code to prevent race conditions
    result = await recharge_col.find_one_and_update(
        {"code": code, "used": False},
        {"$set": {
            "used": True, 
            "redeemed_by": user_id, 
            "redeemed_at": datetime.utcnow()
        }}
    )
    
    if not result:
        # Check if it even exists to give a better error
        exists = await recharge_col.find_one({"code": code})
        if exists:
            # Re-read to see who redeemed it or just say already used
            return {"success": False, "message": "This code has already been redeemed!"}
        else:
            return {"success": False, "message": "Invalid recharge code. Please check your spelling."}
            
    # Atomically secured the code. Award balance.
    amount = result["amount"]
    await adjust_balance(user_id, amount, "recharge", f"Redeemed code: {code}")
    
    return {"success": True, "message": f"Successfully redeemed **{amount:,.2f}** redacCoins!", "amount": amount}

from motor.motor_asyncio import AsyncIOMotorClient
from config import MONGO_DB_URI

mongo_client = AsyncIOMotorClient(MONGO_DB_URI)
db = mongo_client["MusicBotDB"]

chats_col = db["chats"]

async def add_served_chat(chat_id: int):
    chat = await chats_col.find_one({"chat_id": chat_id})
    if not chat:
        await chats_col.insert_one({"chat_id": chat_id})

async def get_served_chats_count() -> int:
    return await chats_col.count_documents({})
  

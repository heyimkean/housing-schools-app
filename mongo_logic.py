# mongo_logic.py
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime


# ---------------------------------------------------------
# Connection (local MongoDB)
# ---------------------------------------------------------
client = MongoClient("mongodb://localhost:27017/")
db = client["housingApp"]

favourites_col = db["favourites"]
searches_col = db["searches"]


# ---------------------------------------------------------
# FAVOURITES  (NoSQL CRUD)
# ---------------------------------------------------------
def save_favourite(user_id, listing_type, listing_id, snapshot):
    """
    Insert a favourite listing for this user.
    listing_type: "housing" or "school"
    listing_id  : int (property_id or school_id)
    snapshot    : dict of the row at time of saving
    """
    doc = {
        "user_id": user_id,
        "listing_type": listing_type,
        "listing_id": int(listing_id),
        "snapshot": snapshot,
        "created_at": datetime.utcnow(),
    }
    favourites_col.insert_one(doc)


def get_favourites(user_id):
    """
    Return list of favourites for this user,
    newest first.
    """
    cursor = favourites_col.find({"user_id": user_id}).sort("created_at", -1)
    return list(cursor)


def delete_favourite(user_id, favourite_id):
    """
    Delete one favourite by its _id (string from Streamlit).
    """
    favourites_col.delete_one(
        {"user_id": user_id, "_id": ObjectId(favourite_id)}
    )


# ---------------------------------------------------------
# SEARCH HISTORY  (NoSQL CRUD)
# ---------------------------------------------------------
def save_search(user_id, query, flats_count, schools_count):
    """
    Log a search performed by the user.
    """
    doc = {
        "user_id": user_id,
        "query": query,
        "flats_count": int(flats_count),
        "schools_count": int(schools_count),
        "searched_at": datetime.utcnow(),
    }
    searches_col.insert_one(doc)


def get_search_history(user_id, limit=50):
    """
    Return recent searches for this user.
    """
    cursor = (
        searches_col.find({"user_id": user_id})
        .sort("searched_at", -1)
        .limit(limit)
    )
    return list(cursor)

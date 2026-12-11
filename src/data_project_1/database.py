"""Optional load into MongoDB. Skipped cleanly when no credentials are set."""

import os

from pymongo import MongoClient


def get_mongo_config(env=None):
    """Read MongoDB settings from environment variables
    """
    env = os.environ if env is None else env
    uri = env.get("MONGODB_URI")
    db = env.get("MONGODB_DB")
    if not uri or not db:
        return None
    return {"uri": uri, "db": db}


def load_to_db(df, collection_name, env=None, client_factory=MongoClient):
    """Replace a MongoDB collection's contents with the rows of df.

    Returns the number of documents inserted, or None if the database is
    not configured (the step is skipped and a message is printed).
    The collection is emptied first, so running the pipeline twice does not
    create duplicate documents.
    """
    config = get_mongo_config(env)
    if config is None:
        print(f"MONGODB_URI/MONGODB_DB not set: skipping database load for '{collection_name}'.")
        return None

    records = df.to_dict(orient="records")
    with client_factory(config["uri"], serverSelectionTimeoutMS=10000) as client:
        collection = client[config["db"]][collection_name]
        collection.delete_many({})
        if records:
            collection.insert_many(records)
    print(f"Loaded {len(records)} documents into {config['db']}.{collection_name}.")
    return len(records)

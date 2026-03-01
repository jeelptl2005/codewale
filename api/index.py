# index.py
from app import app, init_db
import logging
import sys

# Set up logging to see what's happening in Vercel logs
logging.basicConfig(stream=sys.stdout, level=logging.INFO)

def initialize_database():
    """Initialize database with error handling"""
    try:
        logging.info("Initializing database...")
        init_db()
        logging.info("Database initialized successfully!")
    except Exception as e:
        logging.error(f"Database initialization failed: {e}")
        # Don't crash the app - Vercel will still serve requests
        # The app can try to connect during normal operations

# Initialize database
initialize_database()

# Vercel serverless handler
def handler(request):
    return app(request)
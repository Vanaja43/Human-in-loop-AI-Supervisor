from dotenv import load_dotenv
import os

load_dotenv()
print("OPENAI_API_KEY:", os.getenv("OPENAI_API_KEY"))

from app.main import app
print("Import successful")
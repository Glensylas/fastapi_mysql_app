from dotenv import load_dotenv
import os

load_dotenv()

print("MYSQL_USER =", os.getenv("root"))
print("MYSQL_PASSWORD =", os.getenv("okhe@24"))
print("MYSQL_HOST =", os.getenv("MYSQL_HOST"))
print("MYSQL_DB =", os.getenv("greenlink"))


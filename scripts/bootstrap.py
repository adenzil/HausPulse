from pathlib import Path
from secrets import token_urlsafe

from dotenv import dotenv_values, set_key

Path(".local").mkdir(mode=0o700, exist_ok=True)
env = Path(".env")
env.touch(mode=0o600)
env.chmod(0o600)
current = dotenv_values(env)
for key, value in dotenv_values(".env.example").items():
    if key == "OPERATOR_PASSWORD" and not current.get(key):
        set_key(env, key, token_urlsafe(32), quote_mode="never")
    elif key not in current:
        set_key(env, key, value or "", quote_mode="never")

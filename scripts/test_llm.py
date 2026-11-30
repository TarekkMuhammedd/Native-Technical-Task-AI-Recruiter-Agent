import time
from pydantic import BaseModel
from recruiter.llm import ask_text, ask_json


class Hello(BaseModel):
    greeting: str
    language: str


t = time.time()
print(ask_text("Say hi in one short sentence."))
print(f"  -> {time.time() - t:.1f}s")

t = time.time()
print(ask_json("Greet me in Arabic.", Hello))
print(f"  -> {time.time() - t:.1f}s")
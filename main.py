import random
import time

import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from tts_service import EmoControlMethod
from vllm_service import get_think_and_answer

app = FastAPI()


@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.get("/hello/{name}")
async def say_hello(name: str):
    return {"message": f"Hello {name}"}

class Prompt(BaseModel):
    theme: str = "播客"      # 主题
    length: int = 1000      # 长度
    style: str = "严肃"      # 风格
    num: int = 1            # 播客数量
    emo_control_method: EmoControlMethod = None     # 情感控制方法
    emo: list = None        # 情绪向量
    prompt_path: str = None # 音色音频path

@app.post("/thinkandanswer/")
async def think_and_answer(prompt: Prompt):
    gen = get_think_and_answer(
        prompt.theme, prompt.length, prompt.style, prompt.num
    )
    return StreamingResponse(
        gen,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )

@app.post("/task")
async def create_task(prompt: Prompt):
    task_id = (int(time.time() * 1000) << 20) | random.getrandbits(20)
    gen = get_think_and_answer(
        prompt.theme, prompt.length, prompt.style, prompt.num
    )
    return StreamingResponse(
        gen,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
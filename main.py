import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from vllm_client import get_think_and_answer

app = FastAPI()


@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.get("/hello/{name}")
async def say_hello(name: str):
    return {"message": f"Hello {name}"}

class Prompt(BaseModel):
    theme: str  # 主题
    length: int # 长度
    style: str  # 风格
    num: int    # 数量

@app.post("/thinkandanswer/")
async def think_and_answer(prompt: Prompt):
    """先流式传输tokens，最后汇总返回think和answer的内容"""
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
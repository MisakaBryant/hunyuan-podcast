#!/usr/bin/env python3
"""
伪 vLLM 测试桩
POST /v1/completions  流式返回一段固定文字
兼容字段: model/prompt/max_tokens/temperature/top_p/stream...
"""
import json
import random
import time
from typing import List

from fastapi import FastAPI
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

app = FastAPI(title="FakeVLLM", version="0.1.0")
txt = """<think>
</think>
<answer>
A: 你好呀

A: ciallo

</answer>"""


class CompletionReq(BaseModel):
    model: str = "fake-model"
    prompt: str = ""
    max_tokens: int = 128
    temperature: float = 0.7
    top_p: float = 1.0
    stream: bool = True
    echo: bool = False
    stop: List[str] = Field(default_factory=list)


def generate_events(req: CompletionReq):
    """
    模拟流式输出：把一段固定文本切成单词，逐个 yield
    """
    fake_text = txt
    words = [fake_text[i:i+5] for i in range(0, len(fake_text), 5)]
    # 模拟首包延迟
    time.sleep(random.uniform(0.01, 0.05))

    for i, word in enumerate(words):
        # 最后一个 token 多给个结束标记
        finish_reason = "stop" if i == len(words) - 1 else None
        delta = {"content": word if i else word}
        chunk = {
            "id": f"cmpl-fake-{random.randint(0, 99999):05d}",
            "object": "text_completion",
            "created": int(time.time()),
            "model": req.model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        yield {"data": json.dumps(chunk)}
        time.sleep(random.uniform(0.08, 0.18))   # 模拟推理间隔

    # 开/闭包惯例：最后 yield [DONE]
    yield {"data": "[DONE]"}


@app.post("/v1/chat/completions")
async def completions(req: CompletionReq):
    if req.stream:
        return EventSourceResponse(generate_events(req))
    else:
        # 非流式一次性返回
        text = txt
        return {
            "id": f"cmpl-fake-{random.randint(0, 99999):05d}",
            "object": "text_completion",
            "created": int(time.time()),
            "model": req.model,
            "choices": [{"index": 0, "text": text, "finish_reason": "stop"}],
        }


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8020)
import uvicorn
from fastapi import FastAPI
from sse_starlette import EventSourceResponse
from starlette.staticfiles import StaticFiles

from core.database import Base, engine
from service.task_service import Prompt, new_task
from service.tts_service import audio_generator
from service.vllm_service import text_generator

app = FastAPI()
app.mount("/output", StaticFiles(directory="output"), name="output")

Base.metadata.create_all(bind=engine)

@app.post("/task")
async def create_task(prompt: Prompt):
    task_id = new_task(prompt)
    return {"task_id": task_id}

@app.get("/v1/stream/text")
def stream_text(task_id: str):
    return EventSourceResponse(text_generator(task_id))

@app.get("/v1/stream/audio")
def stream_audio(task_id: str):
    return EventSourceResponse(audio_generator(task_id))


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
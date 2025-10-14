import asyncio
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException
from sse_starlette import EventSourceResponse
from starlette.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from core.database import Base, engine
from core.kafka_consumer import _kafka_consumer_thread
from dto.task import TaskDTO
from service.task_service import Prompt, get_history_page, new_task
from service.tts_service import audio_generator
from service.vllm_service import text_generator


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---------- 启动 ----------
    loop = asyncio.get_running_loop()
    kafka_thread = threading.Thread(
        target=_kafka_consumer_thread,
        args=(loop,),
        daemon=True
    )
    kafka_thread.start()
    logger.info("Kafka consumer thread started")
    yield
    # ---------- 关闭 ----------
    logger.info("Kafka consumer thread will exit (daemon)")


app = FastAPI(lifespan=lifespan)
app.mount("/output", StaticFiles(directory="output"), name="output")

upload_dir = Path("uploads")
upload_dir.mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
app.mount("/static", StaticFiles(directory=".", html=True), name="static")

Base.metadata.create_all(bind=engine)


@app.get("/")
async def root():
    return RedirectResponse(url="/static/home.html")


@app.post("/v1/task")
async def create_task(prompt: Prompt):
    task_id = new_task(prompt)
    return {"task_id": task_id}


@app.get("/v1/stream/text")
def stream_text(task_id: str):
    return EventSourceResponse(text_generator(task_id))


@app.get("/v1/stream/audio")
def stream_audio(task_id: str):
    return EventSourceResponse(audio_generator(task_id))


@app.get("/v1/histories", response_model=list[TaskDTO])
def get_histories(page: int, size: int):
    return get_history_page(page, size)


@app.get("/v1/voices")
def get_voice_list():
    voice_dir = Path("voice")
    if not voice_dir.exists():
        voice_dir.mkdir(exist_ok=True)
    voices = [str(f.relative_to(voice_dir)) for p in ["*.wav", "*.WAV", "*.mp3", "*.MP3"] for f in voice_dir.glob(p)]
    return voices


@app.post("/v1/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        # 生成文件路径
        file_path = upload_dir / file.filename

        # 保存上传的文件
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        # 返回相对路径
        return {"file_path": str(file_path)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

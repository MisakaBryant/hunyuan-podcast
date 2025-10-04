import asyncio
import json
import logging
import shutil
from pathlib import Path

from gradio_client import Client as GradIOClient, handle_file
from kafka import KafkaConsumer

from dao.task_dao import get_task, update_task
from dto.prompt import EmoControlMethod, Prompt

logger = logging.getLogger(__name__)
URL = "http://127.0.0.1:7860/"
client = GradIOClient(URL)
consumer = KafkaConsumer('test_data', bootstrap_servers=['192.168.1.151:9092'])


async def audio_generator(task_id):
    output_dir = Path("output") / task_id
    prompt_dict = get_task(task_id).prompt
    prompt = Prompt.model_validate(prompt_dict)
    seq_list = []
    for msg in consumer:
        segment = json.loads(msg.value.decode('utf-8'))
        seq = segment["seq"]
        seq_list.append(seq)
        speaker = segment["speaker"]
        text = segment["text"]
        tmp_path = await asyncio.to_thread(_gen_wav, prompt.podcast_list, speaker, text)
        if tmp_path:
            permanent = output_dir / f"{seq}.wav"
            await asyncio.to_thread(shutil.copy, tmp_path, permanent)
            public_url = f"/output/{task_id}/{seq}.wav"
            yield {"event": "audio", "data": json.dumps({"seq": seq, "url": public_url})}

    if seq_list:  # 防止空任务
        audio_url = await asyncio.create_task(concat_to_whole(task_id, seq_list, output_dir))
        update_task(task_id, speech=audio_url)
        yield {"event": "finish", "data": json.dumps({"task_id": task_id, "url": audio_url})}




def _gen_wav(podcasts: list, current_speaker, content) -> str | None:
    podcast = podcasts[ord(current_speaker) - ord('A')]
    emo_control_method = podcast.emo_control_method
    emo = podcast.emo
    voice_path = podcast.voice_path
    return _gen_single(content, emo_control_method, emo, voice_path)


def _gen_single(content: str,
                emo_control_method: EmoControlMethod,
                emo: list,
                voice_path: Path,
                ) -> str | None:
    try:
        result = client.predict(
            emo_control_method=emo_control_method.value,
            prompt=handle_file(voice_path),
            text=content,
            emo_ref_path=handle_file(voice_path),
            emo_weight=0.65,
            vec1=emo[0],
            vec2=emo[1],
            vec3=emo[2],
            vec4=emo[3],
            vec5=emo[4],
            vec6=emo[5],
            vec7=emo[6],
            vec8=emo[7],
            emo_text="",
            emo_random=False,
            max_text_tokens_per_segment=120,
            param_16=True,  # do same
            param_17=0.8,  # top_p
            param_18=30,  # top_k
            param_19=0.8,  # temperature
            param_20=0,  # length_penalty
            param_21=3,  # num_beams
            param_22=10,  # repetition_penalty
            param_23=1500,  # max_mel_tokens
            api_name="/gen_single"
        )  # dict
        # {'visible': True,
        # 'value': '/tmp/gradio/9c5d8c89a3220c92c38337d9f67415deca808513a912de497c6dfd90c0c8e57e/spk_1759466656.wav',
        # '__type__': 'update'}
        logger.info(result)
        return result.get("value")
    except Exception as e:
        logger.error(e)


async def concat_to_whole(task_id: str, seq_list: list[int], out_dir: Path):
    """ffmpeg 零重编码拼接"""
    list_path = out_dir / "list.txt"
    with open(list_path, "w", encoding="utf-8") as f:
        for seq in sorted(seq_list):
            f.write(f"file '{seq}.wav'\n")

    whole_path = out_dir / "speech.wav"
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
        "-c", "copy", str(whole_path)
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate()
    logger.info(stdout)
    if proc.returncode != 0:
        logger.error("concat failed: %s", stderr.decode())
        return ""
    return whole_path
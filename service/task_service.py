import uuid

from dao.task_dao import insert_task, update_task
from dto.prompt import Prompt


def new_task(prompt: Prompt):
    task_id = str(uuid.uuid4())
    insert_task(task_id)
    update_task(task_id, prompt=prompt.model_dump())    # TODO: 减少连接次数
    return task_id


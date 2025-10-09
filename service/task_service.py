import uuid

from dao.task_dao import get_all_tasks, get_task_page, insert_task
from dto.prompt import Prompt


def new_task(prompt: Prompt):
    task_id = str(uuid.uuid4())
    insert_task(task_id, prompt=prompt.model_dump())
    return task_id


def get_history_page(page, size):
    return get_task_page(page, size) if page >= 0 else get_all_tasks()
import uuid

from dao.task_dao import get_all_tasks, get_task_page, insert_task
from dto.prompt import Prompt
from dto.task import TaskDTO
from model.task import Task


def new_task(prompt: Prompt):
    task_id = str(uuid.uuid4())
    insert_task(task_id, prompt=prompt.model_dump())
    return task_id


def get_history_page(page, size):
    tasks = get_task_page(page, size) if page >= 1 else get_all_tasks()
    return [task2dto(task) for task in tasks]

def task2dto(task: Task):
    task_dto = TaskDTO(
        id=task.id,
        done=task.done,
        prompt=Prompt.model_validate(task.prompt) if task.prompt else None,
        text=task.text,
        speech=task.speech,
        created_at=task.created_at
    )
    return task_dto

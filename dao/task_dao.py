from core.database import get_database_session
from model.task import Task


def get_task(task_id):
    with get_database_session() as db_session:
        return db_session.get(Task, task_id)


def insert_task(task_id):
    task = Task(id=task_id, done=False)
    with get_database_session() as db_session:
        db_session.add(task)


def insert_task(task_id, prompt):
    task = Task(id=task_id, done=False, prompt=prompt)
    with get_database_session() as db_session:
        db_session.add(task)


def update_task(task_id, prompt=None, text=None, speech=None, done=False):
    with get_database_session() as db_session:
        task = db_session.get(Task, task_id)
        if task is None:
            raise RuntimeError(f"Task not found: {task_id}")
        if prompt is not None:
            task.prompt = prompt
        if text is not None:
            task.text = text
        if speech is not None:
            task.speech = speech
        if done:
            task.done = done


def delete_task(task_id):
    with get_database_session() as db_session:
        task = db_session.get(Task, task_id)
        if task is None:
            raise RuntimeError("Task not found")
        db_session.delete(task)


def get_task_page(page, size):
    with get_database_session() as db_session:
        return db_session.query(Task).order_by(Task.created_at.desc()).offset((page - 1) * size).limit(size).all()


def get_all_tasks():
    with get_database_session() as db_session:
        return db_session.query(Task).all()

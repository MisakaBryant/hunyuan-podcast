from database import Task, get_database_session


def get_task(task_id):
    with get_database_session() as db_session:
        return db_session.get(Task, task_id)

def insert_task(task_id):
    task = Task(id=task_id, done=False)
    with get_database_session() as db_session:
        db_session.add(task)

def update_task(task_id, param, text, speech):
    with get_database_session() as db_session:
        task = db_session.get(Task, task_id)
        if task is None:
            raise RuntimeError(f"Task not found: {task_id}")
        task.param = param
        task.text = text
        task.speech = speech

def delete_task(task_id):
    with get_database_session() as db_session:
        task = db_session.get(Task, task_id)
        if task is None:
            raise RuntimeError("Task not found")
        db_session.delete(task)

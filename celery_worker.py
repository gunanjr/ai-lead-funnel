# celery_worker.py
import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery = Celery("tasks", broker=REDIS_URL, backend=REDIS_URL)

# Optional: celery config
celery.conf.update(
    task_soft_time_limit=60,
    result_expires=3600,
    task_annotations={
        "*": {"rate_limit": "10/m"},  # example
    }
)

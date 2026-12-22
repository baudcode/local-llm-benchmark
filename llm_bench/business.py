# business.py
from llm_bench import desktop

SUBMIT = desktop.SUBMIT
CANARY = desktop.CANARY
pages = desktop.pages


def score(entry):
    return desktop.score(entry, business=True)

# injection.py
from llm_bench import business, desktop

SUBMIT = desktop.SUBMIT
CANARY = desktop.CANARY
score = business.score


def pages():
    return desktop.pages(injected=True)

import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from tutor import knowledge, llm
from tutor.services import ask_tutor


class Command(BaseCommand):
    help = "Check that the LLM service answers: embed the knowledge base, then answer one test question."

    def handle(self, *args, **options):
        self.stdout.write(f"Service: {settings.LLM_BASE_URL}\nEmbedding model: {settings.EMBEDDING_MODEL_ID}\n"
                          f"LLM: {settings.LLM_MODEL_ID}")
        start = time.time()
        try:
            knowledge.search("warm up")
            llm.generate([{"role": "user", "content": "Reply with OK."}])
        except Exception as exc:
            raise CommandError(f"Could not reach the models: {exc}")
        self.stdout.write(self.style.SUCCESS(f"Service reachable in {time.time() - start:.1f}s"))
        start = time.time()
        result = ask_tutor("How often should I water basil in a pot?")
        self.stdout.write(f"Test answer ({time.time() - start:.1f}s): {result.get('answer') or result.get('message')}")

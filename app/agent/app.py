import json

from app.agent.sql_agent import answer_question
from app.shared.models import AskRequest

try:
    from database.seed_local import main as seed_sqlite_database
except ImportError:
    seed_sqlite_database = None

try:
    from bedrock_agentcore.runtime import BedrockAgentCoreApp
except ImportError:
    BedrockAgentCoreApp = None


def invoke(payload: dict | str) -> dict:
    if isinstance(payload, str):
        payload = json.loads(payload)

    if "prompt" in payload and "question" not in payload:
        prompt = payload["prompt"]
        payload = json.loads(prompt) if isinstance(prompt, str) else prompt

    request = AskRequest.model_validate(payload)
    response = answer_question(request)
    return response.model_dump()


def handler(event: dict, context: object | None = None) -> dict:
    payload = event.get("payload", event)
    return invoke(payload)


def main() -> None:
    if seed_sqlite_database is not None:
        seed_sqlite_database()

    if BedrockAgentCoreApp is None:
        print("bedrock-agentcore is not installed. Local handler is available as app.agent.app:handler.")
        return

    app = BedrockAgentCoreApp()

    @app.entrypoint
    def agent_invocation(payload: dict | str) -> dict:
        return invoke(payload)

    app.run()


if __name__ == "__main__":
    main()

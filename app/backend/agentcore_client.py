import json

from app.backend.config import settings
from app.shared.models import AskRequest, AskResponse


def invoke_agentcore(request: AskRequest) -> AskResponse:
    if not settings.agent_runtime_arn:
        raise ValueError("AGENT_RUNTIME_ARN is required when APP_MODE=aws.")

    import boto3

    client = boto3.client("bedrock-agentcore", region_name=settings.aws_region)
    response = client.invoke_agent_runtime(
        agentRuntimeArn=settings.agent_runtime_arn,
        payload=json.dumps(request.model_dump()).encode("utf-8"),
    )

    payload_stream = response.get("payload")
    raw_payload = payload_stream.read() if hasattr(payload_stream, "read") else payload_stream
    if isinstance(raw_payload, bytes):
        raw_payload = raw_payload.decode("utf-8")

    return AskResponse.model_validate_json(raw_payload)

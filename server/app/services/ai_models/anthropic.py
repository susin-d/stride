import logging
from collections.abc import Iterator
from typing import Any

from anthropic import Anthropic, APIError

from app.services.ai_models.contracts import (
    AIServiceError,
    ProviderClient,
    ProviderResponse,
    StreamChunk,
    ToolCall,
    classify_provider_error,
    extract_image_attachments,
)

logger = logging.getLogger(__name__)

# Increased from 4096 to support Claude Sonnet 4.6/5 (1M context, 64k output)
# Still within Messages API max; provider will cap if model limits lower.
MAX_TOKENS = 8192


def _convert_tool(tool: dict[str, Any]) -> dict[str, Any]:
    """Convert an OpenAI-style tool definition to Anthropic's input_schema format."""
    return {
        "name": tool["name"],
        "description": tool.get("description", ""),
        "input_schema": tool.get("parameters", {"type": "object", "properties": {}}),
    }


class AnthropicProviderClient(ProviderClient):
    """Anthropic (Claude) provider adapter using the Messages API."""

    def build_client(self, client_options: dict[str, Any]) -> Anthropic:
        # Support custom base_url (ANTHROPIC_URL) and default_headers for beta 1M context
        try:
            options = dict(client_options)
            # Anthropic SDK accepts base_url, default_headers, api_key
            return Anthropic(**options)
        except Exception as error:
            logger.error(f"[Anthropic Provider] Failed to initialize client: {type(error).__name__}: {error}", exc_info=True)
            raise AIServiceError(f"Anthropic client initialization failed: {type(error).__name__}: {error}") from error

    def normalize_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for message in messages:
            role = "assistant" if message["role"] == "assistant" else "user"
            images = extract_image_attachments(message)
            if images and role == "user":
                parts: list[dict[str, Any]] = [{"type": "text", "text": str(message["content"])}]
                for img in images:
                    parts.append(
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": img["mime_type"],
                                "data": img["data_base64"],
                            },
                        }
                    )
                normalized.append({"role": role, "content": parts})
            else:
                normalized.append({"role": role, "content": message["content"]})
        return normalized

    def _response_from(self, response: Any) -> ProviderResponse:
        text = "".join(block.text for block in response.content if block.type == "text") or None
        tool_calls = [
            ToolCall(
                call_id=block.id,
                name=block.name,
                arguments=dict(block.input or {}),
            )
            for block in response.content
            if block.type == "tool_use"
        ]
        # Only the last block can be incomplete when the reply reached the output limit
        if getattr(response, "stop_reason", None) == "max_tokens" and response.content[-1:] and tool_calls:
            tool_calls[-1].cut_off = response.content[-1].type == "tool_use"
        return ProviderResponse(text=text, tool_calls=tool_calls, raw=response)

    def call(
        self,
        model: str,
        instructions: str,
        conversation: Any,
        tools: list[dict[str, Any]],
    ) -> ProviderResponse:
        try:
            response = self.client.messages.create(
                model=model,
                max_tokens=MAX_TOKENS,
                system=instructions,
                messages=conversation,
                tools=[_convert_tool(tool) for tool in tools],
            )
        except APIError as error:
            logger.error(f"[Anthropic Provider] API call failed for model '{model}': {type(error).__name__}: {error}", exc_info=True)
            raise classify_provider_error(error, "anthropic", model) from error
        except Exception as error:
            logger.error(f"[Anthropic Provider] Unexpected failure calling model '{model}': {type(error).__name__}: {error}", exc_info=True)
            raise classify_provider_error(error, "anthropic", model) from error

        return self._response_from(response)

    def call_stream(
        self,
        model: str,
        instructions: str,
        conversation: Any,
        tools: list[dict[str, Any]],
    ) -> Iterator[StreamChunk]:
        try:
            with self.client.messages.stream(
                model=model,
                max_tokens=MAX_TOKENS,
                system=instructions,
                messages=conversation,
                tools=[_convert_tool(tool) for tool in tools],
            ) as stream:
                for delta_text in stream.text_stream:
                    if delta_text:
                        yield StreamChunk(kind="text_delta", text=delta_text)
                final_message = stream.get_final_message()
        except APIError as error:
            logger.error(f"[Anthropic Provider] Streaming call failed for model '{model}': {type(error).__name__}: {error}", exc_info=True)
            raise classify_provider_error(error, "anthropic", model) from error
        except AIServiceError:
            raise
        except Exception as error:
            logger.error(f"[Anthropic Provider] Unexpected streaming failure for model '{model}': {type(error).__name__}: {error}", exc_info=True)
            raise classify_provider_error(error, "anthropic", model) from error
        yield StreamChunk(kind="final", response=self._response_from(final_message))

    def continuation(self, response: ProviderResponse) -> list[Any]:
        return [{"role": "assistant", "content": response.raw.content}]

    def tool_result_blocks(self, call: ToolCall, output: str) -> list[Any]:
        return [
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": call.call_id,
                        "content": output,
                    }
                ],
            }
        ]

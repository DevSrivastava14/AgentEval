
import os
import json

from dotenv import load_dotenv
from pydantic import ValidationError
from openai import OpenAI, AsyncOpenAI
from deepeval.models import DeepEvalBaseLLM

try:
    from .nvidia_rate_limit import paced_async_client, paced_sync_client
    from .schema_response import (
        SCHEMA_RESPONSE_ATTEMPTS,
        parse_schema_response,
        schema_failure,
    )
except ImportError:
    from nvidia_rate_limit import paced_async_client, paced_sync_client
    from schema_response import (
        SCHEMA_RESPONSE_ATTEMPTS,
        parse_schema_response,
        schema_failure,
    )

load_dotenv()


class NemotronEvalModel(DeepEvalBaseLLM):
    def __init__(
        self,
        model_name="nvidia/nemotron-3-ultra-550b-a55b",
        *,
        sync_transport=None,
        async_transport=None,
    ):
        api_key = os.getenv("NVIDIA_API_KEY")

        if not api_key:
            raise ValueError(
                "NVIDIA_API_KEY is missing. Add it to your .env file."
            )

        self.model_name = model_name

        self.client = OpenAI(
            api_key=api_key,
            base_url="https://integrate.api.nvidia.com/v1",
            timeout=180.0,
            max_retries=3,
            http_client=paced_sync_client(180.0, sync_transport),
        )

        self.async_client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://integrate.api.nvidia.com/v1",
            timeout=180.0,
            max_retries=3,
            http_client=paced_async_client(180.0, async_transport),
        )

    def load_model(self):
        return self.client

    def _schema_messages(self, prompt: str, schema):
        content = prompt
        if schema is not None:
            content += (
                "\n\nReturn a JSON object matching this JSON Schema:\n"
                + json.dumps(schema.model_json_schema())
            )
        return [{"role": "user", "content": content}]

    def _reject_schema(self, messages: list, schema, content: str, exc: Exception, attempt: int):
        """Use the one correction attempt, then raise a schema error."""
        if attempt + 1 < SCHEMA_RESPONSE_ATTEMPTS:
            messages.append({"role": "assistant", "content": content})
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Your previous response did not match the "
                        "required JSON schema. Correct it and return "
                        "only a valid JSON object matching this schema. "
                        "Do not omit required fields.\n"
                        + json.dumps(schema.model_json_schema())
                    ),
                }
            )
            return
        print(
            f"Schema response failed for {schema.__name__} "
            f"after {SCHEMA_RESPONSE_ATTEMPTS} attempts.",
            flush=True,
        )
        raise schema_failure(schema, content, exc) from exc

    def _generate(self, prompt: str, schema=None):
        messages = self._schema_messages(prompt, schema)

        for attempt in range(SCHEMA_RESPONSE_ATTEMPTS):
            kwargs = {
                "model": self.model_name,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 4096,
                "stream": False,
            }

            if schema is not None:
                kwargs["response_format"] = {"type": "json_object"}

            response = self.client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content or ""

            if schema is None:
                return content

            try:
                return parse_schema_response(content, schema)
            except (json.JSONDecodeError, ValidationError) as exc:
                self._reject_schema(messages, schema, content, exc, attempt)

        raise RuntimeError("Unexpected schema-generation failure.")

    async def _a_generate(self, prompt: str, schema=None):
        messages = self._schema_messages(prompt, schema)

        for attempt in range(SCHEMA_RESPONSE_ATTEMPTS):
            kwargs = {
                "model": self.model_name,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 4096,
                "stream": False,
            }

            if schema is not None:
                kwargs["response_format"] = {"type": "json_object"}

            response = await self.async_client.chat.completions.create(
                **kwargs
            )
            content = response.choices[0].message.content or ""

            if schema is None:
                return content

            try:
                return parse_schema_response(content, schema)
            except (json.JSONDecodeError, ValidationError) as exc:
                self._reject_schema(messages, schema, content, exc, attempt)

        raise RuntimeError("Unexpected schema-generation failure.")

    def generate(self, prompt: str, schema=None):
        return self._generate(prompt, schema)

    async def a_generate(self, prompt: str, schema=None):
        return await self._a_generate(prompt, schema)

    def get_model_name(self):
        return self.model_name


eval_model = NemotronEvalModel()

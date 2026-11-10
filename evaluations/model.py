
import os
import json

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError
from openai import OpenAI, AsyncOpenAI
from deepeval.models import DeepEvalBaseLLM

try:
    from .nvidia_rate_limit import paced_async_client, paced_sync_client
except ImportError:
    from nvidia_rate_limit import paced_async_client, paced_sync_client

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

    @staticmethod
    def _parse_schema_response(content: str, schema):
        """Parse JSON and normalize known schema-shape mismatches."""
        data = json.loads(content)

        # DeepEval's Verdicts schema expects a "verdicts" list.
        if (
            schema.__name__ == "Verdicts"
            and isinstance(data, dict)
            and "verdict" in data
            and "verdicts" not in data
        ):
            data = {"verdicts": [data]}

        return schema.model_validate(data)

    def _generate(self, prompt: str, schema=None):
        messages = [{"role": "user", "content": prompt}]

        if schema is not None:
            messages[0]["content"] += (
                "\n\nReturn a JSON object matching this JSON Schema:\n"
                + json.dumps(schema.model_json_schema())
            )

        for attempt in range(2):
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
                return self._parse_schema_response(content, schema)

            except (json.JSONDecodeError, ValidationError) as exc:
                if attempt == 1:
                    raise ValueError(
                        f"Nemotron returned invalid JSON for "
                        f"{schema.__name__}: {content}"
                    ) from exc

                # Retry once with explicit correction instructions.
                messages.append(
                    {"role": "assistant", "content": content}
                )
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

        raise RuntimeError("Unexpected schema-generation failure.")

    async def _a_generate(self, prompt: str, schema=None):
        messages = [{"role": "user", "content": prompt}]

        if schema is not None:
            messages[0]["content"] += (
                "\n\nReturn a JSON object matching this JSON Schema:\n"
                + json.dumps(schema.model_json_schema())
            )

        for attempt in range(2):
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
                return self._parse_schema_response(content, schema)

            except (json.JSONDecodeError, ValidationError) as exc:
                if attempt == 1:
                    raise ValueError(
                        f"Nemotron returned invalid JSON for "
                        f"{schema.__name__}: {content}"
                    ) from exc

                messages.append(
                    {"role": "assistant", "content": content}
                )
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

        raise RuntimeError("Unexpected schema-generation failure.")

    def generate(self, prompt: str, schema=None):
        return self._generate(prompt, schema)

    async def a_generate(self, prompt: str, schema=None):
        return await self._a_generate(prompt, schema)

    def get_model_name(self):
        return self.model_name


eval_model = NemotronEvalModel()

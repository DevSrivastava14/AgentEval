"""Offline tests for complete schema responses.

Run from the repository root:

    python evaluations/test_schema_response.py

These tests do not construct a model client or call a provider.
"""

from __future__ import annotations

import json
import unittest

from pydantic import BaseModel

from schema_response import (
    SCHEMA_RESPONSE_ATTEMPTS,
    parse_schema_response,
    schema_document,
)


class _Answer(BaseModel):
    value: str


class SchemaDocumentTests(unittest.TestCase):
    def test_valid_json_parses(self):
        parsed = parse_schema_response('{"value": "ok"}', _Answer)
        self.assertEqual(parsed.value, "ok")

    def test_empty_response_is_rejected(self):
        with self.assertRaises(json.JSONDecodeError):
            schema_document("")

    def test_whitespace_response_is_rejected(self):
        with self.assertRaises(json.JSONDecodeError):
            schema_document(" \n\t ")

    def test_one_json_fence_is_the_document(self):
        parsed = parse_schema_response('```json\n{"value": "ok"}\n```', _Answer)
        self.assertEqual(parsed.value, "ok")

    def test_prose_around_json_is_not_a_document(self):
        with self.assertRaises(json.JSONDecodeError):
            parse_schema_response('Here is the result {"value": "ok"}', _Answer)

    def test_missing_field_and_wrong_type_do_not_validate(self):
        for content in ("{}", '{"value": 1}'):
            with self.subTest(content=content):
                with self.assertRaises(Exception):
                    parse_schema_response(content, _Answer)

    def test_attempt_budget_is_two(self):
        self.assertEqual(SCHEMA_RESPONSE_ATTEMPTS, 2)


if __name__ == "__main__":
    unittest.main()

# Copyright 2023 Wildcard Corp.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pyramid import testing
from pyramid.httpexceptions import HTTPBadRequest

from princexmlserver.db import Database
from princexmlserver.views import convert
from princexmlserver.views import healthz
from princexmlserver.views import home
from princexmlserver.views import ready
from princexmlserver.views import readyz


class ViewTests(unittest.TestCase):
    def setUp(self):
        self.config = testing.setUp()
        self.config.add_settings({
            "db": Database(
                filepath="/tmp/princexmlserver.db",
                use_redis=False,
                redis_url=None),
        })

    def tearDown(self):
        testing.tearDown()

    def test_ready(self):
        req = testing.DummyRequest()
        resp = ready(req)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.text, "ready")

    def test_healthz(self):
        resp = healthz(testing.DummyRequest())

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json, {"ok": True})

    def test_readyz(self):
        req = SimpleNamespace(registry=self.config.registry)

        resp = readyz(req)

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json["ok"])
        self.assertTrue(resp.json["components"]["prince"]["ok"])
        self.assertTrue(resp.json["components"]["database"]["ok"])

    def test_readyz_reports_failed_dependency(self):
        req = SimpleNamespace(registry=self.config.registry)

        with patch.object(
            self.config.registry.settings["db"],
            "probe",
            side_effect=ConnectionError("unavailable"),
        ):
            resp = readyz(req)

        self.assertEqual(resp.status_code, 503)
        self.assertFalse(resp.json["ok"])
        self.assertEqual(
            resp.json["components"]["database"]["error"],
            "ConnectionError",
        )

    def test_home(self):
        req = testing.DummyRequest()
        resp = home(req)
        self.assertEqual(len(resp["stat_rows"]), 1)
        self.assertEqual(resp["stat_rows"][0]["tag_name"], "all")
        self.assertEqual(resp["stat_rows"][0]["conversion_count"], 0)
        self.assertEqual(resp["prince_version"], "16.2")

    def test_convert(self):
        req = SimpleNamespace(
            json={
                "xml": "<html><body>hello</body></html>",
                "css": ["body { color: black; }"],
                "additional_args": {"doctype": "html"},
            },
            registry=self.config.registry,
        )

        with patch(
            "princexmlserver.views.prince.create_pdf",
            return_value=b"%PDF-1.7\n",
        ) as create_pdf:
            resp = convert(req)

        self.assertEqual(resp.content_type, "application/pdf")
        self.assertEqual(b"".join(resp.app_iter), b"%PDF-1.7\n")
        create_pdf.assert_called_once_with(
            "<html><body>hello</body></html>",
            ["body { color: black; }"],
            {
                "doctype": "html",
                "pdf_profile": "PDF/UA-1",
                "pdf_lang": "en",
                "pdf_title": None,
                "pdf_subject": None,
                "pdf_author": None,
                "pdf_keywords": None,
                "pdf_creator": None,
                "conversion_stat_tags": [],
                "uuid": None,
            },
        )

    def test_convert_rejects_unknown_options(self):
        req = SimpleNamespace(
            json={"additional_args": {"shell_argument": "--version"}},
            registry=self.config.registry,
        )

        with self.assertRaises(HTTPBadRequest) as raised:
            convert(req)

        payload = raised.exception.json
        self.assertEqual(payload["error"], "invalid conversion request")
        self.assertEqual(payload["details"][0]["field"], "additional_args.shell_argument")

    def test_convert_rejects_malformed_json(self):
        class MalformedRequest:
            registry = self.config.registry

            @property
            def json(self):
                raise json.JSONDecodeError("invalid", "{", 1)

        with self.assertRaises(HTTPBadRequest) as raised:
            convert(MalformedRequest())

        self.assertEqual(raised.exception.json["details"][0]["type"], "json_invalid")

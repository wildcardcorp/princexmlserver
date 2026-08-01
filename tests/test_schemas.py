# Copyright 2026 Wildcard Corp.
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

import pytest
from pydantic import ValidationError

from princexmlserver.schemas import ConvertRequest


def test_convert_request_defaults():
    request = ConvertRequest.model_validate({})

    assert request.xml == ""
    assert request.css == []
    assert request.additional_args.doctype == "html"
    assert request.additional_args.pdf_profile == "PDF/UA-1"


def test_convert_request_accepts_supported_options():
    request = ConvertRequest.model_validate({
        "xml": "<html><body>hello</body></html>",
        "css": ["body { color: black; }"],
        "additional_args": {
            "doctype": "html",
            "pdf_title": "Example",
            "conversion_stat_tags": ["invoice"],
            "uuid": "document-123",
        },
    })

    assert request.additional_args.pdf_title == "Example"
    assert request.additional_args.conversion_stat_tags == ["invoice"]


@pytest.mark.parametrize(
    "payload",
    [
        {"xml": 123},
        {"css": "body { color: black; }"},
        {"additional_args": {"doctype": "pdf"}},
        {"additional_args": {"unsupported_option": True}},
        {"unexpected": "value"},
    ],
)
def test_convert_request_rejects_invalid_payloads(payload):
    with pytest.raises(ValidationError):
        ConvertRequest.model_validate(payload)

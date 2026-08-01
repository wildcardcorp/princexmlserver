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

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ConvertOptions(BaseModel):
    """Supported Prince options and service-side conversion metadata."""

    model_config = ConfigDict(extra="forbid", strict=True)

    doctype: Literal["auto", "xml", "html"] = "html"
    pdf_profile: str = "PDF/UA-1"
    pdf_lang: str = "en"
    pdf_title: str | None = None
    pdf_subject: str | None = None
    pdf_author: str | None = None
    pdf_keywords: str | None = None
    pdf_creator: str | None = None
    conversion_stat_tags: list[str] = Field(default_factory=list)
    uuid: str | None = None


class ConvertRequest(BaseModel):
    """Validated JSON body accepted by the conversion endpoint."""

    model_config = ConfigDict(extra="forbid", strict=True)

    xml: str = ""
    css: list[str] = Field(default_factory=list)
    additional_args: ConvertOptions = Field(default_factory=ConvertOptions)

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

from datetime import datetime, timezone
from io import BytesIO
import json
import logging
from statistics import mean
import subprocess
import time

from pydantic import ValidationError
from princexmlserver.converter import prince
from princexmlserver.schemas import ConvertRequest
from pyramid.httpexceptions import HTTPBadRequest, HTTPInternalServerError
from pyramid.response import Response
from pyramid.view import view_config


logger = logging.getLogger("princexmlserver")


def _now_formatted():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def _probe_component(probe):
    start = time.perf_counter()
    try:
        probe()
    except Exception as exc:
        logger.exception('readiness dependency probe failed')
        return {
            'ok': False,
            'latency_ms': round((time.perf_counter() - start) * 1000, 2),
            'error': type(exc).__name__,
        }

    return {
        'ok': True,
        'latency_ms': round((time.perf_counter() - start) * 1000, 2),
        'error': None,
    }


def _probe_prince():
    binary = prince._findbinary()
    if binary is None:
        raise FileNotFoundError('Prince binary is unavailable')
    subprocess.run(
        [binary, '--version'],
        check=True,
        capture_output=True,
        timeout=3,
    )


def _missing_database():
    raise RuntimeError('database is not configured')


def _server_status():
    binary = prince._findbinary()
    if binary is None:
        return {
            'status_code': 500,
            'text': 'server misconfigured',
            'class': 'text-danger',
        }
    else:
        return {
            'status_code': 200,
            'text': 'ready',
            'class': 'text-success',
        }


def _stats(req, func, xml, css, additional_args):
    conversion_stat_tags = additional_args.get('conversion_stat_tags', [])
    uuid = additional_args.get('uuid', None)

    conversion_stat_tags.append('all')

    start = time.time()
    result = func(xml, css, additional_args)
    current_elapsed_time = time.time() - start

    db = req.registry.settings.get("db", None)
    if db is None:
        logger.error("database not configured")
        raise HTTPInternalServerError()

    all_conversion_stat_tags = set(json.loads(db.get('conversion_stat_tags', '[]')))
    all_conversion_stat_tags.update(conversion_stat_tags)
    db.put('conversion_stat_tags', json.dumps(list(all_conversion_stat_tags)))

    earliest_stat_date = db.get('earliest_stat_date', None)
    if earliest_stat_date is None:
        db.put('earliest_stat_date', _now_formatted())


    for conversion_stat_tag in all_conversion_stat_tags:
        conversion_count = db.get(f'{conversion_stat_tag}_conversion_count', 0)
        average_conversion_time = db.get(f'{conversion_stat_tag}_average_conversion_time', 0.0)
        longest_conversion_time = db.get(f'{conversion_stat_tag}_longest_conversion_time', 0.0)
        new_total_conversion_time = (float(conversion_count) * average_conversion_time) + current_elapsed_time
        db.put(f'{conversion_stat_tag}_conversion_count', conversion_count + 1)
        db.put(f'{conversion_stat_tag}_average_conversion_time', new_total_conversion_time / (float(conversion_count) + 1.0))
        if current_elapsed_time > longest_conversion_time:
            db.put(f'{conversion_stat_tag}_longest_conversion_time', current_elapsed_time)

        if uuid is not None:
            conversion_counts_by_uuid = json.loads(db.get(f'{conversion_stat_tag}_conversion_counts_by_uuid', '{}'))
            existing_uuid_count = conversion_counts_by_uuid.get(uuid, 0)
            conversion_counts_by_uuid[uuid] = existing_uuid_count + 1
            db.put(f'{conversion_stat_tag}_conversion_counts_by_uuid', json.dumps(conversion_counts_by_uuid))

    return result


@view_config(route_name='ready')
def ready(req):
    server_status = _server_status()
    logger.info(f"reporting status ({server_status['status_code']}): {server_status['text']}")
    del server_status['class']
    return Response(**server_status)


@view_config(route_name='healthz')
def healthz(req):
    return Response(json_body={'ok': True})


@view_config(route_name='readyz', permission='view')
def readyz(req):
    db = req.registry.settings.get('db')
    components = {
        'prince': _probe_component(_probe_prince),
        'database': _probe_component(
            db.probe if db is not None else _missing_database
        ),
    }
    ok = all(component['ok'] for component in components.values())
    return Response(
        json_body={'ok': ok, 'components': components},
        status=200 if ok else 503,
    )


@view_config(route_name='home', renderer='templates/index.pt', permission='view')
def home(req):
    db = req.registry.settings.get("db", None)
    if db is None:
        logger.error("database not configured")
        raise HTTPInternalServerError()

    earliest_stat_date = db.get('earliest_stat_date', _now_formatted())
    view_data = {
        'stat_rows': [],
        'earliest_stat_date': earliest_stat_date,
        'prince_version': prince.version,
        'server_status': _server_status(),
    }
    conversion_stat_tags = json.loads(db.get('conversion_stat_tags', '["all"]'))
    for conversion_stat_tag in conversion_stat_tags:
        count = db.get(f'{conversion_stat_tag}_conversion_count', 0)
        average_conversion_time = db.get(f'{conversion_stat_tag}_average_conversion_time', 0.0)
        longest_conversion_time = db.get(f'{conversion_stat_tag}_longest_conversion_time', 0.0)

        conversion_counts_by_uuid = json.loads(db.get(f'{conversion_stat_tag}_conversion_counts_by_uuid', '{}'))
        conversion_counts = conversion_counts_by_uuid.values()
        if len(conversion_counts):
            average_conversions_per_object = round(mean(conversion_counts), 1)
            max_conversions_per_object = max(conversion_counts)
        else:
            average_conversions_per_object = 'unavailable'
            max_conversions_per_object = 'unavailable'

        view_data['stat_rows'].append({
            'tag_name': conversion_stat_tag,
            'conversion_count': count,
            'average_conversion_time': f'{round(average_conversion_time, 1)} sec',
            'longest_conversion_time': f'{round(longest_conversion_time, 1)} sec',
            'average_conversions_per_object': average_conversions_per_object,
            'max_conversions_per_object': max_conversions_per_object,
        })

    return view_data


@view_config(route_name='convert', permission='view')
def convert(req):
    """
    Post request variables:
        xml: ""
        css: []  # json encoded
        additional_args: {
            'doctype': auto | xml | html (default)
            'pdf_profile': default 'PDF/UA-1' (see https://www.princexml.com/doc/prince-output/#pdf-versions-and-profiles for options)
            'conversion_stat_tags': [str],
            'uuid': str,
        }
    """
    try:
        data = ConvertRequest.model_validate(req.json)
    except json.decoder.JSONDecodeError:
        logger.info('rejected malformed JSON conversion request')
        raise HTTPBadRequest(json_body={
            "error": "invalid conversion request",
            "details": [{
                "field": "body",
                "message": "Request body must be valid JSON",
                "type": "json_invalid",
            }],
        }) from None
    except ValidationError as exc:
        details = [
            {
                "field": ".".join(str(part) for part in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            }
            for error in exc.errors(include_input=False, include_url=False)
        ]
        logger.info('rejected invalid conversion request: %s', details)
        raise HTTPBadRequest(json_body={
            "error": "invalid conversion request",
            "details": details,
        }) from None

    css = data.css
    xml = data.xml
    additional_args = data.additional_args.model_dump()
    if req.registry.settings.get('keep_stats', False):
        pdf = _stats(req, prince.create_pdf, xml, css, additional_args)
    else:
        pdf = prince.create_pdf(xml, css, additional_args)

    resp = Response(content_type='application/pdf')
    resp.app_iter = BytesIO(pdf)
    return resp

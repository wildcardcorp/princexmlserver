PrinceXML Server
================

A simple http service that uses [PrinceXML](https://www.princexml.com/) to convert HTML to PDF documents.

**THIS PROJECT IS NOT AFFILIATED WITH [PrinceXML](https://www.princexml.com/)**

This is a free, open-source, python web service that provides an HTTP interface to
the [PrinceXML](https://www.princexml.com) CLI.


## System Requirements

  * PrinceXML (tested with PrinceXML 16.2)
  * Python 3.12+
  * [uv](https://docs.astral.sh/uv/) for local dependency and environment management
  * (optional) Redis

This http service requires [PrinceXML](https://www.princexml.com/) to be installed and accessible to
python in order to function.

It is provided free for use (with a watermark). See [www.princexml.com](https://www.princexml.com) for details
on versions, licensing, etc.

PrinceXML Server may make use of Redis if installed and enabled in the application
settings. Redis allows the http service to be used in a multithread/multiprocess
environment.


## Install and Run

Using git clone:

```bash
$ git clone git@github.com:wildcardcorp/princexmlserver.git
$ cd princexmlserver
$ uv sync
$ uv run pserve development.ini
```

Or build and start the UBI 10 production image:

```bash
$ make build
$ make start
```

The production image runs as an unprivileged user and contains Python 3.12,
Prince 16.2, and only the locked runtime dependencies. Run the test image with
`make test`.

### PrinceXML License

If you have a license for [PrinceXML](https://www.princexml.com), you can refer to the documentation
there for how to install it onto the same system you have PrinceXML and the
PrinceXML Server installed onto.

If you are running in a containerized Linux environment (for example, using an
image based on the `Containerfile` in this project), you will generally
mount (or copy) the `license.dat` file into `/usr/local/lib/prince/license/`.


## Usage

You can start the service like:

```bash
$ uv run pserve development.ini
```

And then issue HTTP requests against the `/convert` endpoint, like so:

```bash
$ curl -H 'Content-Type: application/json' \
    -XPOST \
    -d '{"xml":"<html><body>hello</body></html>", "css":["body{background-color:lime}"], "additional_args":{"doctype":"html"}}' \
    -o ./test.pdf
    http://localhost:6543/convert
```

The `/convert` endpoint accepts a JSON document with the following possible
properties (all of which are optional, though leaving out the 'xml' value might
be fruitless):

* `xml`
  * default `""` -- the text of the document to be converted
* `css`
  * default [] -- a list of css documents (as strings) to be applied
* `additional_args`
  * default `{}` -- supported options for the service and PrinceXML: `doctype`,
    `pdf_profile`, `pdf_lang`, `pdf_title`, `pdf_subject`, `pdf_author`,
    `pdf_keywords`, `pdf_creator`, `conversion_stat_tags`, and `uuid`

Requests are validated before Prince runs. Values must use the documented JSON
types, `doctype` must be `auto`, `xml`, or `html`, and unknown fields return a
structured HTTP 400 response. Validation errors never echo document contents.

The service exposes public process liveness at `/healthz`. Authenticated
readiness at `/readyz` checks both the Prince executable and the configured
DBM or Redis backend, returning structured component latency and HTTP 503 when
a dependency is unavailable. The legacy `/ready` endpoint remains available
for compatibility.

See `example.py` for an example of how to use the service inside a
Python script that makes use of the `requests` library.


## Dependencies

Project metadata and dependency constraints live in `pyproject.toml`; exact
versions are recorded in `uv.lock`. Update and verify the lock with:

```bash
$ uv lock --upgrade
$ uv lock --check
$ uv sync --locked
```

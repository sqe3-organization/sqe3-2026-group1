"""Downloads, caches and searches GitHub's official REST API OpenAPI description.

The specification is obtained from GitHub's github/rest-api-description repository
and stored locally at OPENAPI_CACHE_FILE. Once downloaded, it can be loaded from
the cache without requiring another network request.

    python -m core.openapi_spec --update  # download the specification again
    python -m core.openapi_spec           # show information about the cached file
"""
import argparse
import json
import os
import re
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from config import settings

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_TIMEOUT_SECONDS = 120
HTTP_METHODS = ("get", "post", "patch", "put", "delete", "head", "options")
JSON_MEDIA_TYPE = "application/json"

UNDOCUMENTED = "undocumented"

_loaded = {} 
_index = {}  


class SpecNotAvailable(Exception):
    """The description is not in the cache and could not be downloaded."""

def cache_path(path=None):
    path = Path(path or settings.OPENAPI_CACHE_FILE)
    return path if path.is_absolute() else PROJECT_ROOT / path


def download_spec(url=None, destination=None):
    """Downloads the specification and validates its JSON content before replacing the cache file.
    
    The content is written to a temporary file first, preserving the existing cache
    if the download or JSON validation fails. Returns the cache file path."""
    url = url or settings.OPENAPI_SPEC_URL
    destination = cache_path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response: 
        content = response.read()
    json.loads(content) 
    handle, temporary_name = tempfile.mkstemp(dir=destination.parent, suffix=".tmp")
    with os.fdopen(handle, "wb") as temporary_file:
        temporary_file.write(content)
    os.replace(temporary_name, destination)
    _loaded.pop(str(destination), None)
    return destination


def load_spec(path=None, download_if_missing=True):
    """Returns the description as a dict (read once per process)."""
    file_path = cache_path(path)
    key = str(file_path)
    if key not in _loaded:
        if not file_path.exists():
            if not download_if_missing:
                raise SpecNotAvailable(f"{file_path} does not exist. Run: python -m core.openapi_spec --update")
            try:
                download_spec(destination=file_path)
            except OSError as error: 
                raise SpecNotAvailable(
                    f"OpenAPI description not available ({error}). "
                    "Run: python -m core.openapi_spec --update"
                ) from error
        _loaded[key] = json.loads(file_path.read_text(encoding="utf-8"))
    return _loaded[key]


def operations_count(spec):
    return sum(1 for item in spec["paths"].values() for method in item if method in HTTP_METHODS)


def _templates(spec):
    """Every path template of the description with the regular expression that matches its concrete paths."""
    key = id(spec)
    if key not in _index:
        index = []
        for template in spec["paths"]:
            pattern = re.sub(r"\\\{[^/}]+\\\}", "[^/]+", re.escape(template))
            parameters = len(re.findall(r"\{[^/}]+\}", template))
            literal_characters = len(re.sub(r"\{[^/}]+\}", "", template))
            index.append((template, re.compile(pattern + "$"), parameters, literal_characters))
        _index[key] = index
    return _index[key]


def request_path(url):
    """Path of a request URL without the query string and without the path of the base URL."""
    path = urlparse(url).path
    base_path = urlparse(settings.BASE_URL).path.rstrip("/")
    return path[len(base_path):] if base_path and path.startswith(base_path) else path


def find_path_template(spec, path):
    matches = [item for item in _templates(spec) if item[1].match(path)]
    if not matches:
        return None
    return min(matches, key=lambda item: (item[2], -item[3]))[0]


def _escape_pointer(part):
    return part.replace("~", "~0").replace("/", "~1")


def response_schema_pointer(spec, template, method, status):
    operation = spec["paths"][template].get(method.lower())
    if operation is None:
        return UNDOCUMENTED
    response = operation.get("responses", {}).get(str(status))
    if response is None:
        return UNDOCUMENTED
    parts = ["paths", template, method.lower(), "responses", str(status)]
    if "$ref" in response:  
        parts = response["$ref"].removeprefix("#/").split("/")
        node = spec
        for part in parts:
            node = node[part]
        response = node
    media = response.get("content", {}).get(JSON_MEDIA_TYPE)
    if not media or "schema" not in media:
        return None
    return "#/" + "/".join(_escape_pointer(part) for part in [*parts, "content", JSON_MEDIA_TYPE, "schema"])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Download or describe the OpenAPI description of GitHub.")
    parser.add_argument("--update", action="store_true", help="download the description again")
    arguments = parser.parse_args(argv)
    if arguments.update:
        print(f"Downloaded to {download_spec()}")
    spec = load_spec()
    print(f"File: {cache_path()}")
    print(f"OpenAPI {spec['openapi']} | version {spec['info']['version']} | "
          f"{len(spec['paths'])} paths | {operations_count(spec)} operations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

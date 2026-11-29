"""Helper functions to prepare and clean up Gists during the tests.

These functions replace the Setup and 99 - Teardown folders from Postman.
"""

from config import settings
from config.settings import Endpoints
from core import data_factory
from core.cleanup_logging import log_cleanup_result
from core.logger import get_logger

logger = get_logger(__name__)

TEST_PREFIX = "qa-pm-"
MAIN_FILE = "hello.py"
SECOND_FILE = "keep.txt"


def build_files(*names):
    return {name: {"content": data_factory.file_content()} for name in names}


def build_payload(description=None, public=False, files=None, **extra):
    """Builds the payload used to create a Gist."""
    if description is None:
        description = data_factory.gist_description("default")

    return {
        "description": description,
        "public": public,
        "files": files if files is not None else build_files(MAIN_FILE, SECOND_FILE),
        **extra,
    }


def post_gist(client, payload):
    """Sends a POST request to create a Gist."""
    return client.post(Endpoints.GISTS, json=payload)


def patch_gist(client, gist_id, payload):
    """Sends a PATCH request to update an existing Gist."""
    return client.patch(Endpoints.gist(gist_id), json=payload)


def list_gists(client, endpoint=Endpoints.GISTS, params=None):
    """Sends a GET request to list Gists."""
    return client.get(endpoint, params=params)


def create_gist(client, tc_id, files=None, public=False, **extra):
    """Creates a test Gist with two files by default.

    Having two files allows a test to delete one without leaving the Gist empty.
    """
    payload = build_payload(
        data_factory.gist_description(tc_id),
        public,
        files,
        **extra,
    )

    response = post_gist(client, payload)

    assert response.status_code == 201, (
        f"Could not create the test Gist: {response.status_code}"
    )

    created_gist = response.json()
    logger.info("Gist %s created with public=%s", created_gist["id"], public)
    return created_gist


def get_gist(client, gist_id):
    return client.get(Endpoints.gist(gist_id))


def delete_gist(client, gist_id):
    return client.delete(Endpoints.gist(gist_id))


def cleanup_gists(client, gist_ids):
    """Deletes the Gists created during a test.

    A 404 response is accepted because a test may have already deleted the Gist.
    """
    for gist_id in gist_ids:
        response = delete_gist(client, gist_id)
        log_cleanup_result(logger, f"gist {gist_id}", response)

    gist_ids.clear()


def remove_leftover_gists(client):
    """Removes test Gists left behind by a previous test run."""
    if not settings.TOKEN:
        return

    response = list_gists(client, params={"per_page": 100})

    if response.status_code != 200:
        logger.warning(
            "Could not list the gists to look for leftovers | status=%s",
            response.status_code,
        )
        return

    for gist in response.json():
        description = gist.get("description") or ""

        if description.startswith(TEST_PREFIX):
            delete_gist(client, gist["id"])
            logger.warning(
                "Leftover gist from a previous run deleted: %s",
                gist["id"],
            )

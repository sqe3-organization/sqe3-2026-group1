"""Locust scenario: the read-only requests of Labels and Milestones that the load profiles repeat."""
import os

from locust import HttpUser, LoadTestShape, between, task

from config import settings
from config.settings import Endpoints
from core import performance

PROFILE_ENVIRONMENT_VARIABLE = "PERFORMANCE_PROFILE"
LARGEST_PAGE_SIZE = 100
SMALLEST_PAGE_SIZE = 1


def build_request_headers():
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": settings.API_VERSION,
    }
    if settings.TOKEN:
        headers["Authorization"] = f"Bearer {settings.TOKEN}"
    return headers


class LabelsAndMilestonesUser(HttpUser):
    host = settings.BASE_URL
    wait_time = between(performance.MIN_SECONDS_BETWEEN_REQUESTS, performance.MAX_SECONDS_BETWEEN_REQUESTS)

    def on_start(self):
        self.client.headers.update(build_request_headers())

    @task
    def list_labels_with_largest_page(self):
        self.client.get(Endpoints.LABELS, params={"per_page": LARGEST_PAGE_SIZE}, name="LOAD_01 list labels (100)")

    @task
    def list_labels_with_smallest_page(self):
        self.client.get(Endpoints.LABELS, params={"per_page": SMALLEST_PAGE_SIZE}, name="LOAD_02 list labels (1)")

    @task
    def get_one_label(self):
        self.client.get(Endpoints.label(settings.PERFORMANCE_LABEL_NAME), name="LOAD_03 get one label")

    @task
    def list_all_milestones_with_largest_page(self):
        self.client.get(
            Endpoints.MILESTONES,
            params={"state": "all", "per_page": LARGEST_PAGE_SIZE},
            name="LOAD_04 list milestones (100)",
        )


class SelectedProfileShape(LoadTestShape):
    profile = performance.get_profile(os.getenv(PROFILE_ENVIRONMENT_VARIABLE, performance.DEFAULT_PROFILE_NAME))

    def tick(self):
        stage = performance.find_stage_running_at(self.profile, seconds_since_start=self.get_run_time())
        if stage is None:
            return None
        return stage.target_users, stage.users_started_per_second

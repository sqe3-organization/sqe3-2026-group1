# Architecture Diagrams

To better understand how the automation framework works, I created four diagrams using Mermaid. They show how the framework is organized, how a data-driven test is executed, how tests are classified and which checks should be performed before merging changes.

## 1. Layers of the Framework

This diagram shows the main layers of the framework and how they interact. It illustrates how tests use the framework components to communicate with the GitHub REST API. It also shows how configuration, logging and request handling are centralized.

```mermaid
flowchart TD
    subgraph Tests
        T["tests/AREA/test_*.py"]
        CF["conftest.py fixtures: setup and cleanup"]
    end

    subgraph Data
        DS["data/AREA/*.json datasets"]
        DL["core/dataset_loader.py"]
        DF["core/data_factory.py (Faker)"]
    end

    subgraph Framework
        HL["core/*_helpers.py: pre and postconditions"]
        AS["core/assertions.py and core/*_assertions.py"]
        SC["core/schemas.py"]
        CL["core/api_client.py: GitHubClient"]
        RM["core/request_manager.py: RequestManager (Singleton)"]
    end

    ST["config/settings.py and .env"]
    API[("GitHub REST API")]
    LG["core/logger.py: logs/test_run_*.log"]
    RP["core/log_report.py: reports/"]

    T --> CF
    T --> DL
    DL --> DS
    DL --> DF
    CF --> HL
    T --> AS
    AS --> SC
    HL --> CL
    T --> CL
    CL --> RM
    RM --> API
    RM --> LG
    LG --> RP
    ST --> CL
    ST --> RM
```

## 2. Life of One Data-Driven Test

This diagram shows the steps followed when Pytest executes a data-driven test. It includes loading the test data, preparing the request, communicating with GitHub, validating the response and cleaning up the created resources.

```mermaid
sequenceDiagram
    participant P as pytest
    participant D as dataset_loader
    participant T as test function
    participant F as fixture post_gist
    participant R as RequestManager
    participant G as GitHub API

    P->>D: Load dataset_params("gists/post_valid.json")
    D-->>P: Return test cases with IDs and markers
    P->>T: Execute the test case
    T->>D: resolve_dynamic_values(payload)
    D-->>T: Return payload with dynamic description and content
    T->>F: post_gist(payload)
    F->>R: POST /gists
    R->>G: Send request
    G-->>R: Return 201 and the created Gist
    R-->>F: Return response
    F-->>T: Return response and remember Gist ID
    T->>T: Validate status, headers, schema and response data
    T->>R: GET /gists/id
    R->>G: Send persistence request
    G-->>R: Return stored Gist
    R-->>T: Return response
    T->>T: Verify stored Gist
    P->>F: Teardown: delete remembered Gists
```

## 3. Classification of the Tests

This diagram explains how tests are automatically classified according to the rules defined in `core/classification.py`. The framework considers the test location and existing markers to assign the area, type, priority and authentication requirement.

```mermaid
flowchart TD
    A["Pytest collects the tests"] --> B{"Is the test inside an area folder?"}

    B -- No --> C["No automatic markers are added"]
    B -- Yes --> D["Add area marker and regression"]

    D --> E{"Is there an existing type marker?"}
    E -- No --> F["Add happy_path"]
    E -- Yes --> G["Keep existing type"]

    F --> H{"Is there an existing priority marker?"}
    G --> H

    H -- Yes --> I["Keep existing priority"]
    H -- No --> J{"Is it a smoke or authentication test?"}

    J -- Yes --> K["Assign p1"]
    J -- No --> L{"Is it a boundary test?"}

    L -- Yes --> M["Assign p3"]
    L -- No --> N["Assign p2"]

    I --> O{"Does the test require authentication?"}
    K --> O
    M --> O
    N --> O

    O -- Yes --> P["Add requires_token"]
    O -- No --> Q["Do not add requires_token"]

    P --> R["Select tests using pytest -m"]
    Q --> R
    C --> R
```

## 4. Quality Gates Before a Merge

This diagram represents the sequence of quality checks proposed for the continuous integration process. These checks include linting, unit tests, smoke tests, regression tests and the generation of the execution report.

```mermaid
flowchart LR
    L["ruff check ."] --> U["pytest tests/core with coverage"]
    U --> S["pytest -m smoke"]
    S --> R["pytest -m regression"]
    R --> RP["python -m core.log_report"]
```
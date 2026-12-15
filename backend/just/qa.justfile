set working-directory := ".."

default:
    @just --list qa

# Run the test suite
test:
    uv run pytest -v

# Lint the codebase
lint:
    uv run ruff check .

# Deep-lint the application and test code with pylint
pylint:
    uv run pylint src tests

# Format the codebase
format:
    uv run ruff check --fix .
    uv run ruff format .

# Lint Dockerfiles
docker:
    docker run --rm -v "{{invocation_directory()}}:/work" -w /work hadolint/hadolint hadolint docker/Dockerfile.dev docker/Dockerfile

# Run Bruno API smoke collection (requires Bruno CLI: bru)
bruno:
    cd collections/rag-pipeline && bru run --env local

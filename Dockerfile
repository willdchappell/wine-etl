# =============================================================================
# Dockerfile for the wine ETL pipeline
# Fill in one instruction under each numbered comment. Keep the comments:
# they help explain the file to the grader.
# =============================================================================

# 1. BASE IMAGE
#    Use FROM with the slim Python image. It MUST be 3.13 (not 3.12),
#    because pyproject.toml says requires-python = ">=3.13".
#    Hint: python:3.13-slim
FROM python:3.13-slim

# 2. INSTALL uv
#    Copy the uv binary out of its official image instead of pip-installing it.
#    Hint: COPY --from=<uv image>:latest /uv /usr/local/bin/uv
#    (the uv image is ghcr.io/astral-sh/uv)
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /bin/uv


# 3. WORKING DIRECTORY
#    Set WORKDIR to /app. Everything below happens inside /app, and the
#    pipeline's relative paths become /app/data and /app/output.
#    Those must match the -v mount in your docker run command.
WORKDIR /app

# 4. COPY THE DEPENDENCY FILES ONLY (for layer caching)
#    COPY pyproject.toml, uv.lock and README.md into the current folder (./).
#    README.md is required: pyproject.toml has readme = "README.md", and the
#    build fails if it's missing.
#    These files go first because they rarely change, so Docker can reuse the
#    slow install layer below when you only edit .py files.
COPY pyproject.toml uv.lock README.md ./


# 5. INSTALL DEPENDENCIES (not your project yet)
#    RUN uv sync, using two flags:
#      --locked              -> use the exact versions from uv.lock, and fail
#                               if the lock file is out of date
#      --no-install-project  -> install pandas/pymongo/pytest, but not your code
#    Note: pytest must be in uv.lock first. On your Mac, run: uv add --dev pytest
RUN uv sync --locked --no-install-project


# 6. COPY YOUR CODE, TESTS AND SAMPLE DATA
#    Write three COPY lines: src/ -> src/, tests/ -> tests/, data/ -> data/
#    The data has to be inside the image so it runs from GHCR or EC2
#    without the repo.
#    Do NOT use "COPY . ." unless .dockerignore excludes .env (it does now).
#    Otherwise your MongoDB password ends up in a public image.
COPY src/ ./src/
COPY tests/ ./tests/
COPY data/ ./data/


# 7. INSTALL YOUR PROJECT
#    RUN uv sync --locked a second time (without --no-install-project).
#    This installs the data_project_1 package and the data-project-1 command.
RUN uv sync --locked

# 8. PUT THE VIRTUAL ENV ON THE PATH
#    uv creates the venv at /app/.venv. Add its bin folder to the front of PATH
#    with ENV so that "data-project-1" and "pytest" work as plain commands.
#    Hint: ENV PATH="/app/.venv/bin:$PATH"
ENV PATH=/app/.venv/bin:${PATH}


# 9. CREATE THE OUTPUT FOLDER
#    RUN mkdir -p output
#    (Your -v "$(pwd)/output:/app/output" mount covers this folder at runtime.)
RUN mkdir -p output

# 10. DEFAULT COMMAND
#     Use CMD in exec form (a JSON list) to run the pipeline:
#       CMD ["data-project-1"]
#     "docker run wine-etl pytest -v" replaces this command to run the tests.
CMD ["data-project-1"]

# -----------------------------------------------------------------------------
# Commands to check it works (and copy into the README):
#   docker build -t wine-etl .
#   docker run --rm -v "$(pwd)/output:/app/output" wine-etl
#   docker run --rm wine-etl pytest -v
#   docker run --rm --env-file .env -v "$(pwd)/output:/app/output" wine-etl
# For GHCR/EC2 on an M-series Mac, add --platform linux/amd64 to the build.
# Watch out: Docker's --env-file does NOT strip quotes, so in .env write
# MONGODB_DB=bookstore, not MONGODB_DB="bookstore".
# -----------------------------------------------------------------------------

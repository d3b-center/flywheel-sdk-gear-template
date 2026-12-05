# Match the Python version the wrapped tool pins (.python-version or pyproject.toml). Pin the image by digest for
# reproducible builds, and add --platform=linux/amd64 when building on Apple Silicon.
# flywheel-sdk 23.0.0 needs Python >= 3.10.
FROM python:3.12-slim-bookworm

ENV FLYWHEEL="/flywheel/v0"
WORKDIR ${FLYWHEEL}

# The wrapped tool's pins first, then the gear's. A conflict shows up in `pip check`: resolve it on the gear's side.
COPY requirements_tool.txt requirements_main.txt $FLYWHEEL/
RUN pip install --no-cache-dir -r $FLYWHEEL/requirements_tool.txt
RUN pip install --no-cache-dir -r $FLYWHEEL/requirements_main.txt
RUN pip check

COPY run.py manifest.json $FLYWHEEL/
COPY gear_functions ${FLYWHEEL}/gear_functions

# Configure entrypoint
RUN chmod a+x $FLYWHEEL/run.py
ENTRYPOINT ["python","/flywheel/v0/run.py"]

#!/usr/bin/env bash
# Reproduce a failed job locally. Run the steps one at a time.
# Docs: https://docs.flywheel.io/Developer_Guides/gear/building_tutorial/dev_gear_building_tutorial_part_7_running_gear_locally

## Login to Flywheel
# flyw auth login

## Pull a job this gear already ran on the Flywheel instance: creates a directory holding the job's
## config.json, input/, manifest.json, output/ and work/
# flyw job pull <job-id such as 693ca03023c3db7cbcb70931>

## cd into the new directory, then add the api-key input if the failure involves Flywheel (pulled jobs do not carry it)
# flyw gear config --input api-key=$FW_API_KEY

## Run the gear locally, as the job ran it
# flyw gear run .

## Or open a shell in the container to debug interactively; arguments after -- go to docker
# flyw gear run . -- --interactive --tty --entrypoint=/bin/bash
## Without flyw:
# docker run -it --rm --entrypoint='' chop.flywheel.io/d3b-tool-purpose:0.0.0 bash

## Inside the container an IDE such as Visual Studio Code can attach to view files and run commands.
## Edits made in the container are lost: copy every fix back into this repository.
## To put files into a running container: docker cp config.json <container_id>:/flywheel/v0/config.json
## (find <container_id> with `docker container ls` in another terminal)

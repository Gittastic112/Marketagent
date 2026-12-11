FROM market-intelligence-review-backend@sha256:16c87fd6d06e8131a47fbf113f0bfac45e392f04115d414206e477ac122f9121
USER root
# Replace the parent application's source tree so a deleted module cannot survive the overlay.
RUN rm -rf /workspace/backend/app /workspace/backend/alembic /workspace/backend/scripts /workspace/scripts
COPY --chown=appuser:appuser src/ /workspace/
COPY manifest.sha256 /opt/marketagent/backend-source.sha256
ARG SOURCE_SHA256
ARG RECIPE_SHA256
LABEL org.marketagent.release.inputs.sha256=${SOURCE_SHA256} \
      org.marketagent.release.recipe.sha256=${RECIPE_SHA256} \
      org.marketagent.runtime.parent="sha256:16c87fd6d06e8131a47fbf113f0bfac45e392f04115d414206e477ac122f9121"
USER appuser
RUN cd /workspace && sha256sum --quiet -c /opt/marketagent/backend-source.sha256 && python -m pip check

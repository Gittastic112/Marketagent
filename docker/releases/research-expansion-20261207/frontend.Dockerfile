FROM ma-m06-ui-check@sha256:57d4fc8c78c7d7ce284008b4d3547deee7b44d6247bd175105ca36503a763c56 AS build
WORKDIR /app
# This reviewed builder contains exactly the dependency tree and its two npm manifests.
COPY src/ /app/
COPY manifest.sha256 /opt/frontend-source.sha256
ENV NEXT_TELEMETRY_DISABLED=1
ARG SOURCE_SHA256
RUN sha256sum --quiet -c /opt/frontend-source.sha256 && npm run build
RUN cd /app/.next/standalone && find . -type f -print0 | sort -z | xargs -0 sha256sum > /opt/standalone.sha256
RUN cd /app/.next/static && find . -type f -print0 | sort -z | xargs -0 sha256sum > /opt/static.sha256
RUN cd /app/public && find . -type f -print0 | sort -z | xargs -0 sha256sum > /opt/public.sha256
FROM market-intelligence-review-frontend@sha256:a0e33a948c21421e37a3d817be7555a566361f32556e034ecd3fe37ae976d319
USER root
RUN rm -rf /app && mkdir /app
WORKDIR /app
COPY --from=build --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=build --chown=nextjs:nodejs /app/.next/static ./.next/static
COPY --from=build --chown=nextjs:nodejs /app/public ./public
COPY --from=build /opt/standalone.sha256 /opt/static.sha256 /opt/public.sha256 /opt/frontend-source.sha256 /opt/marketagent/
ARG SOURCE_SHA256
ARG RECIPE_SHA256
LABEL org.marketagent.release.inputs.sha256=${SOURCE_SHA256} \
      org.marketagent.release.recipe.sha256=${RECIPE_SHA256} \
      org.marketagent.runtime.parent="sha256:a0e33a948c21421e37a3d817be7555a566361f32556e034ecd3fe37ae976d319" \
      org.marketagent.builder.parent="sha256:57d4fc8c78c7d7ce284008b4d3547deee7b44d6247bd175105ca36503a763c56"
USER nextjs

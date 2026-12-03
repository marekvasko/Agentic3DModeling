# Headless OrcaSlicer for printability checks (tools/slice_check.py, docs/slicer.md).
# The slicer lives only in this image: nothing is installed on the host or in the
# model registry. Build:  docker build -t agentic3d/orca-slicer:2.5.3 slicer/
ARG ORCA_VERSION=2.5.3

# The release ships its printer profiles compiled (.opc), but the CLI resolves a
# preset's "inherits" from plain JSON files under <datadir>/system/. Take the JSON
# profiles of the same tag from the source tree.
FROM alpine/git:v2.47.2 AS profiles
ARG ORCA_VERSION
RUN git clone --depth 1 --branch "v${ORCA_VERSION}" --filter=blob:none --sparse \
        https://github.com/OrcaSlicer/OrcaSlicer.git /src \
    && cd /src && git sparse-checkout set --no-cone \
        /resources/profiles/Creality.json /resources/profiles/Creality/ \
        /resources/profiles/OrcaFilamentLibrary.json /resources/profiles/OrcaFilamentLibrary/ \
        /resources/profiles/blacklist.json \
    && mkdir -p /system && cp -r /src/resources/profiles/. /system/ \
    && find /system -type f ! -name '*.json' -delete

FROM ubuntu:24.04
ARG ORCA_VERSION
ARG ORCA_SHA256=9f267beb0d6264d0326c888616d2a5a81461acb847de1c44a5a3178b3049b89a

ENV DEBIAN_FRONTEND=noninteractive
# GTK/WebKit/GL runtime the AppImage links against (the CLI slices without a display,
# but the binary still loads these libraries).
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates wget python3 \
        libgtk-3-0t64 libwebkit2gtk-4.1-0 libegl1 libgl1 libglu1-mesa libosmesa6 \
        libgstreamer1.0-0 libgstreamer-plugins-base1.0-0 libsecret-1-0 \
        libsm6 libice6 libfuse2t64 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Containers have no FUSE: extract the AppImage instead of mounting it.
RUN wget -q -O /tmp/orca.AppImage \
        "https://github.com/OrcaSlicer/OrcaSlicer/releases/download/v${ORCA_VERSION}/OrcaSlicer_Linux_AppImage_Ubuntu2404_V${ORCA_VERSION}.AppImage" \
    && echo "${ORCA_SHA256}  /tmp/orca.AppImage" | sha256sum -c - \
    && cd /opt && chmod +x /tmp/orca.AppImage && /tmp/orca.AppImage --appimage-extract >/dev/null \
    && mv /opt/squashfs-root /opt/orca && chmod -R a+rX /opt/orca && rm /tmp/orca.AppImage

# Data dir with the JSON system profiles; writable because Orca writes logs/caches there.
COPY --from=profiles /system /opt/orca-data/system
RUN chmod -R a+rwX /opt/orca-data

# Flattens the profiles' "inherits" chains, then runs Orca (see orca_cli.py).
COPY orca_cli.py /opt/orca-cli/orca_cli.py

ENV LANG=C.UTF-8 HOME=/tmp
WORKDIR /work
ENTRYPOINT ["python3", "/opt/orca-cli/orca_cli.py"]
CMD ["--help"]

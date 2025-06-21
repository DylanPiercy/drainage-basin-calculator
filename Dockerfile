# Base image: Fedora (stable and matches your local)
FROM fedora:40 AS builder

# Install build tools and TauDEM dependencies
RUN dnf -y groupinstall "Development Tools" && \
    dnf -y install \
      openmpi openmpi-devel \
      cmake make \
      gcc-c++ git \
      gdal gdal-devel gdal-libs \
      python3 python3-gdal python3-numpy python3-rasterio python3-geopandas python3-matplotlib && \
    dnf clean all

# Set OpenMPI PATH
ENV PATH=/usr/lib64/openmpi/bin:$PATH
ENV LD_LIBRARY_PATH=/usr/lib64/openmpi/lib

# Copy TauDEM source into image
ARG TAUDEM_DIR=TauDEM
COPY ${TAUDEM_DIR} /opt/TauDEM

# Build TauDEM, only need pitremove
WORKDIR /opt/TauDEM/src
RUN mkdir build \
 && cd build \
 && cmake -DMPI_C_COMPILER=/usr/lib64/openmpi/bin/mpicc \
          -DMPI_CXX_COMPILER=/usr/lib64/openmpi/bin/mpicxx .. \
 && make pitremove -j$(nproc) \
 && make install \
 && mkdir -p /opt/TauDEM/bin \
 && cp /usr/local/taudem/pitremove /opt/TauDEM/bin/PitRemove

# Final image
FROM fedora:40

# Install runtime deps
RUN dnf -y install \
      gdal \
      python3 \
      openmpi \
    && dnf clean all

# Copy PitRemove-backed TauDEM tree
ARG TAUDEM_DIR=TauDEM
COPY --from=builder /opt/TauDEM /workspace/${TAUDEM_DIR}

# Copy your calculator scripts
ARG CALC_DIR=drainage-basin-calculator
COPY ${CALC_DIR} /workspace/${CALC_DIR}
RUN chmod +x /workspace/${CALC_DIR}/run-pitremove.sh

# Set working directory to your project folder
WORKDIR /workspace/${CALC_DIR}

ENTRYPOINT ["bash", "run-pitremove.sh"]

# Default command: bash shell (interactive)
#CMD ["/bin/bash"]

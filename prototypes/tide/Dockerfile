FROM python:3.12-slim

# System deps for netCDF4 / h5py C bindings
RUN apt-get update && \
    apt-get install -y --no-install-recommends libhdf5-dev libnetcdf-dev && \
    rm -rf /var/lib/apt/lists/*

# Python deps — only what's needed for extraction + prediction
RUN pip install --no-cache-dir \
    pyTMD>=3.0.4 \
    h5py>=3.16.0 \
    netCDF4>=1.7.4 \
    numpy \
    xarray

WORKDIR /work

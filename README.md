# 🗺️ Drainage Basin Calculator

> **A comprehensive tool for calculating and analysing drainage basins using geospatial data processing.**

The Drainage Basin Calculator is a Python application developed as part of an MSc Software Engineering dissertation at the University of St Andrews. It implements the D8 and D-Infinity flow algorithms, calculates flow accumulation, delineates drainage basins and generates interactive maps.

**Version 1.0.0** was the final submission for the MSc disertation. 

**Version 2.0.0** migrates DBC from NASA SRTM3 (90 m) to Copernicus GLO-30 (approximately 30 m), introduces Water Body Masks (WBMs), regional Virtual Rasters (VRTs), and a TOML-based configuration model. The D8 and D-Infinity drainage algorithms remain available.

---

## 📋 Table of Contents

- [🗺️ Drainage Basin Calculator](#️-drainage-basin-calculator)
  - [📋 Table of Contents](#-table-of-contents)
  - [Project Setup](#project-setup)
    - [Prerequisites](#prerequisites)
    - [Install Dependencies](#install-dependencies)
    - [Configuration](#configuration)
    - [Copernicus GLO-30 Dataset](#copernicus-glo-30-dataset)
    - [Download Water Body Masks](#download-water-body-masks)
    - [Link Local Datasets](#link-local-datasets)
  - [Running Drainage Basin Calculator](#running-drainage-basin-calculator)
    - [Viewing Generated Maps](#viewing-generated-maps)
    - [Processing and Limitations](#processing-and-limitations)
  - [Commit Message Conventions](#commit-message-conventions)
  - [Format](#format)
  - [Commit Types](#commit-types)

---


## Project Setup

### Prerequisites

- **Python 3.15**
- **uv** installed ([installation instructions](https://docs.astral.sh/uv/getting-started/installation/))
- **Internet connection** for downloading dependencies, datasets and online map tiles
- **Copernicus GLO-30 DEM and Water Body Mask datasets** (download instructions provided below).
- **AWS CLI**
- **Sufficient RAM and disk space**
- **C++17 compiler, CMake, GDAL development libraries and Open MPI** for building RichDEM

RichDEM is included as a Git submodule. QGIS and GDAL command-line tools are optional for inspecting rasters.

---

### Install Dependencies

From the project directory, run:

```bash
uv sync
```

uv creates and manages the `.venv` environment and installs the dependencies declared in `pyproject.toml`, including the development dependencies.

Initialise the pinned RichDEM submodule and build the native executables:

```bash
git submodule update --init --recursive

cmake -S external/richdem -B external/richdem/build \
    -DCMAKE_BUILD_TYPE=Release -DWITH_TESTS=OFF

cmake --build external/richdem/build \
    --target parallel_pf.exe rd_resolve_flats.exe rd_condition_dem.exe -j 6
```

The conditioning executable coordinates the depression filler and flat resolver. All three executables must be built.
No DBC-specific C++ wrapper or separate compilation command is required.

---

### Configuration

Copy the example configuration file and rename it to `config.toml`:

```bash
cp config.example.toml config.toml
```

Edit `config.toml` to define your own dataset and output paths:

```toml
[paths]
dem_dataset_dir = "/path/to/data_drive/COP30_hh"
wbm_dataset_dir = "/path/to/data_drive/COP30_wbm"
dem_dir = "data/dems"
wbm_dir = "data/wbms"
processing_dir = "/path/to/data_drive/dbc"
# richdem_scratch_dir = "/path/to/fast_ssd/dbc-richdem"
output_dir = "outputs"
```

The original DEM and WBM files can reside on a separate drive. The processing directory stores the stitched and filled DEMs, while the output directory stores the flow GeoTIFFs, basin GeoJSON files and HTML maps.

Optionally set `richdem_scratch_dir` to a fast SSD with enough free space. With `flat_resolver = "richdem"`, temporary filled tiles, the temporary VRT and disk-backed flat-resolution arrays are stored there; the final filled DEM stays in the processing directory. When omitted, scratch files remain beside the staged filled DEM. The original DBC flat resolver is unaffected. A per-run scratch directory is removed when the conditioning call exits normally or raises an exception; an abrupt system or process termination may leave temporary files.

Relative paths are resolved relative to the TOML file. Settings are validated using Pydantic. The map dimension setting limits the size of displayed raster previews without changing the analytical data.

To enable RichDEM's disk-backed conditioning pipeline, set the following in the existing `[processing]` section of `config.toml`:

```toml
flat_resolver = "richdem"
```

The default, `"dbc"`, retains the original DBC disk-backed flat resolver. The `"richdem"` option runs depression filling and disk-backed flat resolution through one native command.
Reprocess from the VRT when switching resolvers to avoid reusing an older filled DEM.

> **💡 Note:** Do not commit your local `config.toml`, credentials or machine-specific symbolic links. The configuration example uses generic paths.

---

### Copernicus GLO-30 Dataset

Version 2 uses Copernicus GLO-30 elevation data (approximately 30m x 30m) and its Water Body Masks. The elevation model is a digital surface model (DSM).

- [Copernicus DEM collection](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)
- [Copernicus Data Space Browser](https://browser.dataspace.copernicus.eu/)

Register for a Copernicus Data Space Ecosystem account and obtain the relevant Copernicus Contributing Missions (CCM) access. Select GLO-30 DGED GeoTIFF products for the desired region, preferably matching the `2024_1` WBM release. Extract the elevation TIFFs from their `DEM/` folders into the configured `dem_dataset_dir`.

The supplied VRTs expect a flat directory containing files named, for example, `Copernicus_DSM_10_N37_00_E051_00_DEM.tif`. Compatible files already downloaded can be reused. A dedicated DEM downloader is planned in future v2.x.0 version.

The [AWS public GLO-30 dataset](https://registry.opendata.aws/copernicus-dem/) is also available, but uses a different COG distribution. Verify file names and raster grids against the provided VRTs before using it.

The following pre-configured regional datasets are available:

| Dataset | Region Key |
|---------|------------|
| São Tomé and Príncipe | `sao_tome_and_principe` |
| Puerto Rico | `puerto_rico` |
| Colorado, USA | `colorado` |
| Madagascar | `madagascar` |
| United Kingdom and Ireland | `uk_ireland` |
| Philippines | `philippines` |
| Indonesian Papua and Papua New Guinea | `papua_new_guinea` |
| Australia | `australia` |
| Global | `global` |

Regional VRTs are defined using geographic polygon cutlines. Global VRTs are included, but global drainage basin processing is not yet supported.

---

### Download Water Body Masks

Water Body Masks are used to identify ocean cells without removing valid land at or below sea level.

Once you have obtained the relevant CCM access, generate S3 credentials as described in the [Copernicus S3 documentation](https://documentation.dataspace.copernicus.eu/APIs/S3.html).

Configure the local AWS profile:

```bash
aws configure --profile copernicus
```

Use your Copernicus S3 access key and secret key, `default` as the region and `text` as the output format. Do not add credentials to the project.

From the repository root, run the WBM downloader. Compatible DEM tiles must already be available in the configured DEM directory.

```bash
# Download the masks for a selected region
uv run scripts/download_cop30_wbm.py --region sao_tome_and_principe

# Alternatively, download the global masks
uv run scripts/download_cop30_wbm.py

# Display available options
uv run scripts/download_cop30_wbm.py --help
```

The downloader uses the `2024_1` WBM manifest in `data/wbms/cop30_wbm_2024_1.csv`, with 26,475 masks (approximately 8.91 GB globally). It supports regional downloads, storage checks and resuming incomplete downloads.

---

### Link Local Datasets - Storing Datasetss On Separate Drives

The VRTs are stored in the repository and reference local GeoTIFFs through symbolic links. With the default VRT directories, create the following links from the repository root, replacing the example paths with your own:

```bash
ln -s /path/to/data_drive/COP30_hh data/dems/COP30_hh
ln -s /path/to/data_drive/COP30_wbm data/wbms/COP30_wbm
```

If the links already exist, check their targets before changing them. Both global VRTs must remain in their respective directories, as the regional VRTs reference them.

The original GeoTIFFs are not copied into the repository. Ensure the files needed for the selected region are present locally.

Further information can be found in [DEM VRTs](data/dems/README.md) and [WBM VRTs](data/wbms/README.md).

---

## Running Drainage Basin Calculator

Once you have completed the setup process, you can run the drainage basin calculator:

```bash
# Navigate to the project directory
cd drainage-basin-calculator

# Run the application
uv run dbc

# Run tests
uv run pytest
```


Select a regional dataset and either the D8 or D-Infinity algorithm. If a previously processed DEM is available, you can choose whether to reuse it or reprocess from the VRT.

For the initial run, São Tomé and Príncipe is recommended.

### Viewing Generated Maps

The generated HTML maps are stored in `outputs/maps` by default. To view them through a local web server:

```bash
uv run python -m http.server 8000 --bind 127.0.0.1 --directory outputs/maps
```

Open <http://localhost:8000> and select the generated map. Press `Ctrl+C` to stop the server.

Opening HTML files directly may cause OpenStreetMap to reject tile requests. A local server resolved this issue during testing. The blank basemap is also available through the map layer control. Use online tiles in accordance with the [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/).

### Processing and Limitations

Version 2 follows the processing order below:

1. Stitch the regional DEM using its VRT.
2. Apply the ocean mask to the stitched DEM in place, preserving zero and negative land elevations.
3. Fill depressions using RichDEM Parallel Priority-Flood, resolve flats using the configured resolver and save a separate filled DEM.
4. Calculate flow direction and accumulation using D8 or D-Infinity.
5. Delineate and polygonise drainage basins.
6. Generate the interactive map.

The original DEMs and WBMs are not modified. Previously stitched and filled DEMs can be reused. Basin and land area calculations account for the physical variation in pixel dimensions with latitude.

> **💡 Note:** COP30 regions can require substantially more RAM and disk space than the legacy dataset. The D8 workflow completed successfully for São Tomé and Príncipe in 23.21 seconds on a desktop with 32 GB RAM, detecting 66 basins. On the same machine, legacy WhiteboxTools depression filling for UK and Ireland failed due to insufficient RAM. The compressed stitched file size is not indicative of peak processing memory.

RichDEM performs depression filling in tiles. The disk-backed flat resolver uses 64-bit indexing, reconciles connected flats across tile boundaries and computes global drainage gradients. In the combined workflow, a temporary VRT references the filled tiles instead of creating a second stitched intermediate DEM. MPI processing is limited to ranks on a single Linux machine.

Allow substantial scratch space on the configured scratch drive (or processing drive when omitted): a conservative preflight estimate is 80 bytes per raster cell plus 256 MiB for combined conditioning (and space for the final output). Disk-backed arrays reduce explicit in-memory allocations but the operating system still caches file pages, and the parallel depression filler has its own memory requirements. Increase workers only after verifying resource usage. The new workflow has been tested on synthetic cross-tile rasters; UK, Australia and global processing performance has not yet been established.

Further memory optimisation, larger-scale and global processing, refinements to D-Infinity angle calculations and weighting, and WBM-based outlet verification remain areas for future work.

The current regional cutlines can truncate cross-border catchments. Statistics are taken from the processed DEM and are not independently validated survey measurements.

Data sources: [Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM), [Natural Earth](https://www.naturalearthdata.com/) (regional boundaries), and [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (basemap). Refer to the applicable dataset licensing and attribution requirements when distributing data or derived products.

---

## Commit Message Conventions

To keep commit history clean, meaningful, and consistent, commit messages follow this convention.

## Format

`type <scope>: message`

- `type`: Describes the kind of change being made.
- `scope` (optional): Describes the area of the codebase affected.
- `message`: A brief summary of the change.

## Commit Types

| Type       | Description                                                                 |
|------------|-----------------------------------------------------------------------------|
| `build`    | Changes that affect the **build** or external dependencies.                 |
| `docs`     | Changes to **documentation** and **comments**.                              |
| `feat`     | Introduces or changes a **feature** of the project.                         |
| `fix`      | Fixes a **bug** or unintended behavior.                                     |
| `git`      | Changes to **Git settings**.                                                |
| `merge`    | Merge of git branches.                                                      |
| `perf`     | Improves **performance** of the codebase.                                   |
| `refactor` | **Code restructuring** without changing behavior or adding features.        |
| `revert`   | Reverts a previous commit.                                                  |
| `style`    | Changes that **don’t affect logic**, like formatting or spacing.            |
| `struct`   | Changes to **project structure** (e.g., file reorganisation).               |
| `test`     | Adds or updates codebase **tests**.                                         |
| `temp`     | A **temporary** change to the code.                                         |

---

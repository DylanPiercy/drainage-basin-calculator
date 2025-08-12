# 🗺️ Drainage Basin Calculator

> **A comprehensive tool for calculating and analysing drainage basins using geospatial data processing.**

---

## 📋 Table of Contents

- [🗺️ Drainage Basin Calculator](#️-drainage-basin-calculator)
  - [📋 Table of Contents](#-table-of-contents)
  - [Pre-Computed Maps on the Teaching Server](#pre-computed-maps-on-the-teaching-server)
    - [Pre-Computed Maps Statistics](#pre-computed-maps-statistics)
  - [Project Setup](#project-setup)
    - [Prerequisites](#prerequisites)
    - [Setup Virtual Environment](#setup-virtual-environment)
      - [Step 1: Create the virtual environment](#step-1-create-the-virtual-environment)
      - [Step 2: Activate the virtual environment](#step-2-activate-the-virtual-environment)
      - [Step 3: Install dependencies](#step-3-install-dependencies)
    - [Sign Up to NASA Earthdata Search](#sign-up-to-nasa-earthdata-search)
    - [GDAL \& Unzip Library Install](#gdal--unzip-library-install)
      - [🪟 Windows GDAL and Unzip Install](#-windows-gdal-and-unzip-install)
      - [🐧 Linux GDAL \& Unzip Install](#-linux-gdal--unzip-install)
        - [Debian-based Distributions (Ubuntu, Debian, etc.)](#debian-based-distributions-ubuntu-debian-etc)
        - [RPM-based Distributions (Fedora, CentOS, RHEL, etc.)](#rpm-based-distributions-fedora-centos-rhel-etc)
    - [Script Configuration](#script-configuration)
      - [🪟 Windows (WSL: Ubuntu) \&](#-windows-wsl-ubuntu-)
      - [🐧 Linux](#-linux)
    - [Using a Custom Dataset](#using-a-custom-dataset)
  - [Running Drainage Basin Calculator](#running-drainage-basin-calculator)
  - [Commit Message Conventions](#commit-message-conventions)
  - [Format](#format)
  - [Commit Types](#commit-types)

---

## Pre-Computed Maps on the Teaching Server

The teaching server contains 

If connected to University of St Andrews Eduroam WiFi the teaching server can be accessed [here](https://dp218.teaching.cs.st-andrews.ac.uk/)

> <https://dp218.teaching.cs.st-andrews.ac.uk/>

### Pre-Computed Maps Statistics

This section notes the statistics for executions of each of the datasets available on the teaching server.\
It lists the execution times for each flow algorithm and data processing order.\
The run time does not include the download time.\
All execution times are in seconds.  \
All maps were computed with an outlet threshold of 300 cells.\
São Tomé and Príncipe, Puerto Rico, and Colorado USA, were computed with an ocean outlet of 300 cells.\
All other maps were computed with an ocean outlet of 3500 cells.

For D-Infinity:\
Max Accumulation is rounded to 2 Decimal Places.  

N/A Description:\
For maps Madagascar, and UK and Ireland, due to hardware failure, delineation and mapping execution times were not computed.\
The total execution time for these two maps is the value of previous executions where only the total execution time was recorded.\
As such N/A values were used to reflect missing values.

These statistics are from executions from a Desktop PC running Windows 11. Below are the PC specs:

- **CPU: AMD Ryzen 5 7600X 6-Core Processor**
- **RAM: 32GB 6000MHz CL60 Corsair Vengeance**
- **SSD: Samsung 980 PRO 1TB**



**D8 Algorithm Execution Statistics**

>**Filled then Stitched: Execution Times Table**


| Dataset               | DEM Filling | DEM Stitching | D8 Algorithm | Delineation | Mapping | Total   |
|-----------------------|-------------|---------------|--------------|-------------|---------|---------|
| São Tomé and Príncipe | 0.39        | 0.13          | 3.51         | 4.50        | 2.05    | 11.74   |
| Puerto Rico           | 2.64        | 0.23          | 5.42         | 8.31        | 5.29    | 22.71   |
| Colorado, USA         | 7.29        | 0.88          | 69.44        | 39.42       | 122.78  | 241.10  |
| Madagascar            | 30.21       | 3.01          | 149.13       | 491.14      | 212.64  | 887.78  |
| UK and Ireland        | 71.51       | 3.39          | 140.11       | 1440.56     | 205.74  | 1865.08 |


>**Filled then Stitched: Features Table**

| Dataset               | Land Cells  | Land Area   | Self-Receivers | Max Accumulation | Outlets/Basins | Endorheic Outlets/Basins |
|-----------------------|-------------|-------------|----------------|------------------|----------------|--------------------------|
| São Tomé and Príncipe | 118,433     | 959.31      | 976            | 12,401           | 66             | 0                        |
| Puerto Rico           | 1,173,404   | 9504.57     | 6955           | 92,348           | 204            | 7                        |
| Colorado, USA         | 40,333,201  | 326,698.93  | 354            | 9,111,351        | 93             | 93                       |
| Madagascar            | 73,381,517  | 594,390.29  | 36,157         | 5,775,873        | 1676           | 379                      |
| UK and Ireland        | 62,033,535  | 502,471.63  | 152,319        | 1,607,266        | 5176           | 331                      |


---


>**Stitched then Filled: Execution Times Table**

| Dataset               | DEM Stitching | DEM Filling | D8 Algorithm | Delineation | Mapping | Total   |
|-----------------------|---------------|-------------|--------------|-------------|---------|---------|
| São Tomé and Príncipe | 0.09          | 0.22        | 3.23         | 4.66        | 2.05    | 11.06   |
| Puerto Rico           | 0.09          | 9.71        | 5.43         | 8.16        | 5.25    | 29.45   |
| Colorado, USA         | 0.27          | 5.16        | 68.76        | 5.01        | 120.29  | 200.47  |
| Madagascar            | 1.84          | 1107.98     | 153.25       | 393.88      | 212.94  | 1871.95 |
| UK and Ireland        | 1.65          | 3767.73     | 140.78       | 1321.56     | 216.53  | 5450.25 |


>**Stitched then Filled: Features Table**

| Dataset               | Land Cells  | Land Area   | Self-Receivers | Max Accumulation | Outlets/Basins | Endorheic Outlets/Basins |
|-----------------------|-------------|-------------|----------------|------------------|----------------|--------------------------|
| São Tomé and Príncipe | 118,433     | 959.31      | 976            | 12,401           | 66             | 0                        |
| Puerto Rico           | 1,173,404   | 9504.57     | 6885           | 112,568          | 195            | 0                        |
| Colorado, USA         | 40,333,201  | 326,698.93  | 0              | 9,525,923        | 0              | 0                        |
| Madagascar            | 73,381,125  | 594,387.11  | 34,445         | 7,137,364        | 1300           | 0                        |
| UK and Ireland        | 62,022,328  | 502,380.86  | 152,112        | 2,445,054,266    | 4901           | 0                        |


---

**D-Infinity Algorithm Execution Statistics**

>**Filled then Stitched: Execution Times Table**

| Dataset               | DEM Filling | DEM Stitching | D-Infinity Algorithm | Delineation | Mapping | Total    |
|-----------------------|-------------|---------------|----------------------|-------------|---------|----------|
| São Tomé and Príncipe | 0.39        | 0.13          | 5.91                 | 5.14        | 2.03    | 14.43    |
| Puerto Rico           | 2.64        | 0.23          | 9.56                 | 11.90       | 5.24    | 30.40    |
| Colorado, USA         | 7.29        | 0.88          | 146.19               | 98.70       | 127.73  | 381.77   |
| Madagascar            | 30.21       | 3.01          | 271.76               | N/A         | N/A     | ~1190.00 |
| UK and Ireland        | 71.51       | 3.39          | 242.46               | N/A         | N/A     | ~2400.00 |


>**Filled then Stitched: Features Table**

| Dataset               | Land Cells | Land Area  | Self-Receivers | Max Accumulation | Outlets/Basins | Endorheic Outlets/Basins |
|-----------------------|------------|------------|----------------|------------------|----------------|--------------------------|
| São Tomé and Príncipe | 118,433    | 959.31     | 976            | 12,614.54        | 47             | 0                        |
| Puerto Rico           | 1,173,404  | 9504.57    | 6943           | 92,501.77        | 176            | 8                        |
| Colorado, USA         | 40,333,201 | 326,698.93 | 247            | 9,126,436.69     | 415            | 415                      |
| Madagascar            | 73,381,517 | 594,390.29 | 35,703         | 5,611,384.53     | 1482           | 345                      |
| UK and Ireland        | 62,033,535 | 502,471.63 | 151,736        | 1,607,643.54     | 4394           | 246                      |

---

>**Stitched then Filled: Execution Times Table**

| Dataset               | DEM Stitching | DEM Filling | D-Infinity Algorithm | Delineation | Mapping | Total    |
|-----------------------|---------------|-------------|----------------------|-------------|---------|----------|
| São Tomé and Príncipe | 0.09          | 0.22        | 5.80                 | 5.06        | 2.04    | 14.06    |
| Puerto Rico           | 0.09          | 9.71        | 9.61                 | 11.77       | 5.26    | 37.33    |
| Colorado, USA         | 0.27          | 5.16        | 144.57               | 93.92       | 129.13  | 374.06   |
| Madagascar            | 1.84          | 1107.98     | 270.33               | N/A         | N/A     | ~2100.00 |
| UK and Ireland        | 1.65          | 3767.73     | 239.91               | N/A         | N/A     | ~6100.00 |

>**Stitched and Filled: Features Table**

| Dataset               | Land Cells | Land Area  | Self-Receivers | Max Accumulation | Outlets/Basins | Endorheic Outlets/Basins |
|-----------------------|------------|------------|----------------|------------------|----------------|--------------------------|
| São Tomé and Príncipe | 118,433    | 959.31     | 976            | 12,614.54        | 47             | 0                        |
| Puerto Rico           | 1,173,404  | 9504.57    | 6885           | 106,213.26       | 170            | 0                        |
| Colorado, USA         | 40,333,201 | 326,698.93 | 0              | 9,526,625.32     | 352            | 352                      |
| Madagascar            | 73,381,125 | 594,387.11 | 34,445         | 7,132,508.38     | 1137           | 0                        |
| UK and Ireland        | 62,022,328 | 502,380.86 | 152,102        | 2,444,528.36     | 4188           | 0                        |

---

## Project Setup

### Prerequisites

- **Python 3.10+** installed on your system
- **Internet connection** for downloading dependencies and datasets

---

### Setup Virtual Environment

#### Step 1: Create the virtual environment

```bash
python -m venv drainage_env
```

#### Step 2: Activate the virtual environment

**🐧 Linux / MacOS:**

```bash
source drainage_env/bin/activate
```

**🪟 Windows:**

```bash
# CMD
drainage_env\Scripts\activate

# PowerShell
drainage_env/Scripts/Activate.ps1
```

#### Step 3: Install dependencies

```bash
# Install for PRODUCTION (stable, non-editable)
pip install .

# Install for DEVELOPMENT (editable, core dependencies only)
pip install -e .

# Install for DEVELOPMENT with TESTS (editable, with test dependencies)
pip install -e .[test]
```

> **💡 Tip:** To deactivate the virtual environment later, simply run `deactivate`

---

### Sign Up to NASA Earthdata Search

In order to download any data from NASA's database, you will need to sign up to NASA's Earthdata Search.\
This is required as you will be prompted for your NASA credentials (username/email and password) by the downloader script.\You will also need an account if you with to [use a custom dataset](#using-a-custom-dataset).

**Step 1: Navigate to the Sign Up Page**\
Navigate to the NASA Earthdata Sign Up page using this [link](https://urs.earthdata.nasa.gov/users/new)

> https://urs.earthdata.nasa.gov/users/new

**Step 2: Complete Sign Up**
- **2.1:** Fill in the relevant fields.
- **2.2:** You will get an email to activate your account.
- **2.3:** Click on the link in the email.
- **2.4:** Your account will now be active and your credentials will work on the download script.

---

### GDAL & Unzip Library Install

If you intend to use the interface to download datasets you must set up GDAL (Geospatial Data Abstraction Library).

This section provides instructions for installing the GDAL Library which is required for converting ```.hgt``` files to GeoTIFF (```.tif```) files so that they can be processed by the calculator.

---

#### 🪟 Windows GDAL and Unzip Install

**Step 1.1: Install WSL**

> **💡 Note:** You will be prompted to create a user account during installation.

```bash
wsl --install
```

**Step 1.2: Launch WSL**

If the WSL terminal doesn't appear automatically, run:

```bash
wsl.exe
```

**Step 1.3: Verify Ubuntu Installation**

Ubuntu is installed by default. Step 2 onwards assumes Ubuntu is being used. Once you have confirmed Ubuntu is installed and running please continue to step 2.

Follow these steps for WSL Distribution Management:

```bash
# List installed distributions
wsl.exe --list --verbose

#View available distributions
wsl.exe --list --online

# Install a specific distribution:**
wsl.exe --install 'distro'

# Uninstall a distribution
wsl.exe --unregister 'distro'
```

**Step 2: Update Package Manager**

```bash
sudo apt update -y
```

**Step 3: Install Required Dependencies**

```bash
sudo apt install -y software-properties-common
```

**Step 4: Add Universe Repository**

```bash
sudo add-apt-repository universe
```

**Step 5: Install GDAL**

```bash
sudo apt install -y gdal-bin libgdal-dev
```

**Step 6: Verify Installation**

```bash
gdalinfo --version
```

**Step 7: Install Unzip**

```bash
sudo apt install -y unzip
```

---

#### 🐧 Linux GDAL & Unzip Install

##### Debian-based Distributions (Ubuntu, Debian, etc.)

```bash
# Install GDAL
sudo apt install gdal-bin libgdal-dev

# Install Unzip
sudo apt install -y unzip
```

##### RPM-based Distributions (Fedora, CentOS, RHEL, etc.)

```bash
# Install GDAL
sudo dnf install gdal gdal-libs

# Install Unzip
sudo dnf install -y unzip
```

---

### Script Configuration

This section is mainly relevant if upon completion of the GDAL Library install the scripts return line ending, file format or permissions errors.

The scripts used for the automatic dataset downloading and processing require LF (Unix) line endings, but they often default to CRLF (Windows) line endings.

#### 🪟 Windows (WSL: Ubuntu) & 

> **💡 Note:** In WSL, use `/mnt/c/.../scripts` instead of `C:\...\scripts`

```bash
# Install dos2unix
sudo apt install dos2unix

# Navigate to the scripts directory
cd drainage-basin-calculator/scripts

# Convert all shell script line endings to Unix
dos2unix *.sh

# Make all of the scripts executable
chmod +x *.sh
```

#### 🐧 Linux

**Debian-based Distributions**

```bash
# Install dos2unix
sudo apt install -y dos2unix

# Navigate to the scripts directory
cd drainage-basin-calculator/scripts

# Convert all shell script line endings to Unix
dos2unix *.sh

# Make all of the scripts executable
chmod +x *.sh
```

**RPM-based Distributions**

```bash
# Install dos2unix
sudo dnf install -y dos2unix

# Navigate to the scripts directory
cd drainage-basin-calculator/scripts

# Convert all shell script line endings to Unix
dos2unix *.sh

# Make all of the scripts executable
chmod +x *.sh
```

---

### Using a Custom Dataset

It is possible to use a custom dataset in an execution of this project.\
This section will provide instructions on how to download a custom SRTM1 or SRTM3 dataset from NASA Earthdata Search.

> **💡 Note:** This project is designed to **ONLY** use NASA SRTM1 or SRTM3 based datasets.

> **💡 Note:** For Windows a Unix based bash shell must be used when executing the scripts (Recommended: Git Bash)

> **💡 Note:** An SRTM1 based datasets will be 9 times larger than an SRTM3 based dataset with the same granules, and will take substantially longer to process and produces results for than the SRTM3 based datasets.

**Step 1: Open the SRTM1 or SRTM3 Collection Page**

**1.1:** Click the relevant link:

[NASA Shuttle Radar Topography Mission Global 1 arc second V003 (SRTM1)](https://www.earthdata.nasa.gov/data/catalog/lpcloud-srtmgl1-003)

> <https://www.earthdata.nasa.gov/data/catalog/lpcloud-srtmgl1-003>

[NASA Shuttle Radar Topography Mission Global 3 arc second V003 (SRTM3)](https://www.earthdata.nasa.gov/data/catalog/lpcloud-srtmgl3-003)

> <https://www.earthdata.nasa.gov/data/catalog/lpcloud-srtmgl3-003>

**1.2:** Click the 'Data Access' button.

**1.3:** Click the 'Download' button inline with 'Earthdata Search'.

**1.4:** Click on the collection in the collections window.

**Step 2: Select an area of the collection to download**

> **💡 Note:** The collections are limited to 59° North and 56° South.

Use the Spatial tool in the top left of the window to draw on the map.\
This will allow you to select an area of the collection to download.\
Individual tiles can then be removed from the selected ones if needed, by clicking on them in the map and clicking the cross symbol.

> **💡 Note:** To see all of the tiles selected (for larger areas) please scroll down on the collections window until you see 'Showing ```x``` of ```x``` matching granules'.

**Step 3: Create a download text file**

- **3.1:** Click 'Download All' 
- **3.2:** Click 'Download Data'
- **3.3:** Wait for all of the granules to be retrieved then under the 'Download Files' tab, click 'save'.
- **3.4:** Rename the downloaded txt to 'data'

**Step 4: Run the Shell Scripts**

> **💡 Note:** Please refer to the [GDAL Library Install](#gdal-library-install) and [Script Configuration](#script-configuration) sections.

- **4.1:** Navigate to 'drainage-basin-calculator/scripts' and open a command prompt (Git Bash on Windows) window.
  
- **4.2** Run the download script:
  
    ```bash
    ./download.sh <path-to-data.txt>
    ```

- **4.3** Run the unzip script:
  
    ```bash
    ./unzip.sh data
    ```

- **4.4** Run the script to convert the files to GeoTIFFs

    ```bash
    ./convert_to_tif.sh data
    ```

**Step 5: Run the Drainage Basin Calculator**

You can now run the drainage basin calculator, when prompted to select a dataset input option ```8``` to use the custom dataset.

---

## Running Drainage Basin Calculator

Once you have completed the setup process, you can run the drainage basin calculator:

```bash
# Navigate to the project directory
cd drainage-basin-calculator

# Activate the virtual environment (if not already active)
source drainage_env/bin/activate  # Linux/MacOS

drainage_env\Scripts\activate     # Windows CMD

drainage_env/Scripts/Activate.ps1 # Windows PowerShell

# Run the application
drainage-basin-calc

# Run tests
pytest
```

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

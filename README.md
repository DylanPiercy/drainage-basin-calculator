# 🗺️ Drainage Basin Calculator

> **A comprehensive tool for calculating and analysing drainage basins using geospatial data processing.**

---

## 📋 Table of Contents

- [🗺️ Drainage Basin Calculator](#️-drainage-basin-calculator)
  - [📋 Table of Contents](#-table-of-contents)
  - [Pre-Computed Maps on the Teaching Server](#pre-computed-maps-on-the-teaching-server)
    - [Run Times and Thresholds](#run-times-and-thresholds)
      - [D8](#d8)
      - [D-Infinity](#d-infinity)
  - [Project Setup](#project-setup)
    - [Prerequisites](#prerequisites)
    - [Setup Virtual Environment](#setup-virtual-environment)
      - [Step 1: Create the virtual environment](#step-1-create-the-virtual-environment)
      - [Step 2: Activate the virtual environment](#step-2-activate-the-virtual-environment)
      - [Step 3: Install dependencies](#step-3-install-dependencies)
    - [Sign Up to NASA Earthdata Search](#sign-up-to-nasa-earthdata-search)
    - [GDAL Library Install](#gdal-library-install)
      - [🪟 Windows GDAL Install](#-windows-gdal-install)
      - [🐧 Linux GDAL Install](#-linux-gdal-install)
        - [Debian-based Distributions (Ubuntu, Debian, etc.)](#debian-based-distributions-ubuntu-debian-etc)
        - [RPM-based Distributions (Fedora, CentOS, RHEL, etc.)](#rpm-based-distributions-fedora-centos-rhel-etc)
    - [Script Configuration](#script-configuration)
      - [🪟 Windows (WSL: Ubuntu) \&](#-windows-wsl-ubuntu-)
      - [🐧 Linux](#-linux)
    - [Using a Custom Dataset](#using-a-custom-dataset)
  - [Running Drainage Basin Calculator](#running-drainage-basin-calculator)
    - [Basic Usage](#basic-usage)

---

## Pre-Computed Maps on the Teaching Server

The teaching server contains 

If connected to University of St Andrews Eduroam WiFi the teaching server can be accessed [here](https://dp218.teaching.cs.st-andrews.ac.uk/)

> <https://dp218.teaching.cs.st-andrews.ac.uk/>

### Run Times and Thresholds

This section notes the run times for each of the datasets available to download (the results of these executions can be found on the teaching server. It also lists the thresholds used for each of the datasets and the output details.
It lists the run times for each D-algorithm and each pipeline for that algorithm.
The run time is in minutes and does not include the download time (this can be found in the command line interface).

These times are based on run times from a Desktop PC running Windows 11. Below are the PC specs:

- **CPU: AMD Ryzen 5 7600X 6-Core Processor**
- **RAM: 32GB 6000MHz CL60 Corsair Vengence**
- **SSD: Samsung 980 PRO 1TB**

#### D8

**Filled then Stitched**

| Dataset               | Run Time | Number of Outlets | Max Accumulation | Outlet Threshold | Ocean Threshold |
| --------              | -------  | --------          | -------          | --------         | -------         |
| São Tomé and Príncipe | 0.3      | 66                | 12,401           | 300              | 300             |
| Puerto Rico           | 0.5      | 200               | 112,599          | 300              | 300             |
| Great Britain         | 22       | 3943              | 2,294,311        | 300              | 3500            |
| Madagascar            | 17.2     | 1679              | 6,853,852        | 300              | 3500            |
| UK and Ireland        | 34.5     | 5175              | 2,097,917        | 300              | 3500            |
| Australia             | -        |                   |                  |                  |                 |
| Global                | -        |                   |                  |                  |                 |

**Stitched then Filled**

| Dataset               | Run Time | Number of Outlets | Max Accumulation | Outlet Threshold | Ocean Threshold |
| --------              | -------  | --------          | -------          | --------         | -------         |
| São Tomé and Príncipe | 0.3      | 66                | 12,401           | 300              | 300             |
| Puerto Rico           | 0.7      | 197               | 112,462          | 300              | 300             |
| Great Britain         | 68       | 3765              | 2,373,113        | 300              | 3500            |
| Madagascar            | 33       | 1308              | 7,137,463        | 300              | 3500            |
| UK and Ireland        | 101      | 4911              | 2,403,586        | 300              | 3500            |
| Australia             | -        |                   |                  |                  |                 |
| Global                | -        |                   |                  |                  |                 |

#### D-Infinity

**Filled then Stitched**

| Dataset               | Run Time | Number of Outlets | Max Accumulation | Outlet Threshold | Ocean Threshold |
| --------              | -------  | --------          | -------          | --------         | -------         |
| São Tomé and Príncipe | -        |                   |                  |                  |                 |
| Puerto Rico           | -        |                   |                  |                  |                 |
| Great Britain         | -        |                   |                  |                  |                 |
| Madagascar            | -        |                   |                  |                  |                 |
| UK and Ireland        | -        |                   |                  |                  |                 |
| Australia             | -        |                   |                  |                  |                 |
| Global                | -        |                   |                  |                  |                 |

**Stitched then Filled**

| Dataset               | Run Time | Number of Outlets | Max Accumulation | Outlet Threshold | Ocean Threshold |
| --------              | -------  | --------          | -------          | --------         | -------         |
| São Tomé and Príncipe | -        |                   |                  |                  |                 |
| Puerto Rico           | -        |                   |                  |                  |                 |
| Great Britain         | -        |                   |                  |                  |                 |
| Madagascar            | -        |                   |                  |                  |                 |
| UK and Ireland        | -        |                   |                  |                  |                 |
| Australia             | -        |                   |                  |                  |                 |
| Global                | -        |                   |                  |                  |                 |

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
drainage_env\Scripts\activate
```

#### Step 3: Install dependencies

```bash
pip install -r requirements.txt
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

### GDAL Library Install

If you intend to use the interface to download datasets you must set up GDAL (Geospatial Data Abstraction Library).

This section provides instructions for installing the GDAL Library which is required for converting ```.hgt``` files to GeoTIFF (```.tif```) files so that they can be processed by the calculator.

---

#### 🪟 Windows GDAL Install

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

---

#### 🐧 Linux GDAL Install

##### Debian-based Distributions (Ubuntu, Debian, etc.)

```bash
sudo apt install gdal-bin libgdal-dev
```

##### RPM-based Distributions (Fedora, CentOS, RHEL, etc.)

```bash
sudo dnf install gdal gdal-libs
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

### Basic Usage

Once you have completed the setup process, you can run the drainage basin calculator:

```bash
# Navigate to the project directory
cd drainage-basin-calculator

# Activate the virtual environment (if not already active)
source drainage_env/bin/activate  # Linux/MacOS
# or
drainage_env\Scripts\activate     # Windows

# Run the main python file
python src/app.py
```

---

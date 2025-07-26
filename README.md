# 🗺️ Drainage Basin Calculator

> **A comprehensive tool for calculating and analysing drainage basins using geospatial data processing.**

---

## 📋 Table of Contents

- [Pre-Computed Maps on the Teaching Server](#pre-computed-maps-on-the-teaching-server)
- [Project Setup](#project-setup)
  - [Virtual Environment Setup](#setup-virtual-environment)
  - [GDAL Library Install](#gdal-library-install)
  - [Script Configuration](#script-configuration)
- [Running Drainage Basin Calculator](#running-drainage-basin-calculator)

---

## Pre-Computed Maps on the Teaching Server

If connected to University of St Andrews Eduroam, [pre-computed map outputs can be found here](https://dp218.teaching.cs.st-andrews.ac.uk/):

> <https://dp218.teaching.cs.st-andrews.ac.uk/>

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

### GDAL Library Install

This section provides instructions for setting up GDAL (Geospatial Data Abstraction Library) and configuring scripts for automatic dataset download and processing.

---

#### 🪟 Windows GDAL Install

##### Step 1.1: Install WSL

> **💡 Note:** You will be prompted to create a user account during installation.

```bash
wsl --install
```

##### Step 1.2: Launch WSL

If the WSL terminal doesn't appear automatically, run:

```bash
wsl.exe
```

##### Step 1.3: Verify Ubuntu Installation

Ubuntu is installed by default. Step 2 onwards assumes Ubuntu is being used.

**WSL Distribution Management:**

- **List installed distributions:**

  ```bash
  wsl.exe --list --verbose
  ```

- **View available distributions:**

  ```bash
  wsl.exe --list --online
  ```

- **Install a specific distribution:**

  ```bash
  wsl.exe --install 'distro'
  ```

- **Uninstall a distribution:**

  ```bash
  wsl.exe --unregister 'distro'
  ```

##### Step 2: Update Package Manager

```bash
sudo apt update -y
```

##### Step 3: Install Required Dependencies

```bash
sudo apt install -y software-properties-common
```

##### Step 4: Add Universe Repository

```bash
sudo add-apt-repository universe
```

##### Step 5: Install GDAL

```bash
sudo apt install -y gdal-bin libgdal-dev
```

##### Step 6: Verify Installation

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

> **💡 Note:** This section is only relevant if upon completion of the above section (GDAL install) the scripts return errors related to line endings or file format issues.

The scripts used for the automatic dataset downloading and processing require LF (Unix) line endings, but they often default to CRLF (Windows) line endings. Use the following commands to fix this:

#### 🪟 Windows (WSL)

> **💡 Note:** In WSL, use `/mnt/c/.../scripts` instead of `C:\...\scripts`

```bash
sudo apt install dos2unix
cd drainage-basin-calculator/scripts
dos2unix *.sh
```

#### 🐧 Linux

##### Debian-based Distributions

```bash
sudo apt install -y dos2unix
cd drainage-basin-calculator/scripts
dos2unix *.sh
```

##### RPM-based Distributions

```bash
sudo dnf install -y dos2unix
cd drainage-basin-calculator/scripts
dos2unix *.sh
```

---

## Running Drainage Basin Calculator

### Basic Usage

Once you have completed the setup process, you can run the drainage basin calculator:

```bash
# Navigate to your project directory
cd drainage-basin-calculator

# Activate your virtual environment (if not already active)
source drainage_env/bin/activate  # Linux/MacOS
# or
drainage_env\Scripts\activate     # Windows

# Run the main processing script
python scripts/process_drainage_basin.py
```

---

## 🔧 Troubleshooting

### Common Issues

**❌ GDAL not found:**

```bash
# Verify GDAL installation
gdalinfo --version
```

**❌ Permission denied errors:**

```bash
# Make scripts executable (Linux/MacOS)
chmod +x scripts/*.sh
```

**❌ Line ending errors:**

- Follow the [Script Configuration](#script-configuration) section above

---

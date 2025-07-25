# drainage-basin-calculator
Git repository for Drainage Basin Calculator Dissertation

# Create environment
python -m venv drainage_env

# Activate:
# On Linux/Mac:
source drainage_env/bin/activate
# On Windows:
drainage_env\Scripts\activate

# Install packages:
pip install -r requirements.txt


# Note to self
pip freeze > requirements.txt



# Install library to convert .hgt to .tif
sudo dnf install gdal gdal-libs

# Teaching Server
https://dp218.teaching.cs.st-andrews.ac.uk/


# To use GDAL on Windows
1 wsl --install
2 set to AlmaLinux-9 # Get command
3 Open wsl terminal
4 sudo dnf config-manager --set-enabled crb
5 sudo dnf install -y epel-release
6 sudo dnf clean all
7 sudo dnf update -y
8 sudo dnf install -y gdal gdal-libs
9 gdal_translate --version # Check installed

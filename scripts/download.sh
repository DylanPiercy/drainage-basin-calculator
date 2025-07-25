#!/bin/bash

# download.sh
# Downloads a selected dataset from NASA Earthdata Search.
# A text file containing the URLs of the datasets to download is required.
# The base of this script was taken from the NASA Earthdata Search website,
# modifications were made for usability, debugging and reusability.
# https://urs.earthdata.nasa.gov/
#
# Usage: ./download.sh <text_file_containing_urls>

set -euo pipefail

GREP_OPTIONS=''

# Create temporary files for cookies and netrc
cookiejar=$(mktemp cookies.XXXXXXXXXX)
netrc=$(mktemp netrc.XXXXXXXXXX)
chmod 0600 "$cookiejar" "$netrc"

# Cleanup on exit
tmpfiles=("$cookiejar" "$netrc")
cleanup() {
    rm -f "${tmpfiles[@]}"
}
trap 'cleanup' EXIT

# Prompt the user for their Earthdata Login credentials
function prompt_credentials() {
    echo "Enter your Earthdata Login credentials"
    read -p "Username: " username
    username=${username:-dylanpiercy37}
    read -p "Password: " password
    echo "machine urs.earthdata.nasa.gov login $username password $password" >> $netrc
    echo
    cat <<EOF >> "$netrc"
machine urs.earthdata.nasa.gov login $username password $password
EOF
}

# On authentication failure, print an error message and exit
exit_with_error() {
    echo
    echo "Unable to Retrieve Data"
    echo $1
    echo
    exit 1
}

# Ensure URS app is approved
detect_app_approval() {
    local url="$1"
    local code
    code=$(curl -s -b "$cookiejar" -c "$cookiejar" \
        --netrc-file "$netrc" --max-redirs 5 -L "$url" -w '%{http_code}' -o /dev/null)
    if [[ $code -ne 200 && $code -ne 301 && $code -ne 302 ]]; then
        exit_with_error "Please authorise at https://urs.earthdata.nasa.gov"
    fi
}

# Test curl auth
setup_auth_curl() {
    local test_url="$1"
    local status
    status=$(curl -s -z "$(date)" -w '%{http_code}' -o /dev/null "$test_url")
    if [[ $status -ne 200 && $status -ne 304 ]]; then
        detect_app_approval "$test_url"
    fi
}

# Set up authentication for wget as a fallback
function setup_auth_wget() {
    touch ~/.netrc
    chmod 600 ~/.netrc
    grep -q 'machine urs.earthdata.nasa.gov' ~/.netrc || cat "$netrc" >> ~/.netrc
}

# Download URLs from the provided file
fetch_urls() {
    local urls_file="$1"
    local output_dir="$2"
    # Read all non-comment, non-blank lines into array
    mapfile -t urls < <(grep -Ev '^\s*(#|$)' "$urls_file" | sed 's/\r$//')
    if [ ${#urls[@]} -eq 0 ]; then
        exit_with_error "No URLs found in $urls_file"
    fi

    if command -v curl >/dev/null 2>&1; then
        # Test authentication with the first URL
        setup_auth_curl "${urls[0]}"

        for url in "${urls[@]}"; do
            echo "Downloading: $url"
            filename="${url##*/}"
            stripped="${filename%%\?*}"
            target="$output_dir/$stripped"
            echo " -> $target"
            curl -f -b "$cookiejar" -c "$cookiejar" -L --netrc-file "$netrc" \
                -g -o "$target" -- "$url" || \
                exit_with_error "Failed to download $url"
        done
    elif command -v wget >/dev/null 2>&1; then
        echo "WARNING: curl not found, using wget"
        setup_auth_wget

        for url in "${urls[@]}"; do
            echo "Downloading: $url"
            filename="${url##*/}"
            stripped="${filename%%\?*}"
            target="$output_dir/$stripped"
            echo " -> $target"
            wget --load-cookies "$cookiejar" --save-cookies "$cookiejar" \
                --keep-session-cookies -O "$target" "$url" || \
                exit_with_error "Failed to download $url"
            echo
        done
    else
        exit_with_error "No downloader found. Install curl or wget."
    fi
}

# Main script execution
if [[ $# -ne 1 ]]; then
    echo "Usage: $0 <urls_file>"
    exit 1
fi

urls_file="$1"
[[ -f "$urls_file" ]] || exit_with_error "File not found: $urls_file"

# Determine directory for downloads: parent of scripts directory
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
parent_dir="$(dirname "$script_dir")"

# Create output directory named after input file in parent_dir
base="$(basename "$urls_file" .txt)"
output_dir="$parent_dir/$base"
mkdir -p "$output_dir"

echo "Preparing to download files into directory: $output_dir" && echo

prompt_credentials
fetch_urls "$urls_file" "$output_dir"

echo && echo "All downloads complete! Saved to: $output_dir" && echo

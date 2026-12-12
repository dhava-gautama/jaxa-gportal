#!/bin/sh

# ==========================================
# JAXA G-Portal SFTP Download Script
# (Public Key Authentication)
# ==========================================

# Set your username here (replace with your own account name)
USERNAME="YOUR_ACCOUNT"

# Set the path to your private key file
PRIVATE_KEY="/xxxx/xxxx/.ssh/privatekey.key"

# SFTP server hostname
SFTP_HOST="sftp.gportal.jaxa.jp"

# Batch file containing SFTP get commands
BATCH_FILE="files.lst"

# Check whether the batch file exists
if [ ! -f "${BATCH_FILE}" ]; then
    echo "ERROR: ${BATCH_FILE} is not found."
    exit 1
fi

# Check whether the private key file exists
if [ ! -f "${PRIVATE_KEY}" ]; then
    echo "ERROR: Private key file not found: ${PRIVATE_KEY}"
    exit 1
fi

echo "Connecting to ${SFTP_HOST} as ${USERNAME} using public key authentication..."

# Execute SFTP command
sftp -oPort=22 \
     -oBatchMode=no \
     -i "${PRIVATE_KEY}" \
     -b "${BATCH_FILE}" \
     "${USERNAME}@${SFTP_HOST}"

RET=$?

# Check the execution result
if [ ${RET} -eq 0 ]; then
    echo "Download completed successfully."
else
    echo "Download failed. (exit code=${RET})"
fi

exit ${RET}

#!/bin/bash
# EC2 user data: runs once at first boot of an Amazon Linux 2023 instance.
# Installs Docker, runs the published penguins-etl image and its tests, and
# prints the instance details and the saved output to the serial console, so
# `aws ec2 get-console-output` can collect the evidence without SSH.

exec > >(tee -a /var/log/penguins-etl.log /dev/ttyS0) 2>&1

echo "=== PENGUINS-ETL EC2 RUN START ==="
date -u

TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 300")
for key in instance-id instance-type placement/availability-zone ami-id; do
    echo "$key: $(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" "http://169.254.169.254/latest/meta-data/$key")"
done
echo "cpu: $(uname -m)"
grep PRETTY_NAME /etc/os-release

dnf install -y -q docker
systemctl start docker
docker --version

# The image's user app has uid 1000, like ec2-user, so it can write to this folder
mkdir -p /home/ec2-user/penguins-etl/output
chown -R 1000:1000 /home/ec2-user/penguins-etl
cd /home/ec2-user/penguins-etl

echo "--- docker run (pipeline)"
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/helenbarrow/penguins-etl:1.0.0
echo "pipeline exit code: $?"

echo "--- saved output on the instance (host directory $(pwd)/output)"
ls -l output
for f in summary.csv rejected.csv run_metrics.json; do
    echo "--- output/$f"
    cat "output/$f"
done
echo "--- output/penguins_clean.csv: $(wc -l < output/penguins_clean.csv) lines, first 3:"
head -3 output/penguins_clean.csv

echo "--- docker run (tests)"
docker run --rm ghcr.io/helenbarrow/penguins-etl:1.0.0 pytest -q 2>&1 | tail -2
echo "tests exit code: ${PIPESTATUS[0]}"

echo "=== PENGUINS-ETL EC2 RUN END ==="

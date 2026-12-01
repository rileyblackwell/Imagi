#!/usr/bin/env bash
# One-time setup of a fresh Lightsail Ubuntu 24.04 instance for Imagi.
# Run as the default `ubuntu` user:  bash bootstrap.sh
# Then fill in ~/imagi/deploy/aws/.env and run ~/imagi/deploy/aws/deploy.sh.
set -euo pipefail

# Docker Engine + compose plugin, from Docker's apt repository.
sudo apt-get update -y
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update -y
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"

# Swap: headless Chromium previews spike memory; swap turns a spike into
# slowness instead of the kernel killing a tier.
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 4G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

# The code. Public repo over HTTPS; deploy.sh pulls main from here.
[[ -d ~/imagi ]] || git clone https://github.com/rileyblackwell/Imagi.git ~/imagi
cp -n ~/imagi/deploy/aws/.env.example ~/imagi/deploy/aws/.env
chmod 600 ~/imagi/deploy/aws/.env

# Uptime checks for Operate, every five minutes (was a Railway cron service).
cron_line='*/5 * * * * cd ~/imagi/deploy/aws && docker compose exec -T backend python manage.py check_app_uptime >/dev/null 2>&1'
( crontab -l 2>/dev/null | grep -v check_app_uptime; echo "$cron_line" ) | crontab -

echo "Done. Log out and back in (docker group), fill in ~/imagi/deploy/aws/.env, then run ~/imagi/deploy/aws/deploy.sh"

#!/bin/bash
set -e

sudo apt update
sudo apt install -y docker.io ansible git aptitude python3-venv python3-full
sudo systemctl enable --now docker

if [ ! -d "$HOME/containernet" ]; then
    git clone https://github.com/containernet/containernet.git ~/containernet
fi

sudo ansible-playbook -i "localhost," -c local \
    ~/containernet/ansible/install.yml || true
sudo systemctl restart docker

cd ~/containernet
python3 -m venv venv
source venv/bin/activate
pip install -e . --no-binary :all:
pip install flask flask-socketio eventlet pyyaml

cd ~/worm-lab
sudo docker build -t worm-device .

cd ~/worm-lab/controller
sudo docker build -t worm-controller .

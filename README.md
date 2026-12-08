# Network Worm Propagation: SDN Detection, Microsegmentation, and Automated Quarantine

**Course:** CS 476 — Network Security  
**Institution:** University of Idaho  
**Team:** Owen Kyong-McClain · Pablo Padilla · Drake Cline
**Semester:** Fall 2026  

> This project was developed as a course assignment exploring worm propagation 
> mechanics and Software-Defined Networking as a defensive tool. All worm code 
> is benign, runs only inside an isolated VM environment, and is not capable of 
> spreading outside the lab.
---

A containerized network emulation lab for worm propgation across a simulated network, with visualization, customization, and an SDN-based detection and quarantine system.  

---

| Windows Version | VMsoftware |
|---|---|
| Windows 10 | Virtualbox |
| Windows 11 | VMware workstation pro |

---

## Install Ubuntu 24.04

1. Go to the Ubuntu download page and get the **24.04.4 Desktop AMD64 ISO**
    - https://releases.ubuntu.com/24.04/
2. Launch the correct VM software from above and create a new machine with these settings
    - **Storage** 50 GB
    - **RAM:** 4-8 GB
    - **Cores:** 2-4

3. Ensure you proceed through the ubuntu install until you make it to the main desktop.
    - You can click through everything, but when it asks to install third party software and Wi-Fi drivers, ensure you install that.

4. You might need to install VMware Tools (VMware will display a prompt) to fix screen flickering and other visual bugs

5. **SNAPSHOTS** You can create a snapshot here if you want as a safe return state to avoid needing to set up another VM down the road

Clone the Repo
```bash
git clone https://github.com/kyon2486/Lab1_Worm_Lab.git ~/worm-lab
```

## First Time setup

run once in a new vm, could take 10-15 minutes to install everything.

```bash
cd ~/worm-lab && bash setup.sh
```

This will install Docker, Containernet, all the Python dependencies we need and builds both Docker images. 

## Starting the Lab

This will require two terminals, build them in this order.

### Terminal 1 - Collector
```bash
source ~/containernet/venv/bin/activate
cd ~/worm-lab
python3 collector.py
```
You will see collector is running on port 5000, then you can open the display dashboard at **http://localhost:5000** in a web browser, and view the live SDN rules installed on the switch.  

### Terminal 2 - Simulated Network
```bash
sudo docker rm -f $(sudo docker ps -aq --filter "name=mn.") 2>/dev/null
sudo mn -c 2>/dev/null
cd ~/worm-lab
sudo ~/containernet/venv/bin/python topology.py --nodes 8 --worm worms/basic_worm.py
```
Here you can edit the number of nodes in the network and which worm you want to use from the worms file.

when everything boots and puts you at 'containernet>', you can hard refresh the browser to see the nodes appear.  (Ctrl + Shift + R)

### Executing the Worm
Once the controller is up and you see containernet> in terminal 2,
```
d1 python3 -c "import socket; s=socket.socket(); s.connect(('10.0.0.1',9000)); s.sendall(b'INFECT:attacker'); s.close()"
```
This will automatically infect d1 through its individual listener.  d1 launches the worm (depending on the type used) and random port scans until it discovers another device with its open vulnerable point.

## Tests

This order demonstrates our understanding of detection and prevention, and our results for the final presentation.

### Baseline - No Defense
```bash
sudo docker rm -f $(sudo docker ps -aq --filter "name=mn.") 2>/dev/null; sudo mn -c 2>/dev/null
sudo ~/containernet/venv/bin/python topology.py --nodes 8 --worm worms/basic_worm.py
```
All nodes will go red, as devices get discovered.

### Rate limiting - Reactive Detection
```bash
sudo docker rm -f $(sudo docker ps -aq --filter "name=mn.") 2>/dev/null; sudo mn -c 2>/dev/null
sudo ~/containernet/venv/bin/python topology.py --nodes 8 --worm worms/basic_worm.py --rule rate_limit
```

Some nodes will go red then the spread stops. The controller detects the scan pattern and quarantines the infected systems. However its reactive and some spread has to happen before the rule fires.

### Block port

```bash
sudo docker rm -f $(sudo docker ps -aq --filter "name=mn.") 2>/dev/null; sudo mn -c 2>/dev/null
sudo ~/containernet/venv/bin/python topology.py --nodes 8 --worm worms/basic_worm.py --rule block_port
```
d1 will be infected by you but the SDN rule blocks port 9000 directly at the switch before the worm can spread to any other open devices.  This could be done after detection of sample with an understanding of how it spreads and propagates.

### Block port even with fast propagation

```bash
sudo docker rm -f $(sudo docker ps -aq --filter "name=mn.") 2>/dev/null; sudo mn -c 2>/dev/null
sudo ~/containernet/venv/bin/python topology.py --nodes 8 --worm worms/turbo_worm.py --rule block_port
```
Despite the turbo worm being able to beat the Rate limiting, simply by the speed of infection, a prevention method still provides security over a reactive one.  Here only d1 goes red much like the example above.

---

Trigger is the same for all runs 
```
d1 python3 -c "import socket; s=socket.socket(); s.connect(('10.0.0.1',9000)); s.sendall(b'INFECT:attacker'); s.close()"
```
---

## Display logs and traffic

**Worm Traffic**
```bash
sudo tcpdump -i s1 -n port 9000 -c 20
```

**view current flow rules on the switch**
```bash
sudo ovs-ofctl dump-flows s1
```

**See controller logs**
```bash
sudo docker logs worm-controller
```
---

## Cleanup between runs

Before testing a new worm or simulated network make sure to restart and clean the containers with
```bash
sudo docker rm -f $(sudo docker ps -aq --filter "name=mn.") 2>/dev/null
sudo mn -c 2>/dev/null
```

## Common Problems (More added as we progress)

| Problem | Fix |
|---|---|
| Collector not starting | Ensure you are in the venv: 'source ~/containernet/venv/bin/activate' |
| No nodes on dashboard | Hard refresh Ctrl + Shift + R |
| Containername conflict | Run cleanup commands from above. |


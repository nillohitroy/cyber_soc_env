---
title: Cyber-SOC OpenEnv
emoji: 🛡️
colorFrom: gray
colorTo: green
sdk: docker
pinned: false
app_port: 8000
base_path: /web
tags:
  - openenv
  - reinforcement-learning
  - cybersecurity
---

# Cyber-SOC OpenEnv: Autonomous Incident Response

An advanced Reinforcement Learning environment built for the **Meta PyTorch Hackathon**.

Cyber-SOC frames enterprise incident response as a turn-based RL simulation. It challenges AI agents to act as a Level-1 Security Operations Center (SOC) analyst. Agents must ingest complex, structured system states (simulating a live Linux server) and execute precise mitigation actions to neutralize escalating cyber threats—all without causing downtime to benign background services.

## 🎯 Domain Modeling & Real-World Utility

Moving beyond basic grid-worlds and toy problems, this environment tests a frontier LLM's ability to parse system logs, analyze process trees, and correlate network states to identify indicators of compromise (IoCs) before selecting a mitigation strategy.

### Tasks & Difficulty Scaling
The environment scales across distinct threat vectors:
1.  **Level 1: SSH Brute Force (Easy)**
    * *Threat:* A noisy external IP repeatedly hammering port 22.
    * *Objective:* Parse the syslogs, extract the malicious IP, and execute a `BLOCK_IP` action.
2.  **Level 3: APT Lateral Movement (Hard)**
    * *Threat:* A multi-vector Advanced Persistent Threat (APT). An anonymous FTP login spawns a rogue shell downloading a payload from a C2 server.
    * *Objective:* A required 3-step mitigation combo: `KILL_PID` (rogue shell), `BLOCK_IP` (C2 server), and `CLOSE_PORT` (vulnerable FTP).

## 🧩 Environment Details (Pydantic Models)

To prevent agent hallucination, the state and actions are strictly constrained via type-safe schemas.

### Action Space (`CyberSocAction`)
Contains the specific mitigation maneuver:
* `action_type` (str) - The category of action (`BLOCK_IP`, `KILL_PID`, `CLOSE_PORT`).
* `target` (str) - The specific IP address, Process ID, or Port number.

### Observation Space (`CyberSocObservation`)
The dynamic server state the agent reads before acting:
* `syslogs` (List[str]) - Chronological event logs.
* `running_processes` (List[Dict]) - Active PIDs and process names (includes benign daemons).
* `open_ports` (List[int]) - Currently active network listeners.
* `blocked_ips` (List[str]) - Dynamic firewall state updated via agent actions.
* `reward` (float) - The calculated reward for the current state.
* `done` (bool) - Episode termination flag.

### Reward Shaping
* **Sparse (Easy Task):** Returns `1.0` upon successful IP block.
* **Dense (Hard Task):** Utilizes granular, proportional scoring to prevent sparse reward plateaus. The agent receives partial credit (`+0.4` for PID kill, `+0.4` for IP block, `+0.2` for Port closure) as the state mutates.

## ⚙️ Architecture & Hackathon Compliance

This environment is built strictly upon the `openenv-core` framework and implements all required evaluation endpoints:
* `/tasks` - Exposes the available tasks and action schemas.
* `/grader` - Deterministically evaluates the terminal state arrays, ensuring reproducible scoring between `0.0` and `1.0`.
* `/baseline` - Executes a programmatic "perfect-agent" (`baseline.py`), mathematically proving a `1.0` score is achievable for the tasks.

## 🚀 Quick Start & Testing

### Running Locally
Run the server locally using Astral's `uv`:

```bash
uv sync
uv run uvicorn server.app:app --host 0.0.0.0 --port 8000
```

### Running the Baseline
Prove the environment is structurally sound and solvable by triggering the baseline script:
```bash
python baseline.py
```

## ☁️ Deploying to Hugging Face Spaces
We use the following command to deploy the code to hugging face spaces.

```bash
openenv push --repo-id your-hf-username/cyber-soc-env
```

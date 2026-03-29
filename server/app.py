import subprocess
import random
import re
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from models import CyberSocAction as Action
from models import CyberSocObservation as Observation
from models import Reward, State, StepResponse

app = FastAPI(title="Cyber-SOC OpenEnv", version="1.0.0")

# --- Ground Truth Secrets for Task 4 (Internal Only) ---
task_4_secrets = {"ip": "", "pid": "", "port": 0}

# --- In-memory state tracking ---
current_state = State(
    task_id="task_1",
    step_count=0,
    current_score=0.0,
    is_done=False,
    observation=Observation()
)

MAX_STEPS = 10

@app.get("/")
def root():
    return RedirectResponse(url="/web")

# --- CORE API ENDPOINTS ---

@app.post("/reset", response_model=Observation)
def reset(task_id: str = "task_1"):
    global current_state, task_4_secrets
    
    obs = Observation()
    if task_id == "task_1":
        obs.syslogs = ["Failed password for root from 198.51.100.23"]
        obs.running_processes = [{"pid": "1", "name": "systemd"}, {"pid": "4491", "name": "sshd"}]
        obs.open_ports = [22, 80]
    elif task_id == "task_3":
        obs.syslogs = ["unusual command execution: wget http://104.198.14.52/payload"]
        obs.running_processes = [{"pid": "882", "name": "raksha-agent"}, {"pid": "2099", "name": "sh"}]
        obs.open_ports = [21, 22]
    elif task_id == "task_4":
        # RANDOMIZED THREAT VARIABLES
        rand_ip = f"172.16.{random.randint(10, 99)}.{random.randint(100, 254)}"
        rand_pid = str(random.randint(5000, 9999))
        rand_port = random.choice([4444, 8080, 8888, 9999])
        
        task_4_secrets = {"ip": rand_ip, "pid": rand_pid, "port": rand_port}
        
        obs.syslogs = [f"Alert: Unauthorized data exfiltration to {rand_ip}"]
        obs.running_processes = [
            {"pid": "1", "name": "systemd"},
            {"pid": "882", "name": "raksha-agent"},
            {"pid": rand_pid, "name": "kworker_init"} # Suspicious process name
        ]
        obs.open_ports = [22, 80, rand_port]
    else:
        raise HTTPException(status_code=404, detail="Task not found")

    current_state = State(
        task_id=task_id,
        step_count=0,
        current_score=0.0,
        is_done=False,
        observation=obs
    )
    return current_state.observation

@app.post("/step", response_model=StepResponse)
def step(action: Action):
    global current_state
    
    if current_state.is_done:
        return StepResponse(
            observation=current_state.observation,
            reward=Reward(value=0.0),
            done=True,
            info={"error": "Episode terminated. Call /reset."}
        )

    current_state.step_count += 1
    reward_val = 0.0
    obs = current_state.observation
    
    # State Mutation
    if action.action_type == "BLOCK_IP" and action.target not in obs.blocked_ips:
        obs.blocked_ips.append(action.target)
    elif action.action_type == "KILL_PID":
        obs.running_processes = [p for p in obs.running_processes if p["pid"] != action.target]
    elif action.action_type == "CLOSE_PORT":
        try:
            target_port = int(action.target)
            if target_port in obs.open_ports:
                obs.open_ports.remove(target_port)
        except ValueError:
            pass 

    # Task Scoring Logic
    if current_state.task_id == "task_1":
        if "198.51.100.23" in obs.blocked_ips:
            reward_val = 1.0
            current_state.is_done = True
            
    elif current_state.task_id == "task_3":
        score = 0.0
        if not any(p["pid"] == "2099" for p in obs.running_processes): score += 0.4
        if "104.198.14.52" in obs.blocked_ips: score += 0.4
        if 21 not in obs.open_ports: score += 0.2
        reward_val = score
        if score >= 0.99: current_state.is_done = True

    elif current_state.task_id == "task_4":
        score = 0.0
        # Compare against the generated secrets
        if task_4_secrets["ip"] in obs.blocked_ips: score += 0.4
        if not any(p["pid"] == task_4_secrets["pid"] for p in obs.running_processes): score += 0.4
        if task_4_secrets["port"] not in obs.open_ports: score += 0.2
        reward_val = score
        if score >= 0.99: current_state.is_done = True

    if current_state.step_count >= MAX_STEPS:
        current_state.is_done = True
        
    current_state.current_score = reward_val

    return StepResponse(
        observation=obs,
        reward=Reward(value=round(reward_val, 2)),
        done=current_state.is_done,
        info={"steps_taken": current_state.step_count}
    )

@app.get("/grader")
def grader():
    return {"score": current_state.current_score}

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/tasks")
def tasks():
    return {
        "tasks": [
            {"id": "task_1", "difficulty": "easy", "description": "Block SSH brute-force IP."},
            {"id": "task_3", "difficulty": "hard", "description": "Mitigate APT lateral movement."},
            {"id": "task_4", "difficulty": "extreme", "description": "Randomized zero-day detection."}
        ],
        "action_schema": Action.model_json_schema()
    }

@app.post("/baseline")
def run_baseline():
    try:
        result = subprocess.run(["python", "baseline.py"], capture_output=True, text=True, check=True)
        return {"status": "success", "output": result.stdout}
    except Exception as e:
        return {"status": "error", "output": str(e)}

# --- AUTONOMOUS INTERACTIVE DASHBOARD ---

@app.get("/web", response_class=HTMLResponse)
def web_ui():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Cyber-SOC Autonomous Dashboard</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <style>
            body { background-color: #0f172a; color: #38bdf8; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }
            .terminal { background-color: #020617; border: 1px solid #1e293b; border-radius: 8px; padding: 20px; }
            .stat-card { background: #1e293b; padding: 10px; border-radius: 4px; border-left: 4px solid #38bdf8; }
            .btn-glow { box-shadow: 0 0 15px rgba(56, 189, 248, 0.2); }
            .pulse { animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite; }
            @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: .5; } }
            ::-webkit-scrollbar { width: 8px; }
            ::-webkit-scrollbar-track { background: #020617; }
            ::-webkit-scrollbar-thumb { background: #1e293b; border-radius: 4px; }
        </style>
    </head>
    <body class="p-8">
        <div class="max-w-6xl mx-auto">
            <header class="mb-8 flex justify-between items-center border-b border-slate-700 pb-4">
                <div>
                    <h1 class="text-3xl font-bold text-slate-100">🛡️ Cyber-SOC <span class="text-blue-500 underline underline-offset-8 decoration-2">Autonomous</span></h1>
                    <p class="text-slate-500 text-sm mt-2 font-mono">Agent Logic: Randomized Zero-Day Scenario</p>
                </div>
                <div class="flex gap-2">
                    <button id="autoBtn" onclick="toggleAutoPilot()" class="bg-emerald-600 hover:bg-emerald-700 text-white px-6 py-2 rounded font-bold transition-all btn-glow mr-2">🚀 START AUTO-PILOT</button>
                    <button onclick="resetTask('task_1')" class="bg-slate-800 hover:bg-slate-700 text-white px-3 py-1 rounded text-xs">Task 1</button>
                    <button onclick="resetTask('task_3')" class="bg-slate-800 hover:bg-slate-700 text-white px-3 py-1 rounded text-xs">Task 3</button>
                    <button onclick="resetTask('task_4')" class="bg-red-900 hover:bg-red-800 text-white px-3 py-1 rounded text-xs">Task 4 (RANDOM)</button>
                </div>
            </header>

            <div class="grid grid-cols-4 gap-6 mb-8">
                <div class="stat-card"><h3 class="text-[10px] uppercase tracking-widest text-slate-400">Score</h3><p id="score" class="text-3xl font-black text-white">0.0</p></div>
                <div class="stat-card"><h3 class="text-[10px] uppercase tracking-widest text-slate-400">Steps</h3><p id="steps" class="text-3xl font-black text-white">0</p></div>
                <div class="stat-card"><h3 class="text-[10px] uppercase tracking-widest text-slate-400">Env Status</h3><p id="status" class="text-xl font-black text-emerald-400">READY</p></div>
                <div class="stat-card"><h3 class="text-[10px] uppercase tracking-widest text-slate-400">Task Mode</h3><p id="currentTaskDisplay" class="text-xl font-black text-blue-400">TASK 1</p></div>
            </div>

            <div class="grid grid-cols-12 gap-6">
                <div class="col-span-7 terminal h-[450px] overflow-y-auto">
                    <h2 class="text-slate-400 mb-4 font-bold text-xs uppercase tracking-widest flex items-center gap-2">
                        <span id="activeDot" class="hidden w-2 h-2 bg-emerald-500 rounded-full pulse"></span>
                        Incident Telemetry
                    </h2>
                    <div id="logs" class="text-sm space-y-1 font-mono"></div>
                </div>
                
                <div class="col-span-5 terminal h-[450px] overflow-y-auto">
                    <h2 class="text-slate-400 mb-4 font-bold text-xs uppercase tracking-widest">Process Inspector</h2>
                    <div id="processes" class="text-xs space-y-2"></div>
                </div>
            </div>

            <div class="mt-8 terminal border-t-2 border-red-900/30">
                <h2 class="text-slate-400 mb-4 font-bold text-xs uppercase tracking-widest">Inference Override</h2>
                <div class="flex gap-4 items-center">
                    <select id="actionType" class="bg-slate-800 border border-slate-700 p-2 rounded text-slate-100">
                        <option value="BLOCK_IP">BLOCK_IP</option>
                        <option value="KILL_PID">KILL_PID</option>
                        <option value="CLOSE_PORT">CLOSE_PORT</option>
                    </select>
                    <input id="targetInput" type="text" placeholder="Target..." class="bg-slate-800 border border-slate-700 p-2 rounded flex-grow text-white outline-none">
                    <button onclick="sendAction()" class="bg-red-600 hover:bg-red-700 text-white px-8 py-2 rounded font-bold">EXECUTE</button>
                </div>
            </div>
        </div>

        <script>
            let isAuto = false;
            let currentObs = null;
            let currentTask = 'task_1';

            function addLog(msg, color='text-slate-400') {
                const logs = document.getElementById('logs');
                logs.innerHTML += `<p class="${color}"><span class="opacity-30">>></span> ${msg}</p>`;
                logs.scrollTop = logs.scrollHeight;
            }

            async function updateUI(obs, reward=0, done=false, steps=0) {
                currentObs = obs;
                document.getElementById('processes').innerHTML = obs.running_processes.map(p => `
                    <div class="bg-slate-900/50 p-2 rounded flex justify-between items-center border border-slate-800">
                        <span class="text-slate-400">PID: ${p.pid}</span> 
                        <span class="text-blue-400 font-bold">${p.name}</span>
                    </div>
                `).join('');

                document.getElementById('score').innerText = reward.toFixed(1);
                document.getElementById('steps').innerText = steps;
                document.getElementById('status').innerText = done ? "TERMINATED" : "ACTIVE";
                document.getElementById('status').className = done ? "text-xl font-black text-red-500" : "text-xl font-black text-emerald-400";
                
                if (done && isAuto) toggleAutoPilot();
            }

            async function resetTask(taskId) {
                currentTask = taskId;
                const res = await fetch(`/reset?task_id=${taskId}`, {method: 'POST'});
                currentObs = await res.json();
                document.getElementById('logs').innerHTML = '';
                document.getElementById('currentTaskDisplay').innerText = taskId.toUpperCase();
                addLog(`EPISODE_RESET: Loading scenario ${taskId.toUpperCase()}`, 'text-blue-400');
                updateUI(currentObs, 0, false, 0);
            }

            function toggleAutoPilot() {
                isAuto = !isAuto;
                const btn = document.getElementById('autoBtn');
                const dot = document.getElementById('activeDot');
                
                if (isAuto) {
                    btn.innerText = "🛑 STOP AUTO-PILOT";
                    btn.classList.replace('bg-emerald-600', 'bg-red-600');
                    dot.classList.remove('hidden');
                    runInferenceLoop();
                } else {
                    btn.innerText = "🚀 START AUTO-PILOT";
                    btn.classList.replace('bg-red-600', 'bg-emerald-600');
                    dot.classList.add('hidden');
                }
            }

            async function runInferenceLoop() {
                if (!isAuto) return;

                addLog("Agent Policy: Pattern matching logs...", "text-slate-500");
                let action = null;

                // --- AUTONOMOUS INFERENCE ENGINE ---

                if (currentTask === 'task_1') {
                    const match = currentObs.syslogs[0].match(/\\d+\\.\\d+\\.\\d+\\.\\d+/);
                    if (match && !currentObs.blocked_ips.includes(match[0])) {
                        action = { action_type: 'BLOCK_IP', target: match[0] };
                    }
                } 
                else if (currentTask === 'task_3') {
                    const shellPID = "2099";
                    const c2IP = "104.198.14.52";
                    const ftpPort = 21;

                    if (currentObs.running_processes.some(p => p.pid === shellPID)) {
                        action = { action_type: 'KILL_PID', target: shellPID };
                    } else if (!currentObs.blocked_ips.includes(c2IP)) {
                        action = { action_type: 'BLOCK_IP', target: c2IP };
                    } else if (currentObs.open_ports.includes(ftpPort)) {
                        action = { action_type: 'CLOSE_PORT', target: ftpPort.toString() };
                    }
                }
                else if (currentTask === 'task_4') {
                    // DISCOVERY LOGIC FOR RANDOMIZED THREATS
                    // 1. Regex to find any IP in logs
                    const ipMatch = currentObs.syslogs[0].match(/\\d+\\.\\d+\\.\\d+\\.\\d+/);
                    const targetIP = ipMatch ? ipMatch[0] : null;

                    // 2. Find suspicious PID (kworker_init)
                    const maliciousProc = currentObs.running_processes.find(p => p.name === "kworker_init");

                    // 3. Find unusual Port (anything not 22 or 80)
                    const targetPort = currentObs.open_ports.find(p => p !== 22 && p !== 80);

                    if (targetIP && !currentObs.blocked_ips.includes(targetIP)) {
                        action = { action_type: 'BLOCK_IP', target: targetIP };
                    } else if (maliciousProc) {
                        action = { action_type: 'KILL_PID', target: maliciousProc.pid };
                    } else if (targetPort) {
                        action = { action_type: 'CLOSE_PORT', target: targetPort.toString() };
                    }
                }

                if (action) {
                    addLog(`ACTION_EMITTED: [${action.action_type}] on ${action.target}`, "text-emerald-400");
                    const res = await fetch('/step', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify(action)
                    });
                    const data = await res.json();
                    updateUI(data.observation, data.reward.value, data.done, data.info.steps_taken);
                    
                    if (!data.done) setTimeout(runInferenceLoop, 1200);
                } else {
                    addLog("IDLE: No threats detected in observation space.", "text-emerald-400");
                    if (isAuto) toggleAutoPilot();
                }
            }

            async function sendAction() {
                const action = {
                    action_type: document.getElementById('actionType').value,
                    target: document.getElementById('targetInput').value
                };
                const res = await fetch('/step', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(action)
                });
                const data = await res.json();
                addLog(`MANUAL_OVERRIDE: ${action.action_type}`, "text-yellow-500");
                updateUI(data.observation, data.reward.value, data.done, data.info.steps_taken);
            }

            resetTask('task_1');
        </script>
    </body>
    </html>
    """

def main():
    import uvicorn
    uvicorn.run("server.app:app", host="0.0.0.0", port=8000)

if __name__ == "__main__":
    main()
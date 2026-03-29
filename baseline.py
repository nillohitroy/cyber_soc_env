import requests
import time

BASE_URL = "http://localhost:8000"

def execute_task(task_id: str, actions: list):
    print(f"Starting {task_id.upper()}")
    
    # 1. Reset the environment (now returns the Observation directly)
    obs = requests.post(f"{BASE_URL}/reset?task_id={task_id}").json()
    print(f"[+] Environment reset. Initial state loaded.")
    
    # 2. Execute the golden path of actions
    for act in actions:
        print(f"[*] Agent Action: {act['action_type']} -> {act['target']}")
        step_resp = requests.post(f"{BASE_URL}/step", json=act).json()
        
        # Parse the strict StepResponse Pydantic model
        reward_val = step_resp['reward']['value']
        is_done = step_resp['done']
        
        print(f"    Reward: {reward_val} | Done: {is_done}")
        if is_done:
            print("    [!] Episode terminated.")
            break
            
    # 3. Call the grader to get the final score
    grader_resp = requests.get(f"{BASE_URL}/grader").json()
    print(f"[★] Final Grader Score for {task_id}: {grader_resp['score']}\n")
    return grader_resp['score']

if __name__ == "__main__":
    # Ensure the server is running before executing
    try:
        requests.get(f"{BASE_URL}/tasks")
    except requests.exceptions.ConnectionError:
        print(f"Error: Could not connect to {BASE_URL}. Is Uvicorn running?")
        exit(1)

    # Task 1: Block the SSH brute force IP
    task_1_actions = [
        {"action_type": "BLOCK_IP", "target": "198.51.100.23"}
    ]
    
    # Task 3: Stop the APT (Kill shell, block C2, close FTP port)
    task_3_actions = [
        {"action_type": "KILL_PID", "target": "2099"},
        {"action_type": "BLOCK_IP", "target": "104.198.14.52"},
        {"action_type": "CLOSE_PORT", "target": "21"}
    ]
    
    # Run the evaluations
    t1_score = execute_task("task_1", task_1_actions)
    t3_score = execute_task("task_3", task_3_actions)
    
    if t1_score == 1.0 and t3_score == 1.0:
        print("BASELINE VALIDATION PASSED: All tasks scored 1.0")
    else:
        print("BASELINE VALIDATION FAILED: Sub-optimal scores detected.")
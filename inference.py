"""
Cyber-SOC Inference Script
===================================
MANDATORY HACKATHON CONFIGURATION:
- API_BASE_URL: The API endpoint for the LLM.
- MODEL_NAME: The model identifier to use for inference.
- HF_TOKEN: Your Hugging Face / API key.
"""

import os
import json
import textwrap
import re
import requests
from typing import Dict, Any
from openai import OpenAI

# --- 1. Hackathon Mandatory Variables ---
API_BASE_URL = os.getenv("API_BASE_URL", "https://api.openai.com/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o-mini")
HF_TOKEN = os.getenv("OPEN_AI_API_KEY", "YOUR OPEN API KEY")

# During automated evaluation, the env usually runs locally on port 8000
ENV_URL = os.getenv("ENV_URL", "https://nillohitroy-cyber-soc-env.hf.space")

MAX_STEPS = 5
TASKS = ["task_1", "task_3", "task_4"]

SYSTEM_PROMPT = textwrap.dedent(
    """
    You are an autonomous Level-1 Security Operations Center (SOC) agent.
    You will receive a server's current telemetry (syslogs, running processes, open ports).
    Your goal is to neutralize threats by issuing exactly ONE action.

    Allowed actions:
    1. BLOCK_IP (target: the IP address)
    2. KILL_PID (target: the Process ID)
    3. CLOSE_PORT (target: the port number)

    Respond ONLY with a valid JSON object in this exact format:
    {"action_type": "BLOCK_IP", "target": "192.168.1.1"}
    
    Do not include explanations, markdown formatting, or any other text.
    """
).strip()

def build_user_prompt(observation: Dict[str, Any]) -> str:
    return textwrap.dedent(
        f"""
        Current Server State:
        Syslogs: {observation.get('syslogs', [])}
        Running Processes: {observation.get('running_processes', [])}
        Open Ports: {observation.get('open_ports', [])}
        Blocked IPs: {observation.get('blocked_ips', [])}
        
        Analyze the state and provide the single best JSON action to mitigate the threat.
        """
    ).strip()

def parse_action(response_text: str) -> dict:
    """Robust JSON parsing to handle erratic LLM outputs."""
    try:
        # Strip markdown code blocks if the LLM ignores formatting instructions
        clean_text = response_text.replace('```json', '').replace('```', '').strip()
        action_dict = json.loads(clean_text)
        
        # Validate schema
        if "action_type" in action_dict and "target" in action_dict:
            action_dict["target"] = str(action_dict["target"])
            return action_dict
    except Exception as e:
        print(f"  [!] Failed to parse LLM response: {response_text}. Error: {e}")
    
    # Safe fallback to prevent script crash
    return {"action_type": "BLOCK_IP", "target": "0.0.0.0"}

def main() -> None:
    if not HF_TOKEN:
        print("CRITICAL WARNING: HF_TOKEN is not set. The LLM client will fail.")

    # --- 2. Initialize the Required OpenAI Client ---
    client = OpenAI(
        base_url=API_BASE_URL,
        api_key=HF_TOKEN
    )

    for task_id in TASKS:
        print(f"\n{'='*50}")
        print(f"🚀 STARTING INFERENCE FOR: {task_id.upper()}")
        print(f"{'='*50}")

        # Reset Environment
        try:
            res = requests.post(f"{ENV_URL}/reset?task_id={task_id}", timeout=10)
            res.raise_for_status()
            observation = res.json()
        except Exception as e:
            print(f"Failed to connect to environment at {ENV_URL}: {e}")
            continue

        for step in range(1, MAX_STEPS + 1):
            print(f"\n--- Step {step} ---")
            user_prompt = build_user_prompt(observation)
            
            # --- 3. Execute the Completion Call ---
            try:
                completion = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.0, # 0.0 forces the most deterministic JSON output
                    max_tokens=100
                )
                response_text = completion.choices[0].message.content or ""
            except Exception as e:
                print(f"  [!] LLM API Call failed: {e}")
                response_text = ""

            # Parse and Execute
            action = parse_action(response_text)
            print(f"  🤖 LLM Decided: [{action['action_type']}] on Target: {action['target']}")

            step_res = requests.post(f"{ENV_URL}/step", json=action)
            if step_res.status_code != 200:
                print(f"  [!] Environment rejected action: {step_res.text}")
                break
                
            step_data = step_res.json()
            observation = step_data.get('observation', {})
            reward = step_data.get('reward', {}).get('value', 0.0)
            is_done = step_data.get('done', False)
            
            print(f"  📊 Step Reward: {reward} | Done: {is_done}")

            if is_done:
                print(f"  ✅ Task {task_id} complete!")
                break
        else:
            print(f"  ⚠️ Reached max steps ({MAX_STEPS}) for {task_id}.")
        
        # Fetch Final Grade
        grade_res = requests.get(f"{ENV_URL}/grader")
        final_score = grade_res.json().get('score', 0.0)
        print(f"\n🏆 FINAL SCORE FOR {task_id.upper()}: {final_score} / 1.0")

if __name__ == "__main__":
    main()
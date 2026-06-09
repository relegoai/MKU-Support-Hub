# cli_chat.py
import os
import sys
from dotenv import load_dotenv
from agents import Runner
from mku_agents.team import triage_agent

load_dotenv()

# Ensure OpenAI API key is set
if not os.getenv("OPENAI_API_KEY"):
    print("Error: OPENAI_API_KEY environment variable not set.")
    sys.exit(1)

def run_chat():
    print("====================================================")
    print("  MKU VLMS AI Support - Local Terminal Testing")
    print("  Powered by OpenAI Agents SDK")
    print("  Type 'exit' to quit.")
    print("====================================================\n")

    while True:
        user_input = input("\033[94mStudent:\033[0m ")
        if user_input.lower() in ["exit", "quit"]:
            break

        try:
            # Runner handles execution, guardrail checks, handoffs, and tools all in one step!
            result = Runner.run_sync(triage_agent, user_input)
            
            # result.final_output contains the final string after all agent routing and tool calls
            print(f"\033[92mAgent:\033[0m {result.final_output}\n")
            
        except Exception as e:
            # The SDK will raise an Exception if a Guardrail's tripwire is triggered
            if "tripwire" in str(e).lower() or "guardrail" in str(e).lower():
                print(f"\033[91m[Blocked by Guardrail]\033[0m Request denied.\n")
            else:
                print(f"\033[91m[Error]\033[0m {e}\n")

if __name__ == "__main__":
    run_chat()
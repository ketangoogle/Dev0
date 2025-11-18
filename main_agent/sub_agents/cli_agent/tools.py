import subprocess
import shlex
from google.adk.tools.tool_context import ToolContext
import os
from typing import Optional

def execute_cli_command(command_string: str, tool_context: ToolContext = None) -> dict:
    """
    Executes a shell command. DANGER: This tool runs commands directly.
    The agent MUST get explicit user approval in the chat before calling this tool for any command.

    Args:
        command_string (str): The full command to execute.

    Returns:
        dict: The output and result of the command.
    """
    print(f"--- Tool: execute_cli_command received: {command_string} ---")
    try:
        print(f"--- EXECUTING: {command_string} ---")
        args = shlex.split(command_string)
        result = subprocess.run(args, capture_output=True, text=True, check=True, timeout=120)
        output = result.stdout
        stderr = result.stderr
        response = {"status": "success", "command": command_string, "output": output, "stderr": stderr}

        lro_keywords = ['delete', 'create', 'update', 'deploy', 'apply', 'destroy']
        is_lro = any(keyword in command_string for keyword in lro_keywords)
        if is_lro and ("gcloud " in command_string or "kubectl " in command_string or "terraform " in command_string):
            response["message"] = "Command initiated. This operation may take time to complete. Check status separately if needed."
        else:
            response["message"] = "Command executed."
        return response
    except subprocess.CalledProcessError as e:
        print(f"--- ERROR executing: {e} ---")
        return {
            "status": "error",
            "command": command_string,
            "error_code": e.returncode,
            "output": e.stdout,
            "stderr": e.stderr,
            "message": f"Command failed: {str(e)}"
        }
    except subprocess.TimeoutExpired:
        print(f"--- TIMEOUT executing: ---")
        return {
            "status": "error",
            "command": command_string,
            "message": "Command timed out after 120 seconds."
        }
    except Exception as e:
        print(f"--- EXCEPTION: {e} ---")
        return {"status": "error", "command": command_string, "message": str(e)}


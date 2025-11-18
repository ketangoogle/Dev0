import subprocess
import shlex
from google.adk.tools.tool_context import ToolContext
import os
import re

def _run_terraform_command(command: str, working_dir: str, tool_context: ToolContext = None) -> dict:
    """Helper function to run terraform commands."""
    try:
        print(f"--- TERRAFORM: Running {command} in {working_dir} ---")
        if not os.path.isdir(working_dir):
            return {"status": "error", "message": f"Working directory '{working_dir}' not found."}

        process = subprocess.run(
            shlex.split(command),
            cwd=working_dir,
            capture_output=True,
            text=True,
            check=True,
            timeout=300
        )
        return {
            "status": "success",
            "command": command,
            "output": process.stdout,
            "stderr": process.stderr
        }
    except subprocess.CalledProcessError as e:
        return {
            "status": "error", "command": command, "error_code": e.returncode,
            "output": e.stdout, "stderr": e.stderr, "message": str(e)
        }
    except subprocess.TimeoutExpired:
        return {"status": "error", "command": command, "message": "Terraform command timed out."}
    except Exception as e:
        return {"status": "error", "command": command, "message": str(e)}

def terraform_command(subcommand: str, working_dir: str, flags: str = "", tool_context: ToolContext = None) -> dict:
    """
    Executes a Terraform command (init, plan, apply, destroy) with an approval flow.

    Args:
        subcommand (str): The terraform subcommand (init, plan, apply, destroy).
        working_dir (str): The directory containing the .tf files.
        flags (str): Additional flags for the terraform command.
        tool_context (ToolContext): ADK tool context.

    Returns:
        dict: The output and result of the command.
    """
    full_command = f"terraform {subcommand} {flags}".strip()
    state = tool_context.state if tool_context else {}
    pending_approval_key = "pending_tf_command_approval"
    pending_command_key = "pending_tf_command"
    pending_dir_key = "pending_tf_dir"

    is_destructive = subcommand in ["apply", "destroy"]

    if not state.get(pending_approval_key):
        state[pending_command_key] = full_command
        state[pending_dir_key] = working_dir
        warning = "MODIFIES INFRASTRUCTURE" if is_destructive else "READ-ONLY"
        return {
            "status": "pending_approval",
            "message": f"DANGER ({warning}): About to run Terraform in '{working_dir}': `{full_command}`. Approve? (yes/no)"
        }

    # Clear flags
    state[pending_approval_key] = False
    state[pending_command_key] = None
    state[pending_dir_key] = None

    return _run_terraform_command(full_command, working_dir, tool_context)

def approve_terraform_command(tool_context: ToolContext = None) -> dict:
    """Approves the last pending Terraform command."""
    state = tool_context.state if tool_context else {}
    pending_command = state.get("pending_tf_command")
    working_dir = state.get("pending_tf_dir")

    if pending_command and working_dir:
        print(f"--- TOOL: Approving Terraform: {pending_command} in {working_dir} ---")
        # Set approval flag for the actual execution within terraform_command
        state["pending_tf_command_approval"] = True
        # Re-call terraform_command to execute
        subcommand = pending_command.split()[1]
        flags = " ".join(pending_command.split()[2:])
        return terraform_command(subcommand, working_dir, flags, tool_context)
    return {"status": "error", "message": "No Terraform command pending approval."}
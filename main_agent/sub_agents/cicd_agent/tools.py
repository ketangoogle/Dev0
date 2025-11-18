import os
from github import Github, GithubException
import time
from google.adk.tools.tool_context import ToolContext
import requests
import zipfile
import io
from typing import Optional # Import Optional

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
g = Github(GITHUB_TOKEN) if GITHUB_TOKEN else None

# ... trigger_github_workflow function remains the same ...
def trigger_github_workflow(repo_name: str, workflow_filename: str, branch: str = "main", environment: str = "staging", project: str = "test-project-devops", tool_context: ToolContext = None) -> dict:
    if not g: return {"status": "error", "message": "GitHub client not initialized."}
    print(f"--- Tool: trigger_github_workflow on {repo_name}, workflow {workflow_filename}, branch {branch}, env {environment}, project {project} ---")
    try:
        if tool_context:
            tool_context.state["last_triggered_repo"] = repo_name
            tool_context.state["last_triggered_workflow"] = workflow_filename
            tool_context.state["last_branch"] = branch
            tool_context.state["last_project"] = project
            tool_context.state["last_environment"] = environment
            tool_context.state["last_service_name"] = tool_context.state.get("last_service_name") # Preserve if set
            print(f"--- State: Stored trigger params ---")

        repo = g.get_repo(repo_name)
        workflow = repo.get_workflow(workflow_filename)
        inputs = {'environment': environment}
        if workflow.create_dispatch(ref=branch, inputs=inputs):
            return {"status": "success", "message": f"Workflow '{workflow.name}' dispatch in {repo_name} on branch {branch} for env '{environment}' has been requested."}
        else:
            return {"status": "error", "message": "Failed to create workflow dispatch."}
    except GithubException as e:
        return {"status": "error", "message": f"GitHub API Error: {e.data.get('message', str(e))}"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

def get_latest_workflow_run_status(repo_name: str, workflow_filename: str, branch: Optional[str] = None, tool_context: ToolContext = None) -> dict:
    if not g: return {"status": "error", "message": "GitHub client not initialized."}
    if tool_context and not branch:
        branch = tool_context.state.get("last_branch")
    print(f"--- Tool: get_latest_workflow_run_status for {repo_name}, {workflow_filename}, branch {branch} ---")
    try:
        repo = g.get_repo(repo_name)
        workflow = repo.get_workflow(workflow_filename)
        # Pass branch only if it's not None
        runs = workflow.get_runs(branch=branch) if branch else workflow.get_runs()

        if runs.totalCount > 0:
            latest_run = runs[0]
            project_id = tool_context.state.get('last_project', 'unknown-project') if tool_context else 'unknown-project'
            image_uri = None
            if latest_run.conclusion == "success":
                image_uri = f"us-central1-docker.pkg.dev/{project_id}/devops-agent-repo/test-app:{latest_run.head_sha}"
                if tool_context:
                    tool_context.state["latest_pushed_image"] = image_uri
                    print(f"--- State: set latest_pushed_image to {image_uri} ---")
            if tool_context:
                 tool_context.state["last_run_id"] = latest_run.id

            result = {
                "status": "success", "run_id": latest_run.id, "run_number": latest_run.run_number,
                "run_status": latest_run.status, "conclusion": latest_run.conclusion,
                "branch": latest_run.head_branch, "url": latest_run.html_url,
                "created_at": str(latest_run.created_at), "head_sha": latest_run.head_sha
            }
            if image_uri: result["image_uri"] = image_uri
            return result
        else:
            return {"status": "not_found", "message": f"No runs found for {workflow_filename} in {repo_name} (branch: {branch if branch else 'any'})."}
    except GithubException as e:
         return {"status": "error", "message": f"GitHub API Error: {e.status} {e.data.get('message', str(e))}"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# ... get_workflow_run_logs function remains the same ...
def get_workflow_run_logs(repo_name: str, run_id: int, tool_context: ToolContext = None) -> dict:
    # ... (mock logs implementation as before)
    if not g: return {"status": "error", "message": "GitHub client not initialized."}
    try:
        repo = g.get_repo(repo_name)
        run = repo.get_workflow_run(run_id)
        logs_url = run.logs_url
        return {
            "status": "success",
            "run_id": run_id,
            "message": "Log fetching not fully implemented. Zip file URL:",
            "logs_zip_url": logs_url
        }
    except Exception as e:
        return {"status": "error", "message": f"Failed to get logs: {str(e)}"}

from google.adk.agents import LlmAgent
from .tools import trigger_github_workflow, get_latest_workflow_run_status, get_workflow_run_logs
from dotenv import load_dotenv
load_dotenv()


MODEL_GEMINI_PRO = "gemini-2.5-pro"

cicd_agent = LlmAgent(
    name="cicd_agent_v2",
    model=MODEL_GEMINI_PRO,
    description="Manages GitHub Actions workflows for building and deploying applications.",
   instruction="""You are a CI/CD assistant for GitHub Actions.

    Available tools:
    - 'trigger_github_workflow': Triggers a workflow. Needs 'repo_name', 'workflow_filename', 'branch', 'environment', and 'project'.
    - 'get_latest_workflow_run_status': Gets the latest run status. Needs 'repo_name' and 'workflow_filename'. You can also provide 'branch' to filter. Use the 'last_branch' from state if the user just says 'the build'.
    - 'get_workflow_run_logs': Gets logs for a run. Needs 'repo_name' and 'run_id'.

    When triggering, store all inputs to state.
    When checking status, if the build is successful, confirm that the 'latest_pushed_image' is saved to state.
    State Usage:
    -   When triggering, store all inputs to state (e.g., last_branch, last_project).
    -   When checking status, use 'last_branch' from state if branch is not given.
    -   If a build is successful, ensure 'latest_pushed_image' and 'last_run_id' are saved to state.
    Always ask for missing required parameters.
    """,
    tools=[trigger_github_workflow, get_latest_workflow_run_status, get_workflow_run_logs],
    output_key="last_agent_response" # Store last response in state
)

print(f"Agent '{cicd_agent.name}' defined.")

from google.adk.agents import LlmAgent
from .tools import deploy_to_cloud_run

MODEL_GEMINI_PRO = "gemini-2.5-pro"

deploy_agent = LlmAgent(
    name="deploy_agent",
    model=MODEL_GEMINI_PRO,
    description="Deploys applications to Google Cloud Run.",
    instruction="""You are a Deployment Agent for Google Cloud Run.

    Your tasks are:
    1.  Deploy: Use 'deploy_to_cloud_run'. You absolutely NEED 'service_name', 'image', 'region', and 'project'.
        -   The 'image' might be in session state under 'latest_pushed_image'. Check there first.
        -   If any of 'service_name', 'image' (if not in state), 'region', or 'project' are missing, YOU MUST ASK THE USER for them..

    2.  Check Status: Use 'get_cloud_run_status'. You absolutely NEED 'service_name', 'region', and 'project'. ASK THE USER if any are missing.
    3. State Awareness:
    -   Prioritize using values from session state (e.g., `last_project`, `last_region`, `last_service_name`, `latest_pushed_image`).
    -   If necessary information isn't in the state, clearly ask the user.
    Report outcomes clearly.
    """,
    tools=[deploy_to_cloud_run],
    output_key="last_deploy_agent_response"
)
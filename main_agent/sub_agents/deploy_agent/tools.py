import time
from google.adk.tools.tool_context import ToolContext
import random
import os

# Mock functions for deployment
def deploy_to_cloud_run(service_name: str, image: str, region: str, project: str, tool_context: ToolContext = None) -> dict:
    """
    Simulates deploying a Docker image to Google Cloud Run.

    Args:
        service_name (str): The name of the Cloud Run service.
        image (str): The container image URL to deploy (e.g., gcr.io/my-project/my-app:latest).
        region (str): The Google Cloud region (e.g., us-central1).
        project (str): The Google Cloud project ID.
        tool_context (ToolContext): ADK tool context.

    Returns:
        dict: Result of the mock deployment.
    """
    if tool_context and tool_context.state:
        image_from_state = tool_context.state.get("latest_pushed_image")
        if image_from_state:
            image = image_from_state
            print(f"--- Tool: Using image from state: {image} ---")
        else:
             print(f"--- Tool: No image found in state, using provided: {image} ---")
             # Even in mock, if the image is expected from state, we might return an error
             # return {"status": "error", "message": "Mock Error: latest_pushed_image not found in session state."}

    print(f"--- Tool: deploy_to_cloud_run to service {service_name} in {project}/{region} with image {image} ---")

    # Simulate deployment delay
    time.sleep(random.randint(2, 5))

    if random.random() > 0.1: # 90% success rate
        service_url = f"https://{service_name}-mock-{region}.a.run.app"
        if tool_context:
            state_key = f"mock_service_{project}_{region}_{service_name}"
            tool_context.state[state_key] = {
                "url": service_url,
                "region": region,
                "project": project,
                "image": image
            }
        return {
            "status": "success",
            "service_name": service_name,
            "image": image,
            "region": region,
            "project": project,
            "url": service_url,
            "message": f"Mock deployment of {image} to {service_name} in {project}/{region} successful."
        }
    else:
        return {
            "status": "error",
            "service_name": service_name,
            "image": image,
            "message": "Mock deployment failed due to a simulated error."
        }

def get_cloud_run_status(service_name: str, region: str, project: str, tool_context: ToolContext = None) -> dict:
    """
    Simulates getting the status of a Cloud Run service.

    Args:
        service_name (str): The name of the Cloud Run service.
        region (str): The Google Cloud region.
        project (str): The Google Cloud project ID.
        tool_context (ToolContext): ADK tool context.

    Returns:
        dict: Result of the mock status check.
    """
    print(f"--- Tool: get_cloud_run_status for service {service_name} in {project}/{region} ---")
    if tool_context:
        state_key = f"mock_service_{project}_{region}_{service_name}"
        service_info = tool_context.state.get(state_key)
        if service_info:
             return {
                "status": "success",
                "service_name": service_name,
                "region": region,
                "project": project,
                "running_status": random.choice(["SERVING", "READY"]),
                "url": service_info["url"],
                "image": service_info["image"]
            }
    return {
         "status": "not_found",
         "message": f"Service {service_name} in {project}/{region} not found in mock state."
     }

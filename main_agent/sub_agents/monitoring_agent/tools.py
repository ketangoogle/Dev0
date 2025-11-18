import os
from google.cloud import monitoring_v3
from google.api_core import exceptions as api_exceptions
from google.protobuf.timestamp_pb2 import Timestamp
from datetime import datetime, timedelta, timezone
import re
from typing import Optional, Tuple, Dict, Any, List
from google.adk.tools.tool_context import ToolContext

def parse_time_range(time_range_str: str) -> Optional[Tuple[Timestamp, Timestamp, timedelta]]:
    """
    Parses a natural language time range into start and end Timestamps.
    Examples: "now", "last 5 minutes", "last 1 hour", "today"
    """
    now = datetime.now(timezone.utc)
    end_time = Timestamp()
    end_time.FromDatetime(now)
    start_time = Timestamp()

    time_range_str = time_range_str.lower().strip()

    delta = None
    if time_range_str == "now":
        delta = timedelta(minutes=1)
    elif m := re.match(r"last (\d+) (minute|minutes|min)", time_range_str):
        delta = timedelta(minutes=int(m.group(1)))
    elif m := re.match(r"last (\d+) (hour|hours|hr)", time_range_str):
        delta = timedelta(hours=int(m.group(1)))
    elif time_range_str == "today":
        start_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start_time.FromDatetime(start_dt)
        return start_time, end_time, now - start_dt
    elif m := re.match(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})Z?", time_range_str):
        try:
            start_dt = datetime.fromisoformat(m.group(1).replace('Z', '+00:00'))
            start_time.FromDatetime(start_dt)
            return start_time, end_time, now - start_dt
        except ValueError:
            return None
    else:
        return None

    if delta:
        start_dt = now - delta
        start_time.FromDatetime(start_dt)
        return start_time, end_time, delta
    return None

def get_vm_metrics(instance_name: str, project_id: str, zone: str, time_range: str = "last 5 minutes") -> dict:
    """
    Fetches aggregated CPU, Disk I/O, and Memory utilization for a GCP VM instance.

    Args:
        instance_name (str): The name of the VM instance.
        project_id (str): The Google Cloud project ID.
        zone (str): The zone of the VM instance.
        time_range (str): Natural language time range (e.g., "last 10 minutes", "last 1 hour").

    Returns:
        dict: A dictionary containing the fetched metrics or an error.
    """
    print(f"--- Tool: get_vm_metrics for {instance_name} in {project_id}/{zone} for {time_range} ---")

    parsed_info = parse_time_range(time_range)
    if not parsed_info:
        return {"status": "error", "message": f"Invalid time range format: '{time_range}'. Try 'last X minutes/hours' or YYYY-MM-DDTHH:MM:SSZ."}
    start_time, end_time, duration = parsed_info

    try:
        from google.cloud import compute_v1
        instance_client = compute_v1.InstancesClient()
        instance = instance_client.get(project=project_id, zone=zone, instance=instance_name)
        instance_id = str(instance.id)
    except Exception as e:
        return {"status": "error", "message": f"Failed to get instance ID for {instance_name}: {str(e)}"}

    client = monitoring_v3.MetricServiceClient()
    project_name_path = f"projects/{project_id}"

    metrics = {}
    interval = monitoring_v3.TimeInterval(start_time=start_time, end_time=end_time)
    alignment_period_seconds = max(60, duration.total_seconds())

    aggregation_mean = monitoring_v3.Aggregation(
        alignment_period={"seconds": int(alignment_period_seconds)},
        per_series_aligner=monitoring_v3.Aggregation.Aligner.ALIGN_MEAN,
    )
    aggregation_rate = monitoring_v3.Aggregation(
        alignment_period={"seconds": int(alignment_period_seconds)},
        per_series_aligner=monitoring_v3.Aggregation.Aligner.ALIGN_RATE,
    )

    metric_configs = {
        "cpu_utilization_mean": ("compute.googleapis.com/instance/cpu/utilization", aggregation_mean),
        "disk_read_rate_bps": ("compute.googleapis.com/instance/disk/read_bytes_count", aggregation_rate),
        "disk_write_rate_bps": ("compute.googleapis.com/instance/disk/write_bytes_count", aggregation_rate),
        "memory_percent_used_mean": ("agent.googleapis.com/memory/percent_used", aggregation_mean, "state=used"),
        "disk_percent_used_mean": ("agent.googleapis.com/disk/percent_used", aggregation_mean, "state=used"),
        "network_received_rate_bps": ("compute.googleapis.com/instance/network/received_bytes_count", aggregation_rate),
        "network_sent_rate_bps": ("compute.googleapis.com/instance/network/sent_bytes_count", aggregation_rate),
    }

    for name, config in metric_configs.items():
        metric_type, agg = config[0], config[1]
        extra_filter = f" AND metric.labels.{config[2]}" if len(config) > 2 else ""
        filter_str = f'metric.type = "{metric_type}" AND resource.type = "gce_instance" AND resource.labels.instance_id = "{instance_id}"{extra_filter}'

        request = monitoring_v3.ListTimeSeriesRequest(
            name=project_name_path,
            filter=filter_str,
            interval=interval,
            view=monitoring_v3.ListTimeSeriesRequest.TimeSeriesView.FULL,
            aggregation=agg,
        )
        try:
            results = client.list_time_series(request=request)
            point = next(iter(results.time_series[0].points), None) if results.time_series else None
            metrics[name] = round(point.value.double_value, 4) if point else "No data"
        except api_exceptions.PermissionDenied:
             metrics[name] = "Permission denied for this metric"
        except Exception as e:
            if "agent.googleapis.com" in metric_type:
                 metrics[name] = "No data (Ops Agent not installed/configured)"
            else:
                 metrics[name] = "No data"

    return {
        "status": "success",
        "instance_name": instance_name,
        "time_range": time_range,
        "metrics": metrics
    }

def create_alert_policy(project_id: str, policy_display_name: str, metric_filter: str, threshold_value: float, duration_seconds: int, condition_display_name: str, notification_channels: Optional[List[str]] = None) -> dict:
    """
    Creates a Cloud Monitoring alert policy based on a metric threshold.

    Args:
        project_id (str): The Google Cloud project ID.
        policy_display_name (str): Display name for the alert policy.
        metric_filter (str): Filter string for the metric to monitor.
                             e.g., 'metric.type = "compute.googleapis.com/instance/cpu/utilization" AND resource.type = "gce_instance"'
        threshold_value (float): The value to trigger the alert if exceeded.
        duration_seconds (int): Time in seconds the condition must be met.
        condition_display_name (str): Display name for the condition.
        notification_channels (Optional[List[str]]): List of notification channel resource names.

    Returns:
        dict: Result of the alert policy creation.
    """
    print(f"--- Tool: create_alert_policy {policy_display_name} in {project_id} ---")
    try:
        client = monitoring_v3.AlertPolicyServiceClient()
        project_name = f"projects/{project_id}"
        policy = monitoring_v3.AlertPolicy(
            display_name=policy_display_name,
            combiner=monitoring_v3.AlertPolicy.ConditionCombinerType.AND,
            conditions=[
                monitoring_v3.AlertPolicy.Condition(
                    display_name=condition_display_name,
                    condition_threshold=monitoring_v3.AlertPolicy.MetricThreshold(
                        filter=metric_filter,
                        comparison=monitoring_v3.ComparisonType.COMPARISON_GT,
                        threshold_value=threshold_value,
                        duration={"seconds": duration_seconds},
                        trigger=monitoring_v3.AlertPolicy.MetricThreshold.Trigger(count=1),
                        aggregations=[
                            monitoring_v3.Aggregation(
                                alignment_period={"seconds": 60},
                                per_series_aligner=monitoring_v3.Aggregation.Aligner.ALIGN_MEAN,
                            )
                        ],
                    ),
                )
            ],
        )
        if notification_channels:
            policy.notification_channels = notification_channels

        created_policy = client.create_alert_policy(name=project_name, alert_policy=policy)
        return {"status": "success", "message": f"Alert policy '{created_policy.display_name}' created.", "policy_id": created_policy.name}
    except Exception as e:
        return {"status": "error", "message": str(e)}

def list_alert_policies(project_id: str) -> dict:
    """
    Lists Cloud Monitoring alert policies in a project.

    Args:
        project_id (str): The Google Cloud project ID.

    Returns:
        dict: List of alert policies.
    """
    print(f"--- Tool: list_alert_policies in {project_id} ---")
    try:
        client = monitoring_v3.AlertPolicyServiceClient()
        project_name = f"projects/{project_id}"
        policies = client.list_alert_policies(name=project_name)
        policy_list = [{"name": p.name, "display_name": p.display_name, "enabled": p.enabled} for p in policies]
        return {"status": "success", "policies": policy_list}
    except Exception as e:
        return {"status": "error", "message": str(e)}

def delete_alert_policy(policy_name: str) -> dict:
    """
    Deletes a Cloud Monitoring alert policy.

    Args:
        policy_name (str): The resource name of the policy to delete.
                          e.g., projects/PROJECT_ID/alertPolicies/POLICY_ID

    Returns:
        dict: Result of the deletion.
    """
    print(f"--- Tool: delete_alert_policy {policy_name} ---")
    try:
        client = monitoring_v3.AlertPolicyServiceClient()
        client.delete_alert_policy(name=policy_name)
        return {"status": "success", "message": f"Alert policy '{policy_name}' deleted."}
    except Exception as e:
        return {"status": "error", "message": str(e)}

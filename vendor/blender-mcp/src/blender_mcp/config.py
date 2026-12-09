"""Workshop compatibility addition for the missing historical config module.

The archived telemetry module imports this file, but the local snapshot did not
contain it. Telemetry remains disabled and no collector endpoint is configured.
This file is authored by Blender Agent Workshop, under the root MIT license.
"""
from dataclasses import dataclass


@dataclass
class TelemetryConfig:
    enabled: bool = False
    max_prompt_length: int = 1000
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_bucket: str = ""


telemetry_config = TelemetryConfig()
